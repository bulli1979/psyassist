from __future__ import annotations

from typing import Any

from prom_api.scoring import compute_metrics, metrics_to_text_lines
from prom_api.storage import StorageBundle


def completed_sessions_to_documents(storage: StorageBundle) -> list[dict[str, Any]]:
    """Completed SurveySessions aus lokaler App-DB → RAG-Dokumente."""
    docs: list[dict[str, Any]] = []
    # LocalDataStore: surveys als Dateien; Protocol hat kein list_all — über Patienten gehen
    patients = storage.data.list_patients()
    seen: set[str] = set()
    for patient in patients:
        for session in storage.data.list_surveys_for_patient(patient.id):
            if session.status != "completed":
                continue
            if session.uuid in seen:
                continue
            seen.add(session.uuid)
            docs.append(
                _session_doc(session.model_dump(mode="json"), patient.model_dump(mode="json"))
            )

    # Orphan-Surveys (falls list über Patienten nichts findet): local store glob
    extra = _scan_all_surveys(storage)
    for session in extra:
        if session.get("uuid") in seen:
            continue
        if session.get("status") != "completed":
            continue
        seen.add(str(session["uuid"]))
        docs.append(_session_doc(session, None))
    return docs


def _scan_all_surveys(storage: StorageBundle) -> list[dict[str, Any]]:
    data = storage.data
    if hasattr(data, "_all_surveys"):
        return [s.model_dump(mode="json") for s in data._all_surveys()]  # type: ignore[attr-defined]
    return []


def _session_doc(session: dict[str, Any], patient: dict[str, Any] | None) -> dict[str, Any]:
    answers = session.get("answers") or {}
    # Session kann ältere MVP-Metriken haben — für Ingest frisch nach Klinikformel
    metrics = compute_metrics(answers) if answers else (session.get("metrics") or {})
    lines = ["PROM-Umfrage (lokale Erfassung)", f"session={session.get('uuid')}"]
    if patient:
        lines.append(f"patient_ref={patient.get('external_ref') or patient.get('id')}")
        if patient.get("age") is not None:
            lines.append(f"alter={patient.get('age')}")
        if patient.get("sex"):
            lines.append(f"geschlecht={patient.get('sex')}")
        if patient.get("diagnoses"):
            lines.append("diagnosen=" + ", ".join(patient["diagnoses"]))
    lines.append("antworten:")
    for k, v in answers.items():
        lines.append(f"  {k}: {v}")
    lines.extend(metrics_to_text_lines(metrics))
    return {
        "id": f"local-{session.get('uuid')}",
        "text": "\n".join(lines),
        "source": "local_db",
        "patient_id": session.get("patient_id"),
        "session_uuid": session.get("uuid"),
        "lang": "de",
        "metrics": metrics,
    }
