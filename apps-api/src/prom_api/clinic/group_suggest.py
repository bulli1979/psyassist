"""Gruppen-Vorschlag aus Kennzahlen der Wellen 1 und 2.

Regel (v1): Domänen-z mit |z| ≥ Schwelle („auffällig“) in den
assignment_params einer Gruppe → Score = Summe |z| der Treffer;
bei Gleichstand mehr Treffer, dann Gruppenname. care_setting des
Patienten filtert Kandidaten, falls gesetzt.
"""

from __future__ import annotations

from typing import Any

from prom_api.clinic.assignment_params import _load_catalog
from prom_api.models import CareGroup, MeasurementWave, Patient, SurveySession
from prom_api.scoring import severity_band

# |z| ≥ 1.5 = „auffällig“ (Wutzler-Bänder in scoring.severity_band)
DEFAULT_SIGNIFICANT_Z = 1.5
SOURCE_WAVE_NUMBERS = frozenset({1, 2})


def param_catalog_by_id() -> dict[str, dict[str, Any]]:
    return {p.id: p.model_dump(mode="json") for p in _load_catalog().params}


def domain_z_from_metrics(metrics: dict[str, Any] | None) -> dict[str, float]:
    """Domain-ID → Belastungs-z (positiv = mehr Belastung)."""
    if not metrics:
        return {}
    out: dict[str, float] = {}
    domains = metrics.get("domains") or {}
    if isinstance(domains, dict):
        for domain_id, block in domains.items():
            if isinstance(block, dict) and block.get("z") is not None:
                out[str(domain_id)] = float(block["z"])
    scores = metrics.get("scores") or {}
    if isinstance(scores, dict) and scores.get("schmerzstaerke_z") is not None:
        out.setdefault("schmerzstaerke", float(scores["schmerzstaerke_z"]))
    return out


def merge_domain_z(parts: list[dict[str, float]]) -> dict[str, float]:
    """Pro Domäne die stärkste Belastung (|z|) über Wellen/Sessions."""
    merged: dict[str, float] = {}
    for part in parts:
        for domain_id, z in part.items():
            prev = merged.get(domain_id)
            if prev is None or abs(z) > abs(prev):
                merged[domain_id] = z
    return merged


def collect_wave12_domain_z(
    waves: list[MeasurementWave],
    surveys: list[SurveySession],
) -> tuple[dict[str, float], list[int]]:
    wave_by_id = {w.id: w for w in waves}
    used_waves: set[int] = set()
    parts: list[dict[str, float]] = []
    for session in surveys:
        if session.status != "completed":
            continue
        wave = wave_by_id.get(session.wave_id or "")
        if wave is None or wave.wave_number not in SOURCE_WAVE_NUMBERS:
            continue
        zs = domain_z_from_metrics(session.metrics)
        if not zs:
            continue
        parts.append(zs)
        used_waves.add(wave.wave_number)
    return merge_domain_z(parts), sorted(used_waves)


def _param_domain(param_id: str, catalog: dict[str, dict[str, Any]]) -> str | None:
    entry = catalog.get(param_id)
    if not entry:
        return None
    return entry.get("domain") or param_id


def score_group_against_domains(
    group: CareGroup,
    domain_z: dict[str, float],
    *,
    significant_z: float,
    catalog: dict[str, dict[str, Any]],
) -> tuple[float, list[dict[str, Any]]]:
    highlights: list[dict[str, Any]] = []
    for param_id in group.assignment_params:
        domain = _param_domain(param_id, catalog)
        if not domain or domain not in domain_z:
            continue
        z = domain_z[domain]
        if abs(z) < significant_z:
            continue
        title = (catalog.get(param_id) or {}).get("title") or param_id
        highlights.append(
            {
                "param_id": param_id,
                "domain": domain,
                "title": title,
                "z": round(z, 2),
                "band": severity_band(z),
            }
        )
    highlights.sort(key=lambda h: abs(float(h["z"])), reverse=True)
    score = round(sum(abs(float(h["z"])) for h in highlights), 2)
    return score, highlights


def format_suggestion_reason(group_name: str, highlights: list[dict[str, Any]]) -> str:
    if not highlights:
        return f"Vorschlag {group_name}."
    parts = [
        f"{h['title']} z = {h['z']:+g}" if float(h["z"]) != 0 else f"{h['title']} z = 0"
        for h in highlights[:4]
    ]
    joined = " und ".join(parts) if len(parts) <= 2 else ", ".join(parts[:-1]) + f" und {parts[-1]}"
    return (
        f"Vorschlag {group_name}, weil {joined} "
        f"deutlich von der Norm abweichen (|z| ≥ {DEFAULT_SIGNIFICANT_Z:g})."
    )


def suggest_group_for_patient(
    patient: Patient,
    groups: list[CareGroup],
    waves: list[MeasurementWave],
    surveys: list[SurveySession],
    *,
    significant_z: float = DEFAULT_SIGNIFICANT_Z,
) -> dict[str, Any]:
    domain_z, used_waves = collect_wave12_domain_z(waves, surveys)
    catalog = param_catalog_by_id()

    if not domain_z:
        return {
            "available": False,
            "suggested_group_id": None,
            "suggested_group_name": None,
            "reason_text": None,
            "highlights": [],
            "score": 0.0,
            "source_wave_numbers": used_waves,
            "significant_z": significant_z,
            "message": "Noch keine auswertbaren Kennzahlen aus Welle 1 oder 2 (abgeschlossene Bögen).",
            "candidates": [],
        }

    candidates_in: list[CareGroup] = list(groups)
    if patient.care_setting:
        matched = [g for g in groups if g.care_setting == patient.care_setting]
        if matched:
            candidates_in = matched

    scored: list[dict[str, Any]] = []
    for group in candidates_in:
        score, highlights = score_group_against_domains(
            group,
            domain_z,
            significant_z=significant_z,
            catalog=catalog,
        )
        if score <= 0 or not highlights:
            continue
        scored.append(
            {
                "group_id": group.id,
                "group_name": group.name,
                "care_setting": group.care_setting,
                "score": score,
                "highlights": highlights,
                "reason_text": format_suggestion_reason(group.name, highlights),
            }
        )

    scored.sort(
        key=lambda c: (-float(c["score"]), -len(c["highlights"]), str(c["group_name"]).casefold())
    )

    if not scored:
        return {
            "available": False,
            "suggested_group_id": None,
            "suggested_group_name": None,
            "reason_text": None,
            "highlights": [],
            "score": 0.0,
            "source_wave_numbers": used_waves,
            "significant_z": significant_z,
            "message": (
                f"Kennzahlen aus Welle {', '.join(str(n) for n in used_waves)} vorhanden, "
                f"aber keine Gruppe mit |z| ≥ {significant_z:g} in den Zuweisungsparametern."
            ),
            "candidates": [],
            "domain_z": {k: round(v, 2) for k, v in sorted(domain_z.items())},
        }

    best = scored[0]
    return {
        "available": True,
        "suggested_group_id": best["group_id"],
        "suggested_group_name": best["group_name"],
        "reason_text": best["reason_text"],
        "highlights": best["highlights"],
        "score": best["score"],
        "source_wave_numbers": used_waves,
        "significant_z": significant_z,
        "message": None,
        "candidates": [
            {
                "group_id": c["group_id"],
                "group_name": c["group_name"],
                "score": c["score"],
            }
            for c in scored[:5]
        ],
        "domain_z": {k: round(v, 2) for k, v in sorted(domain_z.items())},
    }
