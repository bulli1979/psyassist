from datetime import UTC, datetime, timedelta

import pytest

from prom_api.models import MeasurementWave, SurveySession, utcnow
from prom_api.storage import StorageBundle
from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)
from prom_api.waves.access_code import generate_access_code, normalize_access_code
from prom_api.waves.window import (
    WaveWindowError,
    assert_session_in_open_window,
    wave_window_state,
)

_ALPHABET = set("ABCDEFGHJKMNPQRSTUVWXYZ23456789")


def test_access_code_is_readable_and_normalized():
    code = generate_access_code()
    assert len(code) == 10
    assert set(code) <= _ALPHABET
    assert normalize_access_code(" ab3-dk ") == "AB3DK"


def _bundle(tmp_path) -> StorageBundle:
    return StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )


def _wave(now: datetime, *, start_delta: timedelta, end_delta: timedelta) -> MeasurementWave:
    return MeasurementWave(
        patient_id="p1",
        wave_number=1,
        access_code="ABCDEFGHJK",
        valid_from=now + start_delta,
        valid_until=now + end_delta,
    )


def test_window_states():
    now = datetime(2026, 6, 15, tzinfo=UTC)
    open_wave = _wave(now, start_delta=timedelta(days=-1), end_delta=timedelta(days=1))
    later = _wave(now, start_delta=timedelta(days=1), end_delta=timedelta(days=2))
    past = _wave(now, start_delta=timedelta(days=-3), end_delta=timedelta(days=-1))
    assert wave_window_state(open_wave, now=now) == "open"
    assert wave_window_state(later, now=now) == "not_yet"
    assert wave_window_state(past, now=now) == "expired"


def test_expired_draft_is_marked_missed(tmp_path):
    storage = _bundle(tmp_path)
    now = datetime(2026, 6, 15, tzinfo=UTC)
    wave = _wave(now, start_delta=timedelta(days=-3), end_delta=timedelta(days=-1))
    storage.data.upsert_wave(wave)
    session = SurveySession(patient_id="p1", wave_id=wave.id, status="draft")
    storage.data.upsert_survey(session)
    with pytest.raises(WaveWindowError) as caught:
        assert_session_in_open_window(storage, session)
    assert caught.value.status == 410
    stored = storage.data.get_survey(session.uuid)
    assert stored is not None
    assert stored.status == "missed"


def test_session_without_wave_stays_open(tmp_path):
    storage = _bundle(tmp_path)
    session = SurveySession(patient_id="p1")
    assert assert_session_in_open_window(storage, session) is None


def test_session_before_window_is_forbidden(tmp_path):
    storage = _bundle(tmp_path)
    now = utcnow()
    wave = _wave(now, start_delta=timedelta(days=2), end_delta=timedelta(days=5))
    storage.data.upsert_wave(wave)
    session = SurveySession(patient_id="p1", wave_id=wave.id, status="draft")
    storage.data.upsert_survey(session)
    with pytest.raises(WaveWindowError) as caught:
        assert_session_in_open_window(storage, session)
    assert caught.value.status == 403
    stored = storage.data.get_survey(session.uuid)
    assert stored is not None
    assert stored.status == "draft"
