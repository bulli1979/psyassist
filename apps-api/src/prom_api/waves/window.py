from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from prom_api.models import MeasurementWave, SurveySession, utcnow

if TYPE_CHECKING:
    from prom_api.storage.factory import StorageBundle

WaveWindowState = Literal["open", "not_yet", "expired", "no_wave"]


class WaveWindowError(Exception):
    def __init__(self, *, status: int, detail: str, state: WaveWindowState) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail
        self.state = state


def wave_window_state(wave: MeasurementWave, *, now=None) -> WaveWindowState:
    current = now or utcnow()
    if current < wave.valid_from:
        return "not_yet"
    if current > wave.valid_until:
        return "expired"
    return "open"


def resolve_wave_for_session(
    storage: StorageBundle,
    session: SurveySession,
) -> MeasurementWave | None:
    if not session.wave_id:
        return None
    return storage.data.get_wave(session.wave_id)


def assert_session_in_open_window(
    storage: StorageBundle,
    session: SurveySession,
) -> MeasurementWave | None:
    """Sperrt Ausfüllen vor valid_from und nach valid_until.

    Sessions ohne Welle (Legacy) bleiben freigegeben.
    """
    wave = resolve_wave_for_session(storage, session)
    if wave is None:
        return None

    state = wave_window_state(wave)
    if state == "open":
        return wave

    if state == "not_yet":
        raise WaveWindowError(
            status=403,
            state=state,
            detail=(
                "Dieser Fragebogen ist noch nicht freigegeben. "
                f"Freigabe ab {wave.valid_from.date().isoformat()}."
            ),
        )

    # expired
    if session.status == "draft":
        session.status = "missed"
        storage.data.upsert_survey(session)
    raise WaveWindowError(
        status=410,
        state=state,
        detail=(
            "Das Ausfüllfenster ist abgelaufen " f"(bis {wave.valid_until.date().isoformat()})."
        ),
    )
