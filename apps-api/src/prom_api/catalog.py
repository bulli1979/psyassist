from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from prom_api.models import SurveyDefinition, SurveyItem, SurveyItemOption
from prom_api.questionnaires.loader import resolve_questionnaire_definition


def _legacy_candidates() -> list[Path]:
    here = Path(__file__).resolve()
    return [
        Path.cwd() / "survey_catalog.json",
        here.parents[2] / "survey_catalog.json",
        Path("/app/survey_catalog.json"),
    ]


def _from_resolved(questionnaire_id: str | None = None) -> SurveyDefinition:
    resolved = resolve_questionnaire_definition(questionnaire_id)
    return SurveyDefinition(
        version=resolved.version,
        title=resolved.title,
        items=[
            SurveyItem(
                id=item.id,
                domain=item.domain,
                label=item.label,
                type=item.type,
                options=[
                    SurveyItemOption(
                        value=opt.value,
                        label=opt.label_short or opt.label,
                    )
                    for opt in item.options
                ],
            )
            for item in resolved.items
        ],
    )


@lru_cache
def load_catalog(questionnaire_id: str | None = None) -> SurveyDefinition:
    """Lädt den Fragebogen-Katalog (Default: JIPSI).

    Primärquelle: `questionnaires/`. Fallback: legacy `survey_catalog.json`.
    """
    try:
        return _from_resolved(questionnaire_id)
    except FileNotFoundError:
        if questionnaire_id:
            raise
    for path in _legacy_candidates():
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            return SurveyDefinition.model_validate(data)
    raise FileNotFoundError("Fragebogen-Katalog nicht gefunden")


def clear_catalog_cache() -> None:
    load_catalog.cache_clear()
