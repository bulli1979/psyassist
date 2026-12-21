from datetime import UTC, datetime

from prom_api.clinic.measurement_export import measurement_rows
from prom_api.models import MeasurementWave, Patient, SurveySession
from prom_api.storage import StorageBundle
from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)


def test_export_keeps_completed_scores_and_drops_names(tmp_path):
    storage = StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )
    patient = storage.data.upsert_patient(
        Patient(id="p1", patient_number="12", first_name="Eva", last_name="Beispiel")
    )
    wave = storage.data.upsert_wave(
        MeasurementWave(
            patient_id=patient.id,
            wave_number=2,
            label="bei Aufnahme",
            access_code="ABCDEFGHJK",
            valid_from=datetime(2026, 1, 1, tzinfo=UTC),
            valid_until=datetime(2026, 1, 5, tzinfo=UTC),
        )
    )
    storage.data.upsert_survey(
        SurveySession(
            patient_id=patient.id,
            wave_id=wave.id,
            questionnaire_id="jipsi",
            status="completed",
            completed_at=datetime(2026, 1, 2, tzinfo=UTC),
            metrics={"scores": {"angst_t": 61, "leer": "", "flag": True}},
        )
    )
    storage.data.upsert_survey(
        SurveySession(patient_id=patient.id, questionnaire_id="screening", status="draft")
    )

    rows = measurement_rows(storage, [patient])
    assert len(rows) == 1
    assert rows[0]["patient_number"] == "12"
    assert rows[0]["wave_number"] == 2
    assert rows[0]["scores"] == {"angst_t": 61}
    assert "first_name" not in rows[0]
    assert "birth_date" not in rows[0]
