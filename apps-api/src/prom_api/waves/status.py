"""Lifecycle-Status für Messzeitpunkte (rotes Icon / Freigabe).

Regeln (§8.5):
- Aufmerksamkeit (rot), solange Fenster offen und mind. ein Bogen nicht completed
- Icon weg, wenn alle Bögen completed oder Fenster abgelaufen
- Nach Ablauf: offene Drafts → missed
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable, Literal

from prom_api.models import MeasurementWave, SurveySession, utcnow
from prom_api.waves.window import wave_window_state

WaveAttentionStatus = Literal["attention", "pending", "done", "closed"]


def _sessions_for_wave(
    wave: MeasurementWave,
    sessions: Iterable[SurveySession],
) -> list[SurveySession]:
    by_uuid = {s.uuid: s for s in sessions}
    out: list[SurveySession] = []
    for uuid in wave.session_uuids:
        session = by_uuid.get(uuid)
        if session is not None:
            out.append(session)
    return out


def wave_attention_status(
    wave: MeasurementWave,
    sessions: Iterable[SurveySession],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Berechnet UI-/Listenstatus einer Welle (ohne Side-Effects)."""
    current = now or utcnow()
    window = wave_window_state(wave, now=current)
    wave_sessions = _sessions_for_wave(wave, sessions)
    total = len(wave_sessions)
    completed = sum(1 for s in wave_sessions if s.status == "completed")
    incomplete = [s for s in wave_sessions if s.status not in ("completed", "missed", "expired")]
    open_incomplete = len(incomplete)

    if window == "open" and open_incomplete > 0:
        status: WaveAttentionStatus = "attention"
        needs_attention = True
    elif window == "not_yet":
        status = "pending"
        needs_attention = False
    elif window == "expired":
        status = "closed"
        needs_attention = False
    else:
        # Fenster offen, aber nichts Offenes mehr
        status = "done"
        needs_attention = False

    return {
        "wave_number": wave.wave_number,
        "window_state": window,
        "status": status,
        "needs_attention": needs_attention,
        "total_count": total,
        "completed_count": completed,
        "open_incomplete_count": open_incomplete,
    }


def patient_needs_attention(
    waves: Iterable[MeasurementWave],
    sessions: Iterable[SurveySession],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Aggregat für Patientenliste: braucht der Patient ein rotes Icon?"""
    current = now or utcnow()
    session_list = list(sessions)
    attention_waves: list[int] = []
    details: list[dict[str, Any]] = []
    for wave in waves:
        detail = wave_attention_status(wave, session_list, now=current)
        details.append(detail)
        if detail["needs_attention"]:
            attention_waves.append(wave.wave_number)
    return {
        "needs_attention": bool(attention_waves),
        "attention_wave_numbers": attention_waves,
        "waves": details,
    }


def mark_expired_drafts_missed(
    wave: MeasurementWave,
    sessions: list[SurveySession],
    *,
    now: datetime | None = None,
) -> list[SurveySession]:
    """Setzt Draft-Sessions nach Fensterende auf missed (reine Datenmutation)."""
    current = now or utcnow()
    if wave_window_state(wave, now=current) != "expired":
        return []
    changed: list[SurveySession] = []
    for session in _sessions_for_wave(wave, sessions):
        if session.status == "draft":
            session.status = "missed"
            changed.append(session)
    return changed
