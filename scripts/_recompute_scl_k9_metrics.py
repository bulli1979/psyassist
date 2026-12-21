"""SCL-K-9 Metriken/Perzentile neu berechnen (nach Demografie-Fix) und PDFs aktualisieren."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
_REPO = _SCRIPT.parents[1]
_api_src = _REPO / "apps-api" / "src"
if _api_src.is_dir():
    sys.path.insert(0, str(_api_src))

from prom_api.clinic.norms_demographics import (  # noqa: E402
    patient_age_for_norms,
    session_norms_inputs,
    store_respondent_demographics,
)
from prom_api.deps import get_storage  # noqa: E402
from prom_api.reports.session_pdfs import generate_reports_after_session  # noqa: E402
from prom_api.scoring import compute_metrics_for_questionnaire  # noqa: E402

# Demo-Patienten ohne Geburtsdatum (Perzentil Petrowski)
_DEFAULT_BIRTH: dict[str, date] = {
    "1008": date(1989, 4, 12),
    "1009": date(1991, 8, 3),
    "1010": date(1993, 11, 20),
}


def main() -> None:
    storage = get_storage()
    updated_patients = 0
    for patient in storage.data.list_patients():
        num = patient.patient_number or ""
        if patient.birth_date is None and num in _DEFAULT_BIRTH:
            patient.birth_date = _DEFAULT_BIRTH[num]
            patient.age = patient_age_for_norms(patient)
            storage.data.upsert_patient(patient)
            storage.graph.upsert_patient_node(patient)
            updated_patients += 1
        elif patient.age is None and patient.birth_date is not None:
            patient.age = patient_age_for_norms(patient)
            storage.data.upsert_patient(patient)
            storage.graph.upsert_patient_node(patient)
            updated_patients += 1

    scl_sessions = 0
    reports = 0
    patients_touch: set[str] = set()
    for patient in storage.data.list_patients():
        for session in storage.data.list_surveys_for_patient(patient.id):
            if session.status != "completed":
                continue
            # Alter neu aus dem Altersfeld der Patientenakte übernehmen.
            session.respondent_age = patient_age_for_norms(patient)
            store_respondent_demographics(session, patient)
            storage.data.upsert_survey(session)
            if (session.questionnaire_id or "").casefold() != "scl_k9":
                continue
            sex, age = session_norms_inputs(session, patient)
            session.metrics = compute_metrics_for_questionnaire(
                session.questionnaire_id,
                session.answers or {},
                sex=sex,
                age=age,
            )
            storage.data.upsert_survey(session)
            scl_sessions += 1
            patients_touch.add(patient.id)

    for pid in patients_touch:
        sessions = [
            s
            for s in storage.data.list_surveys_for_patient(pid)
            if s.status == "completed"
        ]
        if not sessions:
            continue
        sessions.sort(key=lambda s: (s.completed_at or "", s.uuid))
        if generate_reports_after_session(storage, sessions[-1].uuid).get("status") == "ok":
            reports += 1

    print(
        f"Patienten Demografie: {updated_patients}, "
        f"SCL Sessions: {scl_sessions}, Berichte: {reports}"
    )


if __name__ == "__main__":
    main()