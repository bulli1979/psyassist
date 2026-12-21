"""Hält eine genannte Patientennummer im Chat fest und baut Quellen-Links."""

from __future__ import annotations

import re
from typing import Any

from prom_api.models import Patient
from prom_api.storage import StorageBundle

_MENTION = re.compile(
    r"\bpatient(?:en)?(?:\s*(?:nr\.?|nummer|id))?\s*#?\s*(\d+)\b",
    re.IGNORECASE,
)
_EXPLICIT_ID = re.compile(r"\b(pt-[A-Za-z0-9][A-Za-z0-9._-]*)\b")
_MZ_IN_TEXT = re.compile(r"Messzeitpunkt[=:\s]+(\d+)", re.IGNORECASE)


def resolve_named_patients(storage: StorageBundle, message: str) -> list[Patient]:
    """Patienten, die die Frage ausdrücklich mit Nummer oder ID nennt."""
    by_ref: dict[str, Patient] = {}
    by_id: dict[str, Patient] = {}
    for patient in storage.data.list_patients():
        by_id[patient.id] = patient
        if patient.external_ref not in (None, ""):
            by_ref.setdefault(str(patient.external_ref), patient)

    found: list[Patient] = []
    seen: set[str] = set()

    def add(patient: Patient | None) -> None:
        if patient is None or patient.id in seen:
            return
        seen.add(patient.id)
        found.append(patient)

    for match in _EXPLICIT_ID.finditer(message):
        add(by_id.get(match.group(1)))
    for match in _MENTION.finditer(message):
        number = match.group(1)
        add(by_ref.get(number) or by_id.get(f"pt-csv-{number}") or by_id.get(number))
    return found


def context_blocks(storage: StorageBundle, hits: list[dict[str, Any]], *, limit: int) -> list[str]:
    blocks: list[str] = []
    for hit in hits[:limit]:
        text = str((hit.get("payload") or {}).get("text") or "").strip()
        if not text:
            continue
        blocks.append(f"{_label(storage, hit)}\n{text[:1200]}")
    return blocks


def build_citations(storage: StorageBundle, hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    citations: list[dict[str, Any]] = []
    seen: set[str] = set()
    for hit in hits:
        payload = hit.get("payload") or {}
        patient_id = str(payload.get("patient_id") or "")
        patient = storage.data.get_patient(patient_id) if patient_id else None
        ref = (patient.external_ref if patient and patient.external_ref else patient_id) or "Quelle"
        mz = _messzeitpunkt(storage, hit)
        document = str(payload.get("document") or "") or _document_key(patient, mz)
        dedupe = document or f"{hit.get('id')}"
        if dedupe in seen:
            continue
        seen.add(dedupe)
        if (
            document.endswith("zusammenfassung.pdf")
            or payload.get("document_kind") == "zusammenfassung"
        ):
            title = f"Patient {ref} · Zusammenfassung"
        else:
            title = f"Patient {ref}"
            if mz:
                title += f" · Messzeitpunkt {mz}"
            if document and "befragung-" in document:
                title += " · Befragung"
        filename = document.split("/")[-1] if document else ""
        href = ""
        if patient_id and filename:
            href = f"/graph/patients/{patient_id}/documents/{filename}"
        text = str(payload.get("text") or "").strip().replace("\n", " ")
        citations.append(
            {
                "title": title,
                "snippet": text[:180],
                "patient_id": patient_id,
                "document": document,
                "href": href,
            }
        )
    return citations


def with_patient_summaries(
    storage: StorageBundle,
    patients: list[Patient],
    hits: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Zusammenfassung steht bei einer genannten Person immer vor den übrigen Treffern."""
    if not patients:
        return hits
    summaries = patient_summary_hits(storage, patients)
    if not hits:
        return summaries + survey_fallback_hits(storage, patients)
    return summaries + hits


def patient_summary_hits(storage: StorageBundle, patients: list[Patient]) -> list[dict[str, Any]]:
    """Überblick über alle Messzeitpunkte plus Verweis auf die Zusammenfassungs-PDF."""
    hits: list[dict[str, Any]] = []
    for patient in patients:
        document = str(patient.profile.get("zusammenfassung") or "")
        ref = patient.external_ref or patient.id
        lines = [
            f"Zusammenfassung Patient {ref} (id {patient.id}).",
            f"Alter {patient.age if patient.age is not None else 'unbekannt'}, "
            f"Geschlecht {patient.sex or 'unbekannt'}.",
        ]
        if patient.diagnoses:
            lines.append("Diagnosen: " + ", ".join(patient.diagnoses))
        sessions = sorted(
            storage.data.list_surveys_for_patient(patient.id),
            key=lambda session: _wave_sort(session.answers.get("Messzeitpunkt")),
        )
        if not sessions:
            lines.append("Keine abgeschlossenen Befragungen.")
        for session in sessions:
            mz = session.answers.get("Messzeitpunkt", "—")
            diagnosis = session.answers.get("Hauptdiagnose", "—")
            scores = (session.metrics or {}).get("scores") or {}
            score_bits = [
                f"{key}={scores[key]}"
                for key in (
                    "funktion_t",
                    "schlaf_t",
                    "erschoepfung_t",
                    "schmerz_t",
                    "angst_t",
                    "depression_t",
                    "sozial_t",
                    "gesamtwert_z",
                    "gesamtwert_band",
                )
                if key in scores
            ]
            lines.append(
                f"Messzeitpunkt {mz}, Hauptdiagnose {diagnosis}"
                + (": " + ", ".join(score_bits) if score_bits else ".")
            )
        if document:
            lines.append(f"PDF-Zusammenfassung: {document}")
        hits.append(
            {
                "id": f"summary-{patient.id}",
                "score": 2.0,
                "payload": {
                    "text": "\n".join(lines),
                    "patient_id": patient.id,
                    "document": document,
                    "document_kind": "zusammenfassung",
                },
            }
        )
    return hits


def survey_fallback_hits(storage: StorageBundle, patients: list[Patient]) -> list[dict[str, Any]]:
    """Wenn die Vektorsuche den genannten Patienten nicht enthält, seine Befragungen nehmen."""
    hits: list[dict[str, Any]] = []
    for patient in patients:
        for session in storage.data.list_surveys_for_patient(patient.id):
            mz = session.answers.get("Messzeitpunkt", "")
            diagnosis = session.answers.get("Hauptdiagnose", "")
            text = (
                f"Patient {patient.external_ref or patient.id}, Messzeitpunkt {mz}. "
                f"Hauptdiagnose {diagnosis}. Kennzahlen: {session.metrics}"
            )
            hits.append(
                {
                    "id": session.uuid,
                    "score": 1.0,
                    "payload": {
                        "text": text,
                        "patient_id": patient.id,
                        "session_uuid": session.uuid,
                    },
                }
            )
    return hits


def _wave_sort(value: Any) -> tuple[int, str]:
    text = "" if value is None else str(value)
    try:
        return (int(float(text)), text)
    except ValueError:
        return (999, text)


def _label(storage: StorageBundle, hit: dict[str, Any]) -> str:
    payload = hit.get("payload") or {}
    patient_id = str(payload.get("patient_id") or "")
    patient = storage.data.get_patient(patient_id) if patient_id else None
    ref = patient.external_ref if patient and patient.external_ref else patient_id or "unbekannt"
    mz = _messzeitpunkt(storage, hit)
    wave = f", Messzeitpunkt {mz}" if mz else ""
    return f"Patient {ref} (id {patient_id or 'unbekannt'}){wave}"


def _messzeitpunkt(storage: StorageBundle, hit: dict[str, Any]) -> str:
    payload = hit.get("payload") or {}
    session_id = str(payload.get("session_uuid") or "")
    if session_id:
        session = storage.data.get_survey(session_id)
        if session is not None and session.answers.get("Messzeitpunkt") not in (None, ""):
            return str(session.answers["Messzeitpunkt"])
    match = _MZ_IN_TEXT.search(str(payload.get("text") or ""))
    return match.group(1) if match else ""


def _document_key(patient: Patient | None, messzeitpunkt: str) -> str:
    if patient is None:
        return ""
    reports = patient.profile.get("reports") or []
    for item in reports:
        if not isinstance(item, dict):
            continue
        if messzeitpunkt and str(item.get("messzeitpunkt")) == messzeitpunkt:
            return str(item.get("befragung") or "")
    if not messzeitpunkt:
        return str(patient.profile.get("zusammenfassung") or "")
    return str(patient.profile.get("zusammenfassung") or "")
