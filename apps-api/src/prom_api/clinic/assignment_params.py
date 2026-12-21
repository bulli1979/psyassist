from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field


class AssignmentParam(BaseModel):
    id: str
    title: str
    domain: str | None = None


class AssignmentParamsCatalog(BaseModel):
    version: int = 1
    description: str = ""
    params: list[AssignmentParam] = Field(default_factory=list)


def _root_candidates() -> list[Path]:
    here = Path(__file__).resolve()
    return [
        Path.cwd() / "questionnaires",
        here.parents[2] / "questionnaires",
        Path("/app/questionnaires"),
    ]


@lru_cache
def _load_catalog() -> AssignmentParamsCatalog:
    for root in _root_candidates():
        path = root / "assignment_params.json"
        if path.is_file():
            return AssignmentParamsCatalog.model_validate(
                json.loads(path.read_text(encoding="utf-8"))
            )
    raise FileNotFoundError("assignment_params.json nicht gefunden")


def list_assignment_params() -> list[dict]:
    return [p.model_dump(mode="json") for p in _load_catalog().params]


def allowed_assignment_param_ids() -> set[str]:
    return {p.id for p in _load_catalog().params}
