from datetime import date, datetime, UTC

from prom_api.clinic.norms_demographics import (
    age_from_birth_date,
    session_norms_inputs,
    store_respondent_demographics,
)
from prom_api.models import Patient, SurveySession


def test_age_from_birth_date_uses_answer_day():
    patient = Patient(id="p", birth_date=date(1990, 6, 15), age=99)
    before = age_from_birth_date(patient, datetime(2026, 6, 14, tzinfo=UTC))
    after = age_from_birth_date(patient, datetime(2026, 6, 15, tzinfo=UTC))
    assert before == 35
    assert after == 36


def test_completed_session_stores_patient_age_field():
    patient = Patient(id="p", age=42, birth_date=date(1989, 4, 12), sex="m")
    session = SurveySession(
        patient_id="p",
        status="completed",
        completed_at=datetime(2026, 12, 20, tzinfo=UTC),
        questionnaire_id="scl_k9",
    )
    store_respondent_demographics(session, patient)
    assert session.respondent_age == 42
    assert session.respondent_sex == "m"

    patient.age = 50
    store_respondent_demographics(session, patient)
    assert session.respondent_age == 42
    sex, age = session_norms_inputs(session, patient)
    assert (sex, age) == ("m", 42)
