from prom_api.ingest.local_db import completed_sessions_to_documents
from prom_api.models import Patient, SurveySession
from prom_api.storage import StorageBundle
from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)


def test_only_completed_sessions_become_documents(tmp_path):
    storage = StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )
    patient = storage.data.upsert_patient(
        Patient(id="p1", external_ref="12", age=40, sex="f", diagnoses=["F32.1"])
    )
    storage.data.upsert_survey(
        SurveySession(
            patient_id=patient.id,
            status="completed",
            answers={"GLOBAL02": 3},
        )
    )
    storage.data.upsert_survey(SurveySession(patient_id=patient.id, status="draft"))

    docs = completed_sessions_to_documents(storage)
    assert len(docs) == 1
    assert docs[0]["source"] == "local_db"
    assert docs[0]["patient_id"] == "p1"
    assert "patient_ref=12" in docs[0]["text"]
    assert "GLOBAL02: 3" in docs[0]["text"]
