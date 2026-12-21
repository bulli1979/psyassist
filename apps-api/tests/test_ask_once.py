from __future__ import annotations

from datetime import datetime, timezone

from prom_api.models import Patient, SurveySession
from prom_api.questionnaires.loader import clear_questionnaire_caches, load_questionnaire
from prom_api.storage import StorageBundle
from prom_api.storage.local import LocalDataStore, LocalDocumentStore, LocalGraphStore, LocalVectorStore
from prom_api.surveys.ask_once import (
    ask_once_item_ids,
    omit_ask_once_ids,
    prior_ask_once_answers,
    seed_ask_once_answers,
)


def _bundle(tmp_path) -> StorageBundle:
    return StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )


def test_jipsi_sozio_items_are_ask_once():
    clear_questionnaire_caches()
    ids = ask_once_item_ids("jipsi")
    assert ids == {f"Q{i:02d}" for i in range(3, 13)}
    q = load_questionnaire("jipsi")
    assert q.version.startswith("1.3")


def test_omit_and_seed_from_prior_completed(tmp_path):
    storage = _bundle(tmp_path)
    patient = Patient(id="p-ask-once", patient_number="9001", sex="f", age=40)
    storage.data.upsert_patient(patient)

    first = SurveySession(
        uuid="s-once-1",
        patient_id=patient.id,
        questionnaire_id="jipsi",
        definition_version="jipsi-1.3.0",
        status="completed",
        answers={"Q03": 1, "Q04": 0, "Q05": 1, "EDDEP04": 2},
        completed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    storage.data.upsert_survey(first)

    draft = SurveySession(
        uuid="s-once-2",
        patient_id=patient.id,
        questionnaire_id="jipsi",
        definition_version="jipsi-1.3.0",
        status="draft",
        answers={},
    )
    storage.data.upsert_survey(draft)

    prior = prior_ask_once_answers(
        storage, patient_id=patient.id, questionnaire_id="jipsi", exclude_session_uuid=draft.uuid
    )
    assert prior["Q03"] == 1
    assert prior["Q04"] == 0
    assert "EDDEP04" not in prior

    omit = omit_ask_once_ids(storage, draft)
    assert set(omit) >= {"Q03", "Q04", "Q05"}
    assert "EDDEP04" not in omit

    seeded = seed_ask_once_answers(storage, draft)
    assert seeded.answers["Q03"] == 1
    assert seeded.answers["Q04"] == 0
