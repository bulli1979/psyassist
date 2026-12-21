from __future__ import annotations


def patient_payload(**overrides):
    """Minimale Pflichtfelder für POST /graph/patients."""
    base = {
        "patient_number": "1001",
        "first_name": "Max",
        "last_name": "Muster",
        "care_setting": "ambulant",
        "primary_diagnosis": "F32.1",
        "age": 40,
        "sex": "m",
        "diagnoses": [],
        "medications": [],
    }
    base.update(overrides)
    return base
