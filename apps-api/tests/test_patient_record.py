from datetime import date

import pytest

from prom_api.clinic.patient_record import (
    RecordError,
    joined_diagnosis,
    normalize_patient,
    sync_medications,
)
from prom_api.models import DiagnosisEntry, Medication, Patient


def test_normalize_copies_number_and_keeps_first_diagnosis_per_kind():
    patient = Patient(
        patient_number="  12 ",
        first_name="  Eva ",
        last_name=" ",
        diagnosis_entries=[
            DiagnosisEntry(kind="primary", text=" F32.1 "),
            DiagnosisEntry(kind="primary", text="F33.1"),
            DiagnosisEntry(kind="secondary_organic", text="K50.0"),
        ],
    )
    normalize_patient(patient, prefer_entries=True)
    assert patient.patient_number == "12"
    assert patient.external_ref == "12"
    assert patient.first_name == "Eva"
    assert patient.last_name is None
    assert patient.primary_diagnosis == "F32.1"
    assert patient.secondary_diagnosis_organic == "K50.0"
    assert patient.diagnoses == ["F32.1", "F33.1", "K50.0"]


def test_normalize_builds_entries_from_scalar_fields():
    patient = Patient(primary_diagnosis=" F40.1 ")
    normalize_patient(patient, prefer_entries=False)
    assert [entry.text for entry in patient.diagnosis_entries] == ["F40.1"]


def test_joined_diagnosis_uses_entries_then_fallback():
    patient = Patient(
        diagnosis_entries=[
            DiagnosisEntry(kind="primary", text="F32.1"),
            DiagnosisEntry(kind="primary", text="F33.1"),
        ]
    )
    assert joined_diagnosis(patient, "primary", "alt") == "F32.1; F33.1"
    assert joined_diagnosis(Patient(), "primary", " F40.1 ") == "F40.1"
    assert joined_diagnosis(Patient(), "primary", "  ") is None


def test_medication_end_before_start_is_rejected():
    patient = Patient(
        medications=[
            Medication(
                name=" Aza ",
                dose=" 50mg ",
                started_on=date(2026, 2, 2),
                ended_on=date(2026, 2, 1),
            )
        ]
    )
    with pytest.raises(RecordError):
        sync_medications(patient, today=date(2026, 3, 1))


def test_medication_gets_recorded_start_and_trimmed_fields():
    patient = Patient(
        medications=[Medication(name="  ", dose=" "), Medication(name="Aza", dose=" 50mg ")]
    )
    sync_medications(patient, today=date(2026, 3, 1))
    assert len(patient.medications) == 1
    assert patient.medications[0].name == "Aza"
    assert patient.medications[0].dose == "50mg"
    assert patient.medications[0].started_on == date(2026, 3, 1)
