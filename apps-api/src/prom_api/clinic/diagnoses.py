from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path


def _root_candidates() -> list[Path]:
    here = Path(__file__).resolve()
    return [
        Path.cwd() / "questionnaires",
        here.parents[2] / "questionnaires",
        Path("/app/questionnaires"),
    ]


@lru_cache
def diagnosis_catalog() -> set[str]:
    for root in _root_candidates():
        path = root / "diagnosis_catalog.json"
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            return {str(e).strip().casefold() for e in raw.get("entries") or [] if str(e).strip()}
    return set()


def diagnosis_known(value: str | None) -> bool:
    """Soft-Match: voller Text oder führender ICD-Code (vor dem ersten Leerzeichen)."""
    text = (value or "").strip()
    if not text:
        return True
    catalog = diagnosis_catalog()
    key = text.casefold()
    if key in catalog:
        return True
    # z. B. "F32.1 Mittelgradige depressive Episode"
    code = text.split()[0].casefold()
    return code in catalog


def collect_diagnoses(
    *,
    primary: str | None,
    organic: str | None,
    psychic: str | None,
    extra: list[str] | None = None,
) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in [primary, organic, psychic, *(extra or [])]:
        text = (item or "").strip()
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(text)
    return out
