"""Fragen mit ask_once nur bei der ersten Erhebung stellen."""

from __future__ import annotations

from typing import Any

from prom_api.models import SurveySession
from prom_api.questionnaires.loader import load_questionnaire
from prom_api.storage import StorageBundle


def ask_once_item_ids(questionnaire_id: str) -> set[str]:
    try:
        definition = load_questionnaire(questionnaire_id)
    except (FileNotFoundError, KeyError, ValueError):
        return set()
    return {item.id for item in definition.items if getattr(item, "ask_once", False)}


def _answer_value(raw: Any) -> Any:
    if isinstance(raw, dict) and "value" in raw:
        return raw.get("value")
    return raw


def prior_ask_once_answers(
    storage: StorageBundle,
    *,
    patient_id: str,
    questionnaire_id: str,
    exclude_session_uuid: str | None = None,
) -> dict[str, Any]:
    """Früheste vollständige Antworten zu ask_once-Items (nicht überschreiben)."""
    once_ids = ask_once_item_ids(questionnaire_id)
    if not once_ids:
        return {}
    found: dict[str, Any] = {}
    sessions = [
        s
        for s in storage.data.list_surveys_for_patient(patient_id)
        if s.status == "completed"
        and (s.questionnaire_id or "").casefold() == questionnaire_id.casefold()
        and s.uuid != exclude_session_uuid
    ]
    sessions.sort(key=lambda s: s.completed_at or s.updated_at or s.created_at or s.uuid)
    for session in sessions:
        for key, raw in (session.answers or {}).items():
            if key not in once_ids or key in found:
                continue
            value = _answer_value(raw)
            if value is None or value == "":
                continue
            found[key] = value
        if found.keys() >= once_ids:
            break
    return found


def omit_ask_once_ids(
    storage: StorageBundle,
    session: SurveySession,
) -> list[str]:
    qid = session.questionnaire_id
    if not qid or not session.patient_id:
        return []
    prior = prior_ask_once_answers(
        storage,
        patient_id=session.patient_id,
        questionnaire_id=qid,
        exclude_session_uuid=session.uuid,
    )
    return sorted(prior.keys())


def seed_ask_once_answers(storage: StorageBundle, session: SurveySession) -> SurveySession:
    """Bereits erhobene ask_once-Antworten in die aktuelle Draft-Session übernehmen."""
    if session.status != "draft" or not session.patient_id or not session.questionnaire_id:
        return session
    prior = prior_ask_once_answers(
        storage,
        patient_id=session.patient_id,
        questionnaire_id=session.questionnaire_id,
        exclude_session_uuid=session.uuid,
    )
    if not prior:
        return session
    answers = dict(session.answers or {})
    changed = False
    for key, value in prior.items():
        if key not in answers or answers.get(key) in (None, ""):
            answers[key] = value
            changed = True
    if changed:
        session.answers = answers
        storage.data.upsert_survey(session)
    return session
