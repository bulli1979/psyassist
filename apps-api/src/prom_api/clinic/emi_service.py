from __future__ import annotations

from typing import TYPE_CHECKING

from prom_api.models import EmiParticipant, EmiScoreEntry, EmiSession, EmiSessionCreate, utcnow

if TYPE_CHECKING:
    from prom_api.storage.factory import StorageBundle


def _display_name(first: str | None, last: str | None) -> str:
    parts = [p for p in [(first or "").strip(), (last or "").strip()] if p]
    return " ".join(parts) if parts else "—"


def list_group_members(storage: StorageBundle, group_id: str) -> list[dict]:
    members = []
    for patient in storage.data.list_patients():
        if patient.group_id != group_id or patient.discharged_at is not None:
            continue
        members.append(
            {
                "id": patient.id,
                "patient_number": patient.patient_number or patient.external_ref,
                "first_name": patient.first_name,
                "last_name": patient.last_name,
                "display_name": _display_name(patient.first_name, patient.last_name),
            }
        )
    members.sort(
        key=lambda m: ((m["last_name"] or "").casefold(), (m["first_name"] or "").casefold())
    )
    return members


def list_emi_sessions_for_group(storage: StorageBundle, group_id: str) -> list[EmiSession]:
    sessions = [s for s in storage.data.list_emi_sessions() if s.group_id == group_id]
    sessions.sort(key=lambda s: (s.session_date, s.created_at.isoformat()), reverse=True)
    return sessions


def get_emi_session(storage: StorageBundle, session_id: str) -> EmiSession:
    session = storage.data.get_emi_session(session_id)
    if not session:
        raise LookupError("EMI-Lauf nicht gefunden")
    return session


def create_emi_session(storage: StorageBundle, group_id: str, body: EmiSessionCreate) -> EmiSession:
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
    members = list_group_members(storage, group_id)
    participants = [
        EmiParticipant(
            patient_id=m["id"],
            patient_number=m["patient_number"],
            first_name=m["first_name"],
            last_name=m["last_name"],
        )
        for m in members
    ]

    session = EmiSession(
        group_id=group.id,
        group_name=group.name,
        therapy_id=therapy.id,
        therapy_name=therapy.name,
        session_date=date,
        group_hour_label=label,
        status="in_progress",
        participants=participants,
    )
    return storage.data.upsert_emi_session(session)


def _latest_score(storage: StorageBundle, patient_id: str) -> int | None:
    best_key: tuple[str, str] | None = None
    best_score: int | None = None
    for session in storage.data.list_emi_sessions():
        for participant in session.participants:
            if participant.patient_id != patient_id or participant.emi_score is None:
                continue
            key = (session.session_date, session.updated_at.isoformat())
            if best_key is None or key > best_key:
                best_key = key
                best_score = int(participant.emi_score)
    return best_score


def _sync_patient_emi(storage: StorageBundle, patient_ids: set[str]) -> None:
    for patient_id in patient_ids:
        patient = storage.data.get_patient(patient_id)
        if patient is None:
            continue
        patient.emi_score = _latest_score(storage, patient_id)
        patient.updated_at = utcnow()
        stored = storage.data.upsert_patient(patient)
        storage.graph.upsert_patient_node(stored)


def save_emi_scores(
    storage: StorageBundle, session_id: str, scores: list[EmiScoreEntry]
) -> EmiSession:
    session = get_emi_session(storage, session_id)
    incoming = {entry.patient_id: entry.emi_score for entry in scores}
    known = {participant.patient_id for participant in session.participants}
    unknown = sorted(pid for pid in incoming if pid not in known)
    if unknown:
        raise ValueError("Unbekannter Teilnehmer")
    now = utcnow()
    updated: list[EmiParticipant] = []
    for participant in session.participants:
        if participant.patient_id not in incoming:
            updated.append(participant)
            continue
        score = incoming[participant.patient_id]
        updated.append(
            participant.model_copy(
                update={
                    "emi_score": score,
                    "status": "done" if score is not None else "open",
                    "completed_at": now if score is not None else None,
                }
            )
        )
    session.participants = updated
    session.updated_at = now
    if updated and all(participant.status == "done" for participant in updated):
        session.status = "completed"
    elif session.status == "completed":
        session.status = "in_progress"
    stored = storage.data.upsert_emi_session(session)
    _sync_patient_emi(storage, {participant.patient_id for participant in stored.participants})
    return stored


def emi_session_summary(session: EmiSession) -> dict:
    done = sum(1 for p in session.participants if p.status == "done")
    total = len(session.participants)
    return {
        **session.model_dump(mode="json"),
        "completed_count": done,
        "participant_count": total,
    }
