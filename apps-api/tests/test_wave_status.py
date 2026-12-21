"""Unit-Tests für Wellen-Lifecycle / rotes Icon (ohne HTTP)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from prom_api.models import MeasurementWave, SurveySession
from prom_api.waves.status import (
    mark_expired_drafts_missed,
    patient_needs_attention,
    wave_attention_status,
)


def _wave(
    *,
    valid_from: datetime,
    valid_until: datetime,
    session_uuids: list[str],
    wave_number: int = 1,
) -> MeasurementWave:
    return MeasurementWave(
        patient_id="p1",
        wave_number=wave_number,
        label=f"MZ {wave_number}",
        access_code="ABCDEFGHJK",
        questionnaire_ids=["jipsi"],
        session_uuids=session_uuids,
        valid_from=valid_from,
        valid_until=valid_until,
    )


def _session(uuid: str, status: str = "draft") -> SurveySession:
    return SurveySession(uuid=uuid, patient_id="p1", status=status)  # type: ignore[arg-type]


def test_open_window_with_draft_needs_attention():
    now = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
    wave = _wave(
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=2),
        session_uuids=["s1", "s2"],
    )
    sessions = [_session("s1", "completed"), _session("s2", "draft")]
    status = wave_attention_status(wave, sessions, now=now)
    assert status["needs_attention"] is True
    assert status["status"] == "attention"
    assert status["window_state"] == "open"
    assert status["open_incomplete_count"] == 1
    assert status["completed_count"] == 1


def test_open_window_all_completed_no_attention():
    now = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
    wave = _wave(
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=2),
        session_uuids=["s1"],
    )
    status = wave_attention_status(wave, [_session("s1", "completed")], now=now)
    assert status["needs_attention"] is False
    assert status["status"] == "done"


def test_before_valid_from_is_pending():
    now = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
    wave = _wave(
        valid_from=now + timedelta(days=5),
        valid_until=now + timedelta(days=9),
        session_uuids=["s1"],
    )
    status = wave_attention_status(wave, [_session("s1")], now=now)
    assert status["needs_attention"] is False
    assert status["status"] == "pending"
    assert status["window_state"] == "not_yet"


def test_expired_window_closed_even_with_draft():
    now = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
    wave = _wave(
        valid_from=now - timedelta(days=10),
        valid_until=now - timedelta(days=5),
        session_uuids=["s1"],
    )
    status = wave_attention_status(wave, [_session("s1", "draft")], now=now)
    assert status["needs_attention"] is False
    assert status["status"] == "closed"
    assert status["window_state"] == "expired"


def test_mark_expired_drafts_missed():
    now = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
    wave = _wave(
        valid_from=now - timedelta(days=10),
        valid_until=now - timedelta(days=1),
        session_uuids=["s1", "s2"],
    )
    sessions = [_session("s1", "draft"), _session("s2", "completed")]
    changed = mark_expired_drafts_missed(wave, sessions, now=now)
    assert len(changed) == 1
    assert changed[0].uuid == "s1"
    assert changed[0].status == "missed"
    assert sessions[1].status == "completed"


def test_mark_expired_no_op_while_open():
    now = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
    wave = _wave(
        valid_from=now - timedelta(hours=1),
        valid_until=now + timedelta(days=3),
        session_uuids=["s1"],
    )
    sessions = [_session("s1", "draft")]
    assert mark_expired_drafts_missed(wave, sessions, now=now) == []
    assert sessions[0].status == "draft"


def test_patient_needs_attention_aggregates_wave_numbers():
    now = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
    open_wave = _wave(
        wave_number=2,
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=2),
        session_uuids=["a"],
    )
    future_wave = _wave(
        wave_number=3,
        valid_from=now + timedelta(days=10),
        valid_until=now + timedelta(days=14),
        session_uuids=["b"],
    )
    summary = patient_needs_attention(
        [open_wave, future_wave],
        [_session("a", "draft"), _session("b", "draft")],
        now=now,
    )
    assert summary["needs_attention"] is True
    assert summary["attention_wave_numbers"] == [2]
