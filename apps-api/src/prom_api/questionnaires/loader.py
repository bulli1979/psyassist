from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from prom_api.questionnaires.models import (
    AnswerOption,
    OptionSetsCatalog,
    QuestionnaireDefinition,
    QuestionnaireIndex,
    QuestionTypesCatalog,
    ResolvedSurveyDefinition,
    ResolvedSurveyItem,
)


def _root_candidates() -> list[Path]:
    here = Path(__file__).resolve()
    return [
        Path.cwd() / "questionnaires",
        here.parents[2] / "questionnaires",
        Path("/app/questionnaires"),
    ]


def questionnaires_root() -> Path:
    for path in _root_candidates():
        if (path / "index.json").is_file():
            return path
    raise FileNotFoundError("Fragebogen-Katalog nicht gefunden (questionnaires/index.json)")


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache
def load_question_types() -> QuestionTypesCatalog:
    return QuestionTypesCatalog.model_validate(
        _read_json(questionnaires_root() / "question_types.json")
    )


@lru_cache
def load_option_sets() -> OptionSetsCatalog:
    return OptionSetsCatalog.model_validate(_read_json(questionnaires_root() / "option_sets.json"))


@lru_cache
def load_index() -> QuestionnaireIndex:
    return QuestionnaireIndex.model_validate(_read_json(questionnaires_root() / "index.json"))


def list_questionnaires(*, active_only: bool = True) -> list[dict]:
    idx = load_index()
    out = []
    for entry in idx.questionnaires:
        if active_only and entry.status != "active":
            continue
        out.append(
            {
                "id": entry.id,
                "title": entry.title,
                "status": entry.status,
                "file": entry.file,
                "is_default": entry.id == idx.default_questionnaire_id,
            }
        )
    return out


@lru_cache
def load_questionnaire(questionnaire_id: str | None = None) -> QuestionnaireDefinition:
    idx = load_index()
    qid = questionnaire_id or idx.default_questionnaire_id
    entry = next((e for e in idx.questionnaires if e.id == qid), None)
    if entry is None:
        raise KeyError(f"Unbekannter Fragebogen: {qid}")
    raw = _read_json(questionnaires_root() / entry.file)
    definition = QuestionnaireDefinition.model_validate(raw)
    if definition.id != entry.id:
        raise ValueError(f"Fragebogen-ID mismatch: index={entry.id}, file={definition.id}")
    _validate_against_catalogs(definition)
    return definition


def _validate_against_catalogs(definition: QuestionnaireDefinition) -> None:
    types = load_question_types().by_id()
    sets = load_option_sets().sets
    section_ids = {s.id for s in definition.sections}

    for item in definition.items:
        type_def = types.get(item.type)
        if type_def is None:
            raise ValueError(f"Item {item.id}: unbekannter Fragetyp '{item.type}'")
        canonical = type_def.id
        if item.section_id and item.section_id not in section_ids:
            raise ValueError(f"Item {item.id}: unbekannte section_id '{item.section_id}'")
        if item.option_set:
            if item.option_set not in sets:
                raise ValueError(f"Item {item.id}: unbekanntes option_set '{item.option_set}'")
        resolved_options = item.options
        if item.option_set:
            resolved_options = sets[item.option_set].options
        if type_def.requires_options and not resolved_options:
            raise ValueError(f"Item {item.id}: Typ '{canonical}' erfordert Optionen")


def resolve_questionnaire_definition(
    questionnaire_id: str | None = None,
) -> ResolvedSurveyDefinition:
    definition = load_questionnaire(questionnaire_id)
    types = load_question_types().by_id()
    sets = load_option_sets().sets
    items: list[ResolvedSurveyItem] = []

    for item in definition.items:
        type_def = types[item.type]
        options: list[AnswerOption]
        if item.option_set:
            options = list(sets[item.option_set].options)
        else:
            options = list(item.options)

        min_v = item.min
        max_v = item.max
        if type_def.id == "scale10":
            if min_v is None:
                min_v = type_def.default_min
            if max_v is None:
                max_v = type_def.default_max
            if not options and min_v is not None and max_v is not None:
                lo, hi = int(min_v), int(max_v)
                options = [AnswerOption(value=i, label=str(i)) for i in range(lo, hi + 1)]

        items.append(
            ResolvedSurveyItem(
                id=item.id,
                label=item.label,
                type=type_def.id,
                domain=item.domain,
                section_id=item.section_id,
                required=item.required,
                options=options,
                min=min_v,
                max=max_v,
            )
        )

    return ResolvedSurveyDefinition(
        id=definition.id,
        version=f"{definition.id}-{definition.version}",
        title=definition.title,
        short_title=definition.short_title,
        locale=definition.locale,
        items=items,
        sections=list(definition.sections),
    )


def clear_questionnaire_caches() -> None:
    """Für Tests nach Dateiwechsel."""
    load_question_types.cache_clear()
    load_option_sets.cache_clear()
    load_index.cache_clear()
    load_questionnaire.cache_clear()
