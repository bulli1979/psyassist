"""Alter/Geschlecht für normierte Instrumente (z. B. SCL-K-9 Petrowski).

Das Alter stammt aus dem Altersfeld der Patientenakte und wird pro Auswertung
an der Survey-Session gespeichert. Fehlt das Altersfeld, wird es aus dem
Geburtsdatum abgeleitet.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from prom_api.models import Patient, SurveySession


def _calendar_day(moment: datetime) -> date:
    return moment.astimezone(UTC).date() if moment.tzinfo else moment.date()


def completed_years(birth: date, on: date) -> int:
    years = on.year - birth.year
    if (on.month, on.day) < (birth.month, birth.day):
        years -= 1
    return years


def age_from_birth_date(patient: Patient, on: datetime | date | None = None) -> int | None:
    """Vollendete Lebensjahre aus dem Geburtsdatum am Stichtag der Beantwortung."""
    if patient.birth_date is None:
        return None
    if isinstance(on, datetime):
        day = _calendar_day(on)
    elif isinstance(on, date):
        day = on
    elif patient.admitted_at is not None:
        day = _calendar_day(patient.admitted_at)
    else:
        day = datetime.now(UTC).date()
    if patient.birth_date > day:
        return None
    return completed_years(patient.birth_date, day)


def patient_age_for_norms(patient: Patient) -> int | None:
    """Altersfeld der Patientenakte; sonst Ableitung aus dem Geburtsdatum."""
    if patient.age is not None:
        return int(patient.age)
    return age_from_birth_date(patient)


def patient_sex_for_norms(patient: Patient) -> str | None:
    if patient.sex in ("m", "f"):
        return patient.sex
    return None


def scl_k9_norms_inputs(patient: Patient | None) -> tuple[str | None, int | None]:
    if patient is None:
        return None, None
    return patient_sex_for_norms(patient), patient_age_for_norms(patient)


def store_respondent_demographics(session: SurveySession, patient: Patient | None) -> None:
    """Altersfeld der Patientenakte und Geschlecht an der abgeschlossenen Auswertung festhalten."""
    if patient is None or session.status != "completed":
        return
    if session.respondent_age is None:
        session.respondent_age = patient_age_for_norms(patient)
    if session.respondent_sex not in ("m", "f"):
        session.respondent_sex = patient_sex_for_norms(patient)


def session_norms_inputs(
    session: SurveySession,
    patient: Patient | None,
) -> tuple[str | None, int | None]:
    """Gespeicherte Angaben der Beantwortung, sonst aktuell aus dem Patienten."""
    sex = session.respondent_sex if session.respondent_sex in ("m", "f") else None
    age = session.respondent_age
    if patient is not None:
        if sex is None:
            sex = patient_sex_for_norms(patient)
        if age is None:
            age = patient_age_for_norms(patient)
    return sex, age
