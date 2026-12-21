"""SCL-K-9 Auswertung nach Petrowski et al. 2019.

Summenscore 0–36 → geschlechts- und altersspezifisches Perzentil.
Optional GSI = Summe / 9 (0–4).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping, Sequence

NORMS_PATH = (
    Path(__file__).resolve().parents[2] / "questionnaires" / "scl_k9_norms.petrowski2019.json"
)

AGE_BANDS: tuple[tuple[int, int, str], ...] = (
    (14, 24, "14-24"),
    (25, 34, "25-34"),
    (35, 44, "35-44"),
    (45, 54, "45-54"),
    (55, 64, "55-64"),
    (65, 74, "65-74"),
    (75, 94, "75-94"),
)


@lru_cache(maxsize=1)
def load_norms() -> dict[str, Any]:
    return json.loads(NORMS_PATH.read_text(encoding="utf-8"))


def age_band(age: int) -> str:
    if age < 14:
        raise ValueError(f"Alter {age} unter Norm-Minimum 14")
    for lo, hi, label in AGE_BANDS:
        if lo <= age <= hi:
            return label
    # über 94: oberste Bandbreite nutzen
    return "75-94"


def normalize_sex(sex: str) -> str:
    key = sex.strip().lower()
    if key in {"m", "male", "männlich", "maennlich", "mann"}:
        return "male"
    if key in {"f", "w", "female", "weiblich", "frau"}:
        return "female"
    raise ValueError(f"Unbekanntes Geschlecht: {sex!r}")


def sum_score(items: Sequence[int | float | None]) -> int:
    if len(items) != 9:
        raise ValueError(f"SCL-K-9 erwartet 9 Items, got {len(items)}")
    values: list[int] = []
    for i, raw in enumerate(items, start=1):
        if raw is None:
            raise ValueError(f"Item SCL{i} fehlt")
        v = int(raw)
        if v < 0 or v > 4:
            raise ValueError(f"Item SCL{i}={v} ausserhalb 0–4")
        values.append(v)
    return sum(values)


def gsi_mean(total: int) -> float:
    return round(total / 9.0, 4)


def percentile_for(sum_score_value: int, sex: str, age: int) -> float:
    """Petrowski-Perzentil: bei fehlender Zeile nächstniedrigerer Sum Score."""
    if sum_score_value < 0 or sum_score_value > 36:
        raise ValueError(f"Sum Score {sum_score_value} ausserhalb 0–36")
    norms = load_norms()
    sex_key = normalize_sex(sex)
    band = age_band(age)
    table: Mapping[str, float] = norms["percentiles"][sex_key][band]
    for score in range(sum_score_value, -1, -1):
        key = str(score)
        if key in table:
            return float(table[key])
    raise KeyError(f"Kein Perzentil für {sex_key}/{band}/sum={sum_score_value}")


def score_scl_k9(
    items: Sequence[int | float | None],
    *,
    sex: str | None = None,
    age: int | None = None,
) -> dict[str, Any]:
    total = sum_score(items)
    result: dict[str, Any] = {
        "instrument": "scl_k9",
        "sum_score": total,
        "gsi_mean": gsi_mean(total),
        "citation": "petrowski2019sclk9",
    }
    if sex is not None and age is not None:
        result["sex"] = normalize_sex(sex)
        result["age"] = age
        result["age_band"] = age_band(age)
        result["percentile"] = percentile_for(total, sex, age)
    return result
