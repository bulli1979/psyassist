from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from prom_api.config import Settings, get_settings
from prom_api.deps import get_storage
from prom_api.models import SurveyAccessRequest, SurveyAnswerUpdate, SurveySession, utcnow
from prom_api.questionnaires import load_option_sets, load_question_types
from prom_api.questionnaires.registry import (
    default_questionnaire_id,
    get_registry_entry,
    list_registry_questionnaires,
)
from prom_api.reports import generate_reports_after_session
from prom_api.scoring import compute_metrics_for_questionnaire
from prom_api.storage import StorageBundle
from prom_api.surveys.addiction_match import match_free_text
from prom_api.surveys.ask_once import omit_ask_once_ids, seed_ask_once_answers
from prom_api.waves.provisioning import access_wave_by_code
from prom_api.waves.window import WaveWindowError, assert_session_in_open_window

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/survey", tags=["survey"])


class AddictionMatchBody(BaseModel):
    text: str = Field(default="", max_length=2000)


@router.post("/addiction-match")
def addiction_match_preview(body: AddictionMatchBody):
    """Live-Abgleich MEDIEN3 für das Survey-Frontend (Hinweis, keine Diagnose)."""
    return match_free_text(body.text)


def _after_complete(settings: Settings) -> str:
    return str(settings.survey.get("after_complete") or "invalidate")


def _questionnaire_id_from_session(session: SurveySession) -> str | None:
    if session.questionnaire_id:
        return session.questionnaire_id
    if not session.definition_version:
        return None
    head, _, _ = session.definition_version.partition("-")
    return head or None


def _ensure_fill_window(storage: StorageBundle, session: SurveySession) -> None:
    try:
        assert_session_in_open_window(storage, session)
    except WaveWindowError as exc:
        raise HTTPException(exc.status, exc.detail) from exc


def _public_session_view(
    session: SurveySession,
    *,
    settings: Settings,
    storage: StorageBundle,
) -> dict:
    """Antwort für Ausfüller: keine Metriken, keine Patienten-ID, keine Item-Definition.

    Fragebogen-JSON liegt im Survey-Frontend; API liefert nur id + file.
    """
    after = _after_complete(settings)
    qid = _questionnaire_id_from_session(session)
    entry = get_registry_entry(storage, qid) if qid else None
    omit_ids = omit_ask_once_ids(storage, session) if session.status == "draft" else []
    out: dict = {
        "uuid": session.uuid,
        "status": session.status,
        "progress_index": session.progress_index,
        "answers": session.answers if session.status == "draft" else {},
        "after_complete": after,
        "invalid": session.status == "completed" and after == "invalidate",
        "read_only": False,
        "questionnaire_id": qid,
        "file": entry.file if entry else None,
        "title": entry.title if entry else None,
        "omit_item_ids": omit_ids,
    }
    return out


@router.get("/questionnaires")
def questionnaires(storage: StorageBundle = Depends(get_storage)):
    """Aktive Fragebögen aus der DB-Registry (Metadaten + JSON-Dateiname)."""
    return {"items": list_registry_questionnaires(storage, active_only=True)}


@router.get("/question-types")
def question_types():
    """Referenz-Typen (auch im Frontend gebündelt); Backend behält Kopie für Validierung."""
    return load_question_types().model_dump(mode="json")


@router.get("/option-sets")
def option_sets():
    return load_option_sets().model_dump(mode="json")


@router.get("/definition")
def definition(
    questionnaire: str | None = Query(default=None),
    storage: StorageBundle = Depends(get_storage),
):
    """Nur Registry-Metadaten — Item-JSON liegt im Survey-Frontend."""
    qid = questionnaire or default_questionnaire_id(storage)
    entry = get_registry_entry(storage, qid)
    if entry is None:
        raise HTTPException(404, f"Unbekannter Fragebogen: {qid}")
    return {
        "id": entry.id,
        "title": entry.title,
        "file": entry.file,
        "status": entry.status,
        "version": entry.version,
        "is_default": entry.is_default or entry.id == default_questionnaire_id(storage),
    }


@router.post("/access")
def access_by_code(
    body: SurveyAccessRequest,
    storage: StorageBundle = Depends(get_storage),
):
    """Öffentlicher Einstieg: Messzeitpunkt-Code → offene Fragebögen."""
    try:
        return access_wave_by_code(storage, body.code)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/sessions/{uuid}")
def get_session(
    uuid: str,
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    session = storage.data.get_survey(uuid)
    if not session:
        raise HTTPException(404, "Umfrage-Session nicht gefunden")
    after = _after_complete(settings)
    if session.status == "completed" and after == "invalidate":
        raise HTTPException(
            410,
            "Diese Umfrage ist abgeschlossen. Der Link ist nicht mehr gültig.",
        )
    if session.status == "draft":
        _ensure_fill_window(storage, session)
        session = seed_ask_once_answers(storage, session)
    return _public_session_view(session, settings=settings, storage=storage)


@router.post("/sessions/{uuid}/answers")
def save_answers(
    uuid: str,
    body: SurveyAnswerUpdate,
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    session = storage.data.get_survey(uuid)
    if not session:
        raise HTTPException(404, "Umfrage-Session nicht gefunden")
    after = _after_complete(settings)
    if session.status == "completed":
        raise HTTPException(
            410 if after == "invalidate" else 409,
            "Umfrage abgeschlossen — Link ungültig"
            if after == "invalidate"
            else "Umfrage bereits abgeschlossen",
        )
    _ensure_fill_window(storage, session)
    session.answers.update(body.answers)
    if body.progress_index is not None:
        session.progress_index = body.progress_index
    session.status = "draft"
    storage.data.upsert_survey(session)
    return _public_session_view(session, settings=settings, storage=storage)


def _run_report_job(storage: StorageBundle, session_uuid: str) -> None:
    try:
        result = generate_reports_after_session(storage, session_uuid)
        logger.info("PDF-Berichte nach Abschluss %s: %s", session_uuid, result)
    except Exception:  # noqa: BLE001 — Hintergrundjob darf complete nicht crashen
        logger.exception("PDF-Berichte nach Abschluss %s fehlgeschlagen", session_uuid)


@router.post("/sessions/{uuid}/complete")
def complete(
    uuid: str,
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    session = storage.data.get_survey(uuid)
    if not session:
        raise HTTPException(404, "Umfrage-Session nicht gefunden")
    after = _after_complete(settings)
    if session.status == "completed":
        raise HTTPException(
            410 if after == "invalidate" else 409,
            "Diese Umfrage ist bereits abgeschlossen. Der Link ist nicht mehr gültig.",
        )
    _ensure_fill_window(storage, session)
    session = seed_ask_once_answers(storage, session)

    patient = storage.data.get_patient(session.patient_id) if session.patient_id else None
    from prom_api.clinic.norms_demographics import (
        session_norms_inputs,
        store_respondent_demographics,
    )

    session.status = "completed"
    session.completed_at = utcnow()
    store_respondent_demographics(session, patient)
    sex_norms, age_norms = session_norms_inputs(session, patient)
    session.metrics = compute_metrics_for_questionnaire(
        session.questionnaire_id,
        session.answers,
        sex=sex_norms,
        age=age_norms,
    )
    storage.data.upsert_survey(session)

    # Direkt: der Bericht des abgeschlossenen Bogens liegt vor, bevor die Antwort rausgeht.
    _run_report_job(storage, session.uuid)

    body: dict[str, Any] = {
        "status": "completed",
        "message": "Vielen Dank. Die Umfrage wurde abgeschickt.",
        "after_complete": after,
        "reports": "queued",
    }
    if (session.questionnaire_id or "").casefold() == "screening":
        block = (session.metrics or {}).get("addiction_free_text")
        if isinstance(block, dict):
            body["addiction_free_text"] = block
    return body
