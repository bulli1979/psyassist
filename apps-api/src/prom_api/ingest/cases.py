"""Importierte Zeilen werden Patienten mit 1..n abgeschlossenen Befragungen."""

from __future__ import annotations

from typing import Any

from prom_api.ingest.csv_import import safe_id_part
from prom_api.models import Patient, SurveySession, utcnow
from prom_api.scoring import compute_metrics
from prom_api.storage import StorageBundle

# Harte Obergrenze, solange der volle Datensatz nicht importiert werden soll.
# Gezählt werden Personen. Alle Befragungen dieser Personen bleiben dabei erhalten.
IMPORT_PATIENT_LIMIT = 90

_IDENTITY_KEYS = {
    "id",
    "patient_id",
    "token",
    "seed",
    "participant_id",
    "response_id",
    "submitdate",
    "startdate",
    "datestamp",
    "lastpage",
}


def cap_import_rows(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    """Die ersten IMPORT_PATIENT_LIMIT Personen, jeweils mit allen Befragungen.

    True, wenn weitere Personen in der Datei stehen und wegfallen.
    """
    chosen: list[str] = []
    seen: set[str] = set()
    for index, row in enumerate(rows):
        key = person_key(row) or f"row-{index}"
        if key in seen:
            continue
        if len(chosen) >= IMPORT_PATIENT_LIMIT:
            break
        seen.add(key)
        chosen.append(key)
    allowed = set(chosen)
    kept = [row for index, row in enumerate(rows) if (person_key(row) or f"row-{index}") in allowed]
    truncated = len(kept) < len(rows)
    return kept, truncated


def person_key(row: dict[str, Any]) -> str:
    """Person über CSV-ID, Token oder sonst die Antwort-ID."""
    for key in ("patient_id", "token", "participant_id", "seed"):
        value = row.get(key)
        if value not in (None, ""):
            return str(value)
    for key in ("id", "response_id"):
        value = row.get(key)
        if value not in (None, ""):
            return str(value)
    return ""


def response_key(row: dict[str, Any], index: int) -> str:
    for key in ("id", "response_id"):
        value = row.get(key)
        if value not in (None, ""):
            return str(value)
    return str(index)


def map_sex(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"m", "männlich", "maennlich", "male", "0"}:
            return "m"
        if text in {"f", "w", "weiblich", "female", "1"}:
            return "f"
        if text in {"d", "divers", "anderes", "other", "2"}:
            return "d"
        if text in {"u", "unbekannt"}:
            return "u"
        return None
    if isinstance(value, int | float) and float(value) == int(value):
        return {0: "m", 1: "f", 2: "d"}.get(int(value))
    return None


def map_age(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        age = int(value)
    except (TypeError, ValueError):
        return None
    if 0 <= age <= 120:
        return age
    return None


def _wave(row: dict[str, Any]) -> int:
    try:
        return int(row.get("Messzeitpunkt"))
    except (TypeError, ValueError):
        return 999


def _diagnosis(row: dict[str, Any]) -> str | None:
    raw = row.get("Hauptdiagnose")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def _answers(row: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in row.items()
        if not str(key).startswith("_") and key not in _IDENTITY_KEYS and value not in (None, "")
    }


def import_response_cases(
    storage: StorageBundle,
    rows: list[dict[str, Any]],
    *,
    source: str,
    batch: str,
) -> dict[str, Any]:
    """Legt je Person einen Patienten an und je Zeile eine abgeschlossene Befragung.

    Dieselbe Person und dieselbe Zeile werden bei einem erneuten Import aktualisiert.
    """
    grouped: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    for index, row in enumerate(rows):
        key = person_key(row) or f"row-{index}"
        grouped.setdefault(key, []).append((index, row))

    links: dict[str, dict[str, str]] = {}
    surveys = 0
    for key, items in grouped.items():
        items.sort(key=lambda item: _wave(item[1]))
        pid = safe_id_part(f"pt-{source}-{key}", limit=80)
        patient = _patient_for(storage, pid, key, source, [row for _, row in items])
        storage.data.upsert_patient(patient)
        storage.graph.upsert_patient_node(patient)
        for index, row in items:
            rid = response_key(row, index)
            sid = safe_id_part(f"sv-{source}-{batch}-{rid}", limit=120)
            _upsert_survey(storage, sid, pid, batch, row)
            links[rid] = {"patient_id": pid, "session_uuid": sid}
            surveys += 1

    return {"patients": len(grouped), "surveys": surveys, "links": links}


def attach_case_links(docs: list[dict[str, Any]], links: dict[str, dict[str, str]]) -> None:
    for doc in docs:
        rid = str(doc.get("response_id") or "")
        link = links.get(rid)
        if not link:
            continue
        doc["patient_id"] = link["patient_id"]
        doc["session_uuid"] = link["session_uuid"]


def _patient_for(
    storage: StorageBundle,
    pid: str,
    external_ref: str,
    source: str,
    rows: list[dict[str, Any]],
) -> Patient:
    existing = storage.data.get_patient(pid)
    age = existing.age if existing else None
    sex = existing.sex if existing else None
    diagnoses = list(existing.diagnoses) if existing else []
    profile = dict(existing.profile) if existing else {}
    setting = profile.get("setting")
    for row in rows:
        if age is None:
            age = map_age(row.get("Q01T0"))
        if sex is None:
            sex = map_sex(row.get("Q02T0"))
        diagnosis = _diagnosis(row)
        if diagnosis and diagnosis not in diagnoses:
            diagnoses.append(diagnosis)
        if setting in (None, "") and row.get("Setting") not in (None, ""):
            setting = row.get("Setting")
    profile["import_source"] = source
    if setting not in (None, ""):
        profile["setting"] = setting
    patient = Patient(
        id=pid,
        external_ref=external_ref,
        age=age,
        sex=sex,  # type: ignore[arg-type]
        diagnoses=diagnoses,
        medications=list(existing.medications) if existing else [],
        profile=profile,
    )
    if existing:
        patient.created_at = existing.created_at
    return patient


def _upsert_survey(
    storage: StorageBundle,
    sid: str,
    patient_id: str,
    batch: str,
    row: dict[str, Any],
) -> None:
    answers = _answers(row)
    existing = storage.data.get_survey(sid)
    session = SurveySession(
        uuid=sid,
        patient_id=patient_id,
        status="completed",
        answers=answers,
        metrics=compute_metrics(answers),
        progress_index=len(answers),
        definition_version=f"import-{batch}"[:120],
        completed_at=existing.completed_at if existing and existing.completed_at else utcnow(),
    )
    if existing:
        session.created_at = existing.created_at
    storage.data.upsert_survey(session)
