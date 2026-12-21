from __future__ import annotations

from pathlib import Path

from prom_api.storage import StorageBundle
from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)
from prom_api.waves.plan import (
    WavePlanAssignmentPatch,
    WaveAssignmentUpdate,
    filter_wave_plan_to_allowed,
    load_wave_plan,
    load_wave_plan_bundle_defaults,
    load_wave_plan_defaults,
    save_wave_plan_assignments,
    seed_wave_plan_if_needed,
    wave_plan_is_stored,
)


def _bundle(tmp_path: Path) -> StorageBundle:
    return StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )


def test_defaults_have_six_waves():
    plan = load_wave_plan_defaults()
    assert len(plan.waves) == 6
    assert plan.waves[0].questionnaire_ids
    bundle = load_wave_plan_bundle_defaults()
    assert set(bundle.by_care_setting) == {"stationaer", "tagesklinik_tk", "ambulant"}
    assert len(bundle.by_care_setting["tagesklinik_tk"].waves) == 6
    assert [w.wave_number for w in bundle.by_care_setting["ambulant"].waves] == [1]


def test_seed_writes_app_settings(tmp_path: Path):
    storage = _bundle(tmp_path)
    assert wave_plan_is_stored(storage) is False
    plan = seed_wave_plan_if_needed(storage, allowed_questionnaire_ids={"jipsi", "screening"})
    assert wave_plan_is_stored(storage) is True
    assert set(plan.by_care_setting) == {"stationaer", "tagesklinik_tk", "ambulant"}
    assert len(plan.by_care_setting["stationaer"].waves) == 6
    assert [w.wave_number for w in plan.by_care_setting["ambulant"].waves] == [1]
    stored = storage.data.get_app_settings()["wave_plan"]
    assert "by_care_setting" in stored


def test_filter_drops_inactive_ids():
    base = load_wave_plan_defaults()
    filtered = filter_wave_plan_to_allowed(base, {"jipsi"})
    assert all(set(w.questionnaire_ids) <= {"jipsi"} for w in filtered.waves)


def test_save_rejects_unknown_id(tmp_path: Path):
    storage = _bundle(tmp_path)
    try:
        save_wave_plan_assignments(
            storage,
            WavePlanAssignmentPatch(
                waves=[
                    WaveAssignmentUpdate(
                        wave_number=n, questionnaire_ids=["nope"] if n == 1 else []
                    )
                    for n in range(1, 7)
                ]
            ),
            allowed_questionnaire_ids={"jipsi"},
        )
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "nope" in str(exc)


def test_load_after_save(tmp_path: Path):
    storage = _bundle(tmp_path)
    allowed = {"jipsi", "screening"}
    save_wave_plan_assignments(
        storage,
        WavePlanAssignmentPatch(
            open_days=5,
            waves=[
                WaveAssignmentUpdate(wave_number=1, questionnaire_ids=["jipsi"]),
                WaveAssignmentUpdate(wave_number=2, questionnaire_ids=["screening"]),
                WaveAssignmentUpdate(wave_number=3, questionnaire_ids=[]),
                WaveAssignmentUpdate(wave_number=4, questionnaire_ids=[]),
                WaveAssignmentUpdate(wave_number=5, questionnaire_ids=[]),
                WaveAssignmentUpdate(wave_number=6, questionnaire_ids=[]),
            ],
        ),
        allowed_questionnaire_ids=allowed,
    )
    plan = load_wave_plan(storage, seed=False, allowed_questionnaire_ids=allowed)
    assert plan.open_days == 5
    assert plan.waves[0].questionnaire_ids == ["jipsi"]
    assert plan.waves[1].questionnaire_ids == ["screening"]
