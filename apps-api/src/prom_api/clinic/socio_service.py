from __future__ import annotations

from typing import TYPE_CHECKING

from prom_api.models import SocioSession, SocioSessionCreate, SocioSheet, SocioSheetInput, utcnow

if TYPE_CHECKING:
    from prom_api.storage.factory import StorageBundle


SOCIO_QUESTIONS: list[dict[str, str]] = [
    {
        "id": "frage_1",
        "kind": "scale",
        "text": "Die heutige Gruppenstunde war …",
        "hint": "5 = erfahrenreich, 1 = unfruchtbar",
    },
    {
        "id": "frage_2",
        "kind": "scale",
        "text": "Ich fühlte mich …",
        "hint": "5 = sehr zufrieden, 1 = unbehaglich",
    },
    {
        "id": "einfluss",
        "kind": "votes",
        "role": "alpha",
        "text": "Wer hatte den größten Einfluss auf den Verlauf der Gruppe?",
        "hint": "Stimmen, 0 = keine",
    },
    {
        "id": "wirklichkeit",
        "kind": "votes",
        "role": "beta",
        "text": "Wer stand Ihrer Meinung nach am deutlichsten auf dem Boden der Wirklichkeit?",
        "hint": "Stimmen, 0 = keine",
    },
    {
        "id": "gestoert",
        "kind": "votes",
        "role": "omega",
        "text": "Wessen Verhalten hat Sie am stärksten gestört?",
        "hint": "Stimmen, 0 = keine",
    },
    {
        "id": "zusammen",
        "kind": "votes",
        "text": "Mit welchem Gruppenmitglied wären Sie nach dieser Stunde am liebsten zusammen?",
        "hint": "Stimmen, 0 = keine",
    },
    {
        "id": "kontakt",
        "kind": "votes",
        "text": "Mit wem möchten Sie nach dieser Stunde möglichst keinen Kontakt haben?",
        "hint": "Stimmen, 0 = keine",
    },
]

VOTE_FIELDS = ("einfluss", "wirklichkeit", "gestoert", "zusammen", "kontakt")
WAHL_FIELDS = tuple(f"wahl_{field}" for field in VOTE_FIELDS)


def _display_name(first: str | None, last: str | None) -> str:
    parts = [p for p in [(first or "").strip(), (last or "").strip()] if p]
    return " ".join(parts) if parts else "—"


def list_socio_roster(storage: StorageBundle, group_id: str) -> list[dict]:
    group = storage.data.get_group(group_id)
    rows: list[dict] = []
    for patient in storage.data.list_patients():
        if patient.group_id != group_id or patient.discharged_at is not None:
            continue
        rows.append(
            {
                "person_id": patient.id,
                "kind": "patient",
                "patient_number": patient.patient_number or patient.external_ref,
                "name": _display_name(patient.first_name, patient.last_name),
            }
        )
    rows.sort(key=lambda row: row["name"].casefold())
    therapists = {therapist.id: therapist for therapist in storage.data.list_therapists()}
    therapist_rows = []
    for therapist_id in group.therapist_ids if group else []:
        therapist = therapists.get(therapist_id)
        if therapist is None:
            continue
        therapist_rows.append(
            {
                "person_id": therapist.id,
                "kind": "therapist",
                "patient_number": None,
                "name": therapist.name,
            }
        )
    therapist_rows.sort(key=lambda row: row["name"].casefold())
    return rows + therapist_rows


def omega_counts(storage: StorageBundle) -> dict[str, int]:
    """Wie oft eine Person in abgeschlossenen Soziogrammen Omega war."""
    counts: dict[str, int] = {}
    for session in storage.data.list_socio_sessions():
        if session.status != "completed":
            continue
        for row in session.rows:
            if row.kind == "patient" and row.omega:
                counts[row.person_id] = counts.get(row.person_id, 0) + 1
    return counts


def list_socio_sessions_for_group(storage: StorageBundle, group_id: str) -> list[SocioSession]:
    sessions = [
        session for session in storage.data.list_socio_sessions() if session.group_id == group_id
    ]
    sessions.sort(
        key=lambda session: (session.session_date, session.created_at.isoformat()), reverse=True
    )
    return sessions


def get_socio_session(storage: StorageBundle, session_id: str) -> SocioSession:
    session = storage.data.get_socio_session(session_id)
    if not session:
        raise LookupError("Soziogramm nicht gefunden")
    return session


def create_socio_session(
    storage: StorageBundle, group_id: str, body: SocioSessionCreate
) -> SocioSession:
    group = storage.data.get_group(group_id)
    if not group:
        raise LookupError("Gruppe nicht gefunden")
    therapy = storage.data.get_therapy(body.therapy_id)
    if not therapy:
        raise ValueError("Therapie nicht gefunden")
    if group.therapy_ids and body.therapy_id not in group.therapy_ids:
        raise ValueError("Therapie ist dieser Gruppe nicht zugeordnet")
    date = (body.session_date or "").strip()
    if len(date) < 8:
        raise ValueError("Datum fehlt")
    label = (body.group_hour_label or "").strip() or None
    rows = [
        SocioSheet(
            person_id=row["person_id"],
            kind=row["kind"],
            name=row["name"],
            patient_number=row["patient_number"],
        )
        for row in list_socio_roster(storage, group_id)
    ]
    session = SocioSession(
        group_id=group.id,
        group_name=group.name,
        therapy_id=therapy.id,
        therapy_name=therapy.name,
        session_date=date,
        group_hour_label=label,
        status="in_progress",
        rows=rows,
    )
    return storage.data.upsert_socio_session(session)


def _winners(entries: list[SocioSheetInput], field: str) -> set[str]:
    scores = [getattr(entry, field) for entry in entries]
    best = max(scores, default=0)
    if best <= 0:
        return set()
    return {entry.person_id for entry in entries if getattr(entry, field) == best}


def _uses_member_choice(entries: list[SocioSheetInput]) -> bool:
    return any(name in entry.model_fields_set for entry in entries for name in WAHL_FIELDS)


def _counts_from_choices(entries: list[SocioSheetInput]) -> dict[str, dict[str, int]]:
    known = {entry.person_id for entry in entries}
    counts = {entry.person_id: {field: 0 for field in VOTE_FIELDS} for entry in entries}
    for entry in entries:
        for field, wahl_name in zip(VOTE_FIELDS, WAHL_FIELDS, strict=True):
            chosen = getattr(entry, wahl_name)
            if chosen is None or chosen == "":
                continue
            if chosen == entry.person_id or chosen not in known:
                raise ValueError(
                    "Die Auswahl muss ein anderes Gruppenmitglied oder ein zugeordneter Therapeut sein."
                )
            counts[chosen][field] += 1
    return counts


def save_socio_sheets(
    storage: StorageBundle, session_id: str, entries: list[SocioSheetInput]
) -> SocioSession:
    session = get_socio_session(storage, session_id)
    known = {row.person_id: row for row in session.rows}
    incoming = {entry.person_id: entry for entry in entries}
    unknown = sorted(person_id for person_id in incoming if person_id not in known)
    if unknown:
        raise ValueError("Unbekannte Zeile")
    missing = sorted(person_id for person_id in known if person_id not in incoming)
    if missing:
        raise ValueError("Für jede Zeile wird ein Soziobogen erwartet")
    limit = len(session.rows)
    for entry in entries:
        if entry.frage_1 < 1 or entry.frage_1 > 5 or entry.frage_2 < 1 or entry.frage_2 > 5:
            raise ValueError("Frage 1 und Frage 2 dürfen nur Zahlen von 1 bis 5 enthalten.")
    choice_counts = _counts_from_choices(entries) if _uses_member_choice(entries) else None
    if choice_counts is None:
        for entry in entries:
            for field in VOTE_FIELDS:
                value = getattr(entry, field)
                if value < 0 or value > limit:
                    raise ValueError(
                        "Ein Feld darf nicht grösser sein als die Anzahl der Gruppenmitglieder und Therapeuten."
                    )
        for field in VOTE_FIELDS:
            total = sum(getattr(entry, field) for entry in entries)
            if total > limit:
                raise ValueError(
                    "Pro Frage dürfen die Felder zusammen nicht mehr ergeben als Gruppenmitglieder plus Therapeuten."
                )
    scored = []
    for entry in entries:
        if choice_counts is None:
            scored.append(entry)
            continue
        received = choice_counts[entry.person_id]
        scored.append(entry.model_copy(update=received))
    alphas = _winners(scored, "einfluss")
    betas = _winners(scored, "wirklichkeit")
    omegas = _winners(scored, "gestoert")
    updated: list[SocioSheet] = []
    for row in session.rows:
        entry = next(item for item in scored if item.person_id == row.person_id)
        raw = incoming[row.person_id]
        updated.append(
            row.model_copy(
                update={
                    "frage_1": entry.frage_1,
                    "frage_2": entry.frage_2,
                    "einfluss": entry.einfluss,
                    "wirklichkeit": entry.wirklichkeit,
                    "gestoert": entry.gestoert,
                    "zusammen": entry.zusammen,
                    "kontakt": entry.kontakt,
                    "wahl_einfluss": raw.wahl_einfluss or None,
                    "wahl_wirklichkeit": raw.wahl_wirklichkeit or None,
                    "wahl_gestoert": raw.wahl_gestoert or None,
                    "wahl_zusammen": raw.wahl_zusammen or None,
                    "wahl_kontakt": raw.wahl_kontakt or None,
                    "alpha": row.person_id in alphas,
                    "beta": row.person_id in betas,
                    "omega": row.person_id in omegas,
                }
            )
        )
    session.rows = updated
    session.status = "completed"
    session.updated_at = utcnow()
    return storage.data.upsert_socio_session(session)


def socio_session_summary(session: SocioSession) -> dict:
    return {
        **session.model_dump(mode="json"),
        "questions": SOCIO_QUESTIONS,
        "row_count": len(session.rows),
    }
