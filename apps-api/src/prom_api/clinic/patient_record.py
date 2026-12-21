"""Regeln der Patientenakte, unabhängig von HTTP."""

from __future__ import annotations

from datetime import UTC, date, datetime

from prom_api.clinic.diagnoses import collect_diagnoses
from prom_api.models import DiagnosisEntry, DiagnosisKind, Medication, Patient


class RecordError(ValueError):
    """Die Akte verletzt eine fachliche Regel."""


def _first_text(entries: list[DiagnosisEntry], kind: str) -> str | None:
    for entry in entries:
        if entry.kind == kind and entry.text.strip():
            return entry.text.strip()
    return None


def _entries_from_scalars(patient: Patient) -> list[DiagnosisEntry]:
    pairs: tuple[tuple[DiagnosisKind, str | None], ...] = (
        ("primary", patient.primary_diagnosis),
        ("secondary_organic", patient.secondary_diagnosis_organic),
        ("secondary_psychic", patient.secondary_diagnosis_psychic),
    )
    rows: list[DiagnosisEntry] = []
    for kind, raw in pairs:
        text = (raw or "").strip()
        if text:
            rows.append(DiagnosisEntry(kind=kind, text=text))
    return rows


def sync_diagnoses(patient: Patient, *, prefer_entries: bool) -> None:
    """Mehrere Haupt- und Nebendiagnosen. Die erste je Art bleibt im Einzelfeld."""
    cleaned = [
        entry.model_copy(update={"text": entry.text.strip()})
        for entry in patient.diagnosis_entries
        if entry.text.strip()
    ]
    if not prefer_entries and not cleaned:
        cleaned = _entries_from_scalars(patient)
    patient.diagnosis_entries = cleaned
    patient.primary_diagnosis = _first_text(cleaned, "primary")
    patient.secondary_diagnosis_organic = _first_text(cleaned, "secondary_organic")
    patient.secondary_diagnosis_psychic = _first_text(cleaned, "secondary_psychic")
    patient.diagnoses = collect_diagnoses(
        primary=None,
        organic=None,
        psychic=None,
        extra=[entry.text for entry in cleaned],
    )


def joined_diagnosis(patient: Patient, kind: str, fallback: str | None) -> str | None:
    texts = [
        entry.text.strip()
        for entry in patient.diagnosis_entries
        if entry.kind == kind and entry.text.strip()
    ]
    if texts:
        return "; ".join(texts)
    text = (fallback or "").strip()
    return text or None


def sync_medications(patient: Patient, *, today: date | None = None) -> None:
    """Startdatum ist der Erfassungstag. Ein Enddatum markiert das Entfernen."""
    recorded_on = today or datetime.now(UTC).date()
    kept: list[Medication] = []
    for med in patient.medications:
        name = med.name.strip()
        if not name:
            continue
        started = med.started_on or recorded_on
        ended = med.ended_on
        if ended is not None and ended < started:
            raise RecordError("Enddatum eines Medikaments liegt vor dem Startdatum.")
        kept.append(
            med.model_copy(
                update={
                    "name": name,
                    "dose": (med.dose or "").strip() or None,
                    "regimen": (med.regimen or "").strip() or None,
                    "notes": (med.notes or "").strip() or None,
                    "started_on": started,
                    "ended_on": ended,
                }
            )
        )
    patient.medications = kept


def normalize_patient(patient: Patient, *, prefer_entries: bool) -> Patient:
    number = (patient.patient_number or patient.external_ref or "").strip() or None
    patient.patient_number = number
    patient.external_ref = number
    patient.first_name = (patient.first_name or "").strip() or None
    patient.last_name = (patient.last_name or "").strip() or None
    patient.primary_diagnosis = (patient.primary_diagnosis or "").strip() or None
    patient.secondary_diagnosis_organic = (
        patient.secondary_diagnosis_organic or ""
    ).strip() or None
    patient.secondary_diagnosis_psychic = (
        patient.secondary_diagnosis_psychic or ""
    ).strip() or None
    sync_diagnoses(patient, prefer_entries=prefer_entries)
    return patient
