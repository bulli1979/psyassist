from __future__ import annotations

from pathlib import Path

from prom_api.models import QuestionnaireRegistryEntry, QuestionnaireRegistryUpdate
from prom_api.questionnaires.registry import (
    default_questionnaire_id,
    get_registry_entry,
    list_registry_questionnaires,
    seed_questionnaires_if_needed,
    update_registry_entry,
)
from prom_api.storage import StorageBundle
from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)


def _bundle(tmp_path: Path) -> StorageBundle:
    return StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )


def test_seed_from_index_json(tmp_path: Path):
    storage = _bundle(tmp_path)
    assert storage.data.list_questionnaires() == []
    seeded = seed_questionnaires_if_needed(storage)
    assert len(seeded) >= 2
    ids = {e.id for e in seeded}
    assert {"jipsi", "screening", "scl_k9", "ebi"} <= ids
    jipsi = storage.data.get_questionnaire("jipsi")
    assert jipsi is not None
    assert jipsi.file == "jipsi.v1.json"
    assert jipsi.status == "active"
    assert default_questionnaire_id(storage) == "jipsi"
    again = seed_questionnaires_if_needed(storage)
    assert len(again) == len(seeded)


def test_list_active_includes_synced_catalog(tmp_path: Path):
    storage = _bundle(tmp_path)
    seed_questionnaires_if_needed(storage)
    active = list_registry_questionnaires(storage, active_only=True)
    ids = {i["id"] for i in active}
    assert {"jipsi", "screening", "scl_k9", "ace_d", "ebi", "opd_kf", "entlassung"} <= ids
    assert all(i["status"] == "active" for i in active)


def test_index_version_resync_reactivates_drafts(tmp_path: Path):
    storage = _bundle(tmp_path)
    seed_questionnaires_if_needed(storage)
    update_registry_entry(storage, "scl_k9", QuestionnaireRegistryUpdate(status="draft"))
    assert get_registry_entry(storage, "scl_k9").status == "draft"

    # Gleiche Index-Version: Admin-Status bleibt
    seed_questionnaires_if_needed(storage)
    assert get_registry_entry(storage, "scl_k9").status == "draft"

    # Neue Index-Version erzwingt Sync
    settings = storage.data.get_app_settings()
    settings["questionnaires_index_version"] = 0
    storage.data.set_app_settings(settings)
    seed_questionnaires_if_needed(storage)
    assert get_registry_entry(storage, "scl_k9").status == "active"


def test_update_status_and_default(tmp_path: Path):
    storage = _bundle(tmp_path)
    seed_questionnaires_if_needed(storage)
    updated = update_registry_entry(
        storage,
        "screening",
        QuestionnaireRegistryUpdate(status="draft", is_default=True),
    )
    assert updated.status == "draft"
    assert updated.is_default is True
    assert default_questionnaire_id(storage) == "screening"
    jipsi = get_registry_entry(storage, "jipsi")
    assert jipsi is not None
    assert jipsi.is_default is False


def test_update_rejects_path_in_filename(tmp_path: Path):
    storage = _bundle(tmp_path)
    seed_questionnaires_if_needed(storage)
    try:
        update_registry_entry(
            storage,
            "jipsi",
            QuestionnaireRegistryUpdate(file="../evil.json"),
        )
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "Dateiname" in str(exc)


def test_local_store_questionnaire_roundtrip(tmp_path: Path):
    store = LocalDataStore(tmp_path / "db")
    entry = QuestionnaireRegistryEntry(
        id="demo",
        title="Demo",
        file="demo.v1.json",
        status="active",
    )
    store.upsert_questionnaire(entry)
    got = store.get_questionnaire("demo")
    assert got is not None
    assert got.file == "demo.v1.json"
    assert len(store.list_questionnaires()) == 1
