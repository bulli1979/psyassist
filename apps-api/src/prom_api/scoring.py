"""Klinik-Kennzahlen: Rohsumme → PROMIS-T / SSS-8 (gi-ps / PROMIS-T-Tabellen).

Primär für die Survey-App; CSV-Migration nutzt dieselben Item-Codes.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

_DATA = Path(__file__).resolve().parent / "data" / "limesurvey_promis_tscores.json"

PROMIS_LOOKUP_DOMAINS = frozenset(
    {"funktion", "schlaf", "erschoepfung", "schmerz", "angst", "depression", "sozial"}
)

# Fischer et al. 2018 DE — nur Schmerzstärke (GLOBAL07, 0–10)
SCHMERZSTAERKE_NORM_MEAN = 2.6134
SCHMERZSTAERKE_NORM_SD = 2.5177

_KEY_TIMEPOINT = re.compile(r"T\d+$", re.IGNORECASE)
_SSS8_INDEX = re.compile(r"^SSS8_(\d+)$", re.IGNORECASE)


@lru_cache(maxsize=1)
def _tables() -> dict[str, Any]:
    return json.loads(_DATA.read_text(encoding="utf-8"))


def promis_item_map() -> dict[str, list[str]]:
    """Domain → Item-IDs (Schmerz enthält PAININ22 doppelt)."""
    raw = _tables()["raw_sums"]
    return {k: list(v) for k, v in raw.items() if k != "somatisierung"}


def sss_items() -> list[str]:
    return list(_tables()["raw_sums"]["somatisierung"])


def higher_is_better(domain_id: str) -> bool:
    return domain_id in set(_tables().get("higher_is_better") or ["funktion", "sozial"])


def normalize_answer_key(key: str) -> str:
    """LimeSurvey/Excel-Varianten → kanonische Item-ID (PAF11, SSS1, …)."""
    k = str(key).strip()
    m = _SSS8_INDEX.fullmatch(k)
    if m:
        return f"SSS{m.group(1)}"
    # SRPPER11CAPST0 → SRPPER11T0 → SRPPER11
    if k.upper().endswith("CAPS") or "CAPS" in k.upper():
        k = re.sub(r"CAPS", "", k, flags=re.IGNORECASE)
    k = _KEY_TIMEPOINT.sub("", k)
    return k


def coerce_number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    text = str(value).strip().replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def normalize_answers(answers: dict[str, Any]) -> dict[str, float]:
    out: dict[str, float] = {}
    for key, val in answers.items():
        num = coerce_number(val)
        if num is None:
            continue
        out[normalize_answer_key(key)] = num
    return out


def raw_sum_to_t(domain_id: str, raw_sum: int | float | None) -> float | None:
    if domain_id not in PROMIS_LOOKUP_DOMAINS or raw_sum is None:
        return None
    table = _tables()["t_scores"].get(domain_id) or {}
    key = str(int(round(float(raw_sum))))
    hit = table.get(key)
    return float(hit) if hit is not None else None


def burden_z_from_t(t: float | None, *, better: bool) -> float | None:
    """Positive Zahl = mehr Belastung als US-Norm (T=50, SD=10)."""
    if t is None:
        return None
    z = (float(t) - 50.0) / 10.0
    return round((-z if better else z), 2)


def severity_band(z: float | None) -> str | None:
    """Fünfstufig nach Wutzler et al. 2023 (SD-Abweichung)."""
    if z is None:
        return None
    a = abs(float(z))
    if a < 1.0:
        return "unauffällig"
    if a < 1.5:
        return "leicht auffällig"
    if a < 2.0:
        return "auffällig"
    if a < 2.5:
        return "sehr auffällig"
    return "extrem auffällig"


def sss8_band(value: float | None) -> str | None:
    """LimeSurvey-/SSS-8-Bänder."""
    if value is None:
        return None
    v = float(value)
    if v <= 3:
        return "keine"
    if v <= 7:
        return "leicht"
    if v <= 11:
        return "medium"
    if v <= 15:
        return "schwer"
    return "sehr schwer"


def _domain_raw_sum(
    norm: dict[str, float], item_ids: list[str]
) -> tuple[float | None, dict[str, float]]:
    used: dict[str, float] = {}
    values: list[float] = []
    for item_id in item_ids:
        if item_id not in norm:
            return None, used
        val = norm[item_id]
        used[item_id] = val
        values.append(val)
    return float(sum(values)), used


def score_promis_domains(norm: dict[str, float]) -> dict[str, Any]:
    domains: dict[str, Any] = {}
    for domain_id, items in promis_item_map().items():
        raw, used = _domain_raw_sum(norm, items)
        if raw is None:
            continue
        t = raw_sum_to_t(domain_id, raw)
        z = burden_z_from_t(t, better=higher_is_better(domain_id))
        domains[domain_id] = {
            "raw_sum": int(raw) if raw == int(raw) else raw,
            "items": used,
            "t_score": t,
            "z": z,
            "band": severity_band(z),
            "higher_is_better": higher_is_better(domain_id),
        }
    return domains


def score_sss8(norm: dict[str, float]) -> dict[str, Any] | None:
    raw, used = _domain_raw_sum(norm, sss_items())
    if raw is None:
        # partial: sum verfügbarer SSS*-Items falls mindestens eines
        partial = {k: norm[k] for k in sss_items() if k in norm}
        if not partial:
            return None
        raw = float(sum(partial.values()))
        used = partial
    return {
        "raw_sum": int(raw) if raw == int(raw) else raw,
        "items": used,
        "band": sss8_band(raw),
    }


def score_schmerzstaerke(norm: dict[str, float]) -> dict[str, Any] | None:
    if "GLOBAL07" not in norm:
        return None
    value = norm["GLOBAL07"]
    z = (value - SCHMERZSTAERKE_NORM_MEAN) / SCHMERZSTAERKE_NORM_SD
    z_r = round(z, 2)
    return {
        "raw": value,
        "z": z_r,
        "band": severity_band(z_r),
        "norm": {
            "mean": SCHMERZSTAERKE_NORM_MEAN,
            "sd": SCHMERZSTAERKE_NORM_SD,
            "source": "Fischer2018",
        },
    }


def compute_metrics(answers: dict[str, Any]) -> dict[str, Any]:
    """Kennzahlen aus Itemantworten (LimeSurvey-Codes oder lokale IDs)."""
    norm = normalize_answers(answers)
    domains = score_promis_domains(norm)
    sss = score_sss8(norm)
    pain_nrs = score_schmerzstaerke(norm)

    scores: dict[str, Any] = {}
    for domain_id, block in domains.items():
        if block.get("t_score") is not None:
            scores[f"{domain_id}_t"] = block["t_score"]
        if block.get("z") is not None:
            scores[f"{domain_id}_z"] = block["z"]
        scores[f"{domain_id}_raw"] = block["raw_sum"]
        if block.get("band"):
            scores[f"{domain_id}_band"] = block["band"]

    if sss:
        scores["sss8_sum"] = sss["raw_sum"]
        scores["sss8_band"] = sss["band"]
    if pain_nrs:
        scores["schmerzstaerke"] = pain_nrs["raw"]
        scores["schmerzstaerke_z"] = pain_nrs["z"]
        scores["schmerzstaerke_band"] = pain_nrs["band"]

    # Gesamtwert: mittlere Belastungs-z der sieben PROMIS-Skalen (wenn vorhanden)
    zs = [d["z"] for d in domains.values() if d.get("z") is not None]
    if zs:
        scores["gesamtwert_z"] = round(sum(zs) / len(zs), 2)
        scores["gesamtwert_band"] = severity_band(scores["gesamtwert_z"])

    return {
        "raw": {
            "normalized": norm,
            "domains": {k: v.get("items") for k, v in domains.items()},
            "sss8_items": (sss or {}).get("items"),
        },
        "domains": domains,
        "sss8": sss,
        "schmerzstaerke": pain_nrs,
        "scores": scores,
        "answered_count": len([k for k, v in answers.items() if v is not None and v != ""]),
        "scoring": "limesurvey_promis_t",
    }


def _as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _score_ace_d(answers: dict[str, Any]) -> dict[str, Any]:
    total = 0
    for i in range(1, 11):
        if _as_int(answers.get(f"ACE{i}")) == 1:
            total += 1
    return {
        "scores": {"ace_sum": total},
        "answered_count": sum(1 for i in range(1, 11) if answers.get(f"ACE{i}") not in (None, "")),
        "scoring": "ace_d_sum",
    }


def _score_ebi(answers: dict[str, Any]) -> dict[str, Any]:
    values = [_as_float(answers.get(f"EBI{i}")) for i in range(1, 7)]
    present = [v for v in values if v is not None]
    mean = round(sum(present) / len(present), 1) if present else None
    scores: dict[str, Any] = {}
    if mean is not None:
        scores["ebi_mean"] = mean
    return {
        "scores": scores,
        "answered_count": len(present),
        "scoring": "ebi_mean",
    }


_PDS_ICD11_FIVE_MAP = {0: 2, 1: 1, 2: 0, 3: 1, 4: 2}


def pds_icd11_item_score(item_number: int, raw: int) -> int:
    """Rohantwort → Punkte (Items 1–10: 2-1-0-1-2; 11–14: 0–3)."""
    if 1 <= item_number <= 10:
        return _PDS_ICD11_FIVE_MAP.get(raw, 0)
    return raw


def _score_pds_icd11(answers: dict[str, Any]) -> dict[str, Any]:
    total = 0
    answered = 0
    for i in range(1, 15):
        raw = _as_int(answers.get(f"PDS{i:02d}"))
        if raw is None:
            continue
        answered += 1
        total += pds_icd11_item_score(i, raw)
    scores: dict[str, Any] = {}
    if answered:
        scores["pds_sum"] = total
    return {
        "scores": scores,
        "answered_count": answered,
        "scoring": "pds_icd11_sum",
    }


def _score_lpfs_bf(answers: dict[str, Any]) -> dict[str, Any]:
    self_vals = [_as_int(answers.get(f"LPFS{i:02d}")) for i in range(1, 7)]
    interp_vals = [_as_int(answers.get(f"LPFS{i:02d}")) for i in range(7, 13)]
    self_present = [v for v in self_vals if v is not None]
    interp_present = [v for v in interp_vals if v is not None]
    values = self_present + interp_present
    scores: dict[str, Any] = {}
    if values:
        scores["lpfs_sum"] = sum(values)
    if self_present:
        scores["lpfs_self"] = sum(self_present)
    if interp_present:
        scores["lpfs_interpersonal"] = sum(interp_present)
    return {
        "scores": scores,
        "answered_count": len(values),
        "scoring": "lpfs_bf_sum",
    }


def _score_opd_sf(answers: dict[str, Any]) -> dict[str, Any]:
    values: list[int] = []
    for i in range(1, 13):
        val = _as_int(answers.get(f"OPDSF{i:02d}"))
        if val is not None:
            values.append(val)
    scores: dict[str, Any] = {}
    if values:
        scores["opd_sf_sum"] = sum(values)
        scores["opd_sf_mean"] = round(sum(values) / len(values), 2)
    return {
        "scores": scores,
        "answered_count": len(values),
        "scoring": "opd_sf_sum",
    }


def _score_scl_k9(
    answers: dict[str, Any],
    *,
    sex: str | None = None,
    age: int | None = None,
) -> dict[str, Any]:
    from prom_api.scoring_scl_k9 import score_scl_k9

    items = [_as_int(answers.get(f"SCL{i}")) for i in range(1, 10)]
    scored = (
        score_scl_k9(items, sex=sex, age=age)
        if sex in ("m", "f") and age is not None
        else score_scl_k9(items)
    )
    scores: dict[str, Any] = {
        "scl_sum": scored["sum_score"],
        "scl_gsi": scored["gsi_mean"],
    }
    if scored.get("percentile") is not None:
        scores["scl_percentile"] = scored["percentile"]
    return {
        "scores": scores,
        "answered_count": sum(1 for v in items if v is not None),
        "scoring": "scl_k9",
        "scl_k9": scored,
    }


def compute_metrics_for_questionnaire(
    questionnaire_id: str | None,
    answers: dict[str, Any],
    *,
    sex: str | None = None,
    age: int | None = None,
) -> dict[str, Any]:
    """Fragebogen-spezifische Kennzahlen (JIPSI/PROMIS oder Zusatzinstrumente)."""
    qid = (questionnaire_id or "").casefold()
    if qid in {"", "jipsi", "gipsy"}:
        return compute_metrics(answers)
    if qid == "ace_d":
        return _score_ace_d(answers)
    if qid == "ebi":
        return _score_ebi(answers)
    if qid == "scl_k9":
        return _score_scl_k9(answers, sex=sex, age=age)
    if qid == "opd_sf":
        return _score_opd_sf(answers)
    if qid == "pds_icd11":
        return _score_pds_icd11(answers)
    if qid == "lpfs_bf":
        return _score_lpfs_bf(answers)
    if qid == "screening":
        from prom_api.surveys.addiction_match import enrich_screening_metrics

        base = {
            "scores": {},
            "answered_count": len([k for k, v in answers.items() if v is not None and v != ""]),
            "scoring": "screening",
        }
        return enrich_screening_metrics(base, answers)
    return {
        "scores": {},
        "answered_count": len([k for k, v in answers.items() if v is not None and v != ""]),
        "scoring": "none",
    }


def metrics_to_text_lines(metrics: dict[str, Any]) -> list[str]:
    """Kompakte Zeilen für RAG-Dokumente."""
    scores = metrics.get("scores") or {}
    if not scores:
        return []
    lines = ["kennzahlen:"]
    order = [
        "funktion_t",
        "schlaf_t",
        "erschoepfung_t",
        "schmerz_t",
        "angst_t",
        "depression_t",
        "sozial_t",
        "sss8_sum",
        "sss8_band",
        "schmerzstaerke",
        "gesamtwert_z",
        "gesamtwert_band",
    ]
    seen: set[str] = set()
    for key in order:
        if key in scores:
            lines.append(f"  {key}: {scores[key]}")
            seen.add(key)
    for key, val in scores.items():
        if key not in seen:
            lines.append(f"  {key}: {val}")
    return lines
