from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


AnswerValueKind = Literal["scalar", "number", "string"]
UiHint = Literal["radio_scale", "radio", "numeric_scale", "number_input", "text_input", "hidden"]


class AnswerOption(BaseModel):
    """Einheitliches Antwortformat für alle Fragetypen."""

    value: int | float | str
    label: str
    label_short: str | None = None


class QuestionTypeDef(BaseModel):
    id: str
    title: str
    description: str = ""
    requires_options: bool
    answer_value: AnswerValueKind
    ui_hint: UiHint
    aliases: list[str] = Field(default_factory=list)
    default_min: float | None = None
    default_max: float | None = None


class QuestionTypesCatalog(BaseModel):
    version: int = 1
    description: str = ""
    types: list[QuestionTypeDef]

    def by_id(self) -> dict[str, QuestionTypeDef]:
        out: dict[str, QuestionTypeDef] = {}
        for t in self.types:
            out[t.id] = t
            for alias in t.aliases:
                out[alias] = t
        return out


class OptionSet(BaseModel):
    title: str = ""
    options: list[AnswerOption]


class OptionSetsCatalog(BaseModel):
    version: int = 1
    description: str = ""
    sets: dict[str, OptionSet]


class QuestionnaireSection(BaseModel):
    id: str
    title: str


class QuestionnaireItem(BaseModel):
    id: str
    label: str
    type: str
    section_id: str | None = None
    domain: str | None = None
    option_set: str | None = None
    options: list[AnswerOption] = Field(default_factory=list)
    required: bool = True
    min: float | None = None
    max: float | None = None
    note: str | None = None
    # Nur einmal pro Patient (z. B. Soziodemografie in JIPSI).
    ask_once: bool = False

    @model_validator(mode="after")
    def _options_or_set(self) -> QuestionnaireItem:
        if self.option_set and self.options:
            raise ValueError(f"Item {self.id}: option_set und options nicht gleichzeitig setzen")
        return self


class QuestionnaireDefinition(BaseModel):
    id: str
    version: str
    title: str
    short_title: str | None = None
    locale: str = "de-DE"
    status: Literal["active", "draft", "retired"] = "active"
    description: str = ""
    sections: list[QuestionnaireSection] = Field(default_factory=list)
    items: list[QuestionnaireItem]

    @field_validator("items")
    @classmethod
    def _unique_item_ids(cls, items: list[QuestionnaireItem]) -> list[QuestionnaireItem]:
        seen: set[str] = set()
        for item in items:
            if item.id in seen:
                raise ValueError(f"Doppelte Item-ID: {item.id}")
            seen.add(item.id)
        return items


class QuestionnaireIndexEntry(BaseModel):
    id: str
    file: str
    status: Literal["active", "draft", "retired"] = "active"
    title: str


class QuestionnaireIndex(BaseModel):
    version: int = 1
    default_questionnaire_id: str
    questionnaires: list[QuestionnaireIndexEntry]


class ResolvedSurveyItem(BaseModel):
    """API-/UI-Sicht: Optionen immer aufgelöst, gleiches Schema."""

    id: str
    label: str
    type: str
    domain: str | None = None
    section_id: str | None = None
    required: bool = True
    options: list[AnswerOption] = Field(default_factory=list)
    min: float | None = None
    max: float | None = None


class ResolvedSurveyDefinition(BaseModel):
    """Kompatibel zur bisherigen SurveyDefinition (+ Katalog-Metadaten)."""

    id: str
    version: str
    title: str
    short_title: str | None = None
    locale: str = "de-DE"
    items: list[ResolvedSurveyItem]
    sections: list[QuestionnaireSection] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)
