"""Freitext-Abgleich Screening MEDIEN3 gegen addiction_match_catalog.v1.json."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

_CATALOG_PATH = (
    Path(__file__).resolve().parents[3] / "questionnaires" / "addiction_match_catalog.v1.json"
)
_ITEM_ID = "MEDIEN3"
_LOW_RISK_KIND = "everyday_low_risk"


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, Any]:
    return json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))


def _normalize(text: str) -> str:
    lowered = text.strip().casefold()
    normalized = unicodedata.normalize("NFKD", lowered)
    without_marks = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", without_marks)


def _synonym_in_text(synonym: str, haystack: str, *, min_len: int) -> bool:
    syn = _normalize(synonym)
    if not syn:
        return False
    if len(syn) < min_len:
        pattern = rf"(?:^|[^\w]){re.escape(syn)}(?:$|[^\w])"
        return re.search(pattern, haystack, flags=re.UNICODE) is not None
    return syn in haystack


def match_free_text(
    text: str,
    *,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Keyword-Abgleich; Treffer sind Hinweise, keine Diagnose."""
    raw = (text or "").strip()
    if not raw:
        return {
            "item_id": _ITEM_ID,
            "raw_text": "",
            "matches": [],
            "method": "keyword",
            "confidence": "low",
            "low_risk_only": False,
        }

    cat = catalog or load_catalog()
    match_cfg = cat.get("match") or {}
    min_syn = int(match_cfg.get("min_synonym_length") or 2)
    haystack = _normalize(raw)

    hit_ids: list[str] = []
    hit_labels: dict[str, str] = {}
    kinds: dict[str, str] = {}

    for entry in cat.get("entries") or []:
        entry_id = str(entry.get("id") or "")
        if not entry_id:
            continue
        kind = str(entry.get("kind") or "")
        kinds[entry_id] = kind
        for synonym in entry.get("synonyms") or []:
            if _synonym_in_text(str(synonym), haystack, min_len=min_syn):
                if entry_id not in hit_ids:
                    hit_ids.append(entry_id)
                    hit_labels[entry_id] = str(entry.get("label_de") or entry_id)
                break

    low_risk_hits = [i for i in hit_ids if kinds.get(i) == _LOW_RISK_KIND]
    risk_hits = [i for i in hit_ids if kinds.get(i) != _LOW_RISK_KIND]

    if not risk_hits and low_risk_hits:
        return {
            "item_id": _ITEM_ID,
            "raw_text": raw,
            "matches": [],
            "method": "keyword",
            "confidence": "low",
            "low_risk_only": True,
            "low_risk_ids": low_risk_hits,
        }

    confidence = "high" if len(risk_hits) == 1 else "medium" if risk_hits else "low"
    return {
        "item_id": _ITEM_ID,
        "raw_text": raw,
        "matches": [
            {"id": i, "label_de": hit_labels[i], "kind": kinds.get(i, "")} for i in risk_hits
        ],
        "method": "keyword",
        "confidence": confidence,
        "low_risk_only": False,
    }


def enrich_screening_metrics(metrics: dict[str, Any], answers: dict[str, Any]) -> dict[str, Any]:
    text = answers.get(_ITEM_ID)
    if text is None or str(text).strip() == "":
        return metrics
    out = dict(metrics)
    out["addiction_free_text"] = match_free_text(str(text))
    return out