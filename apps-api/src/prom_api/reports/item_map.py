"""Antwort-IDs der Survey-App → gi_ps Item-Keys (c00xx)."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from prom_api.questionnaires.loader import load_questionnaire
from prom_api.scoring import normalize_answer_key, promis_item_map, sss_items


@lru_cache(maxsize=1)
def promis_to_gi_ps() -> dict[str, str]:
    """PROMIS-/SSS-Codes → gi_ps-Keys (Reihenfolge je Domäne)."""
    # Domänen-Reihenfolge entspricht dem gi_ps-Katalog
    domain_targets = {
        "funktion": ["c0064", "c0065", "c0066", "c0067"],
        "schlaf": ["c0068", "c0069", "c0070", "c0071"],
        "erschoepfung": ["c0072", "c0073", "c0074", "c0075"],
        # Schmerzbeeinträchtigung: 3 Items (PAININ22 nur einmal)
        "schmerz": ["c0076", "c0077", "c0078"],
        "angst": ["c0088", "c0089", "c0090", "c0091"],
        "depression": ["c0092", "c0093", "c0094", "c0095"],
        "sozial": ["c0096", "c0097", "c0098", "c0099"],
    }
    out: dict[str, str] = {}
    for domain, targets in domain_targets.items():
        sources = list(dict.fromkeys(promis_item_map().get(domain, [])))
        for src, dst in zip(sources, targets, strict=False):
            out[src] = dst
            out[normalize_answer_key(src)] = dst
    for src, dst in zip(sss_items(), [f"c00{i}" for i in range(80, 88)], strict=True):
        out[src] = dst
        out[normalize_answer_key(src)] = dst
    out["GLOBAL07"] = "c0079"
    out[normalize_answer_key("GLOBAL07")] = "c0079"
    return out


_SCREENING_GI_PS_STABLE: dict[str, str] = {
    "ESS1": "c0100",
    "ESS2": "c0101",
    "ESS3": "c0102",
    "TRAUMA1": "c0103",
    "TRAUMA2": "c0104",
    "TRAUMA_VIOLENCE": "c0105",
    "TRAUMA_JOB": "c0106",
    "TRAUMA_WAR": "c0107",
    "TRAUMA_CAPTIVITY": "c0108",
    "ALK1": "c0109",
    "ALK2": "c0110",
    "ALK3": "c0111",
    "ALK4": "c0112",
    "ALK5": "c0113",
    "NIKOTIN1": "c0114",
    "NIKOTIN2": "c0115",
    "NIKOTIN3": "c0116",
    "NIKOTIN4": "c0117",
    "NIKOTIN5": "c0118",
    "NIKOTIN6": "c0119",
    "NIKOTIN7": "c0120",
    "NIKOTIN8": "c0121",
    "SV1": "c0122",
    "SV_CURRENT": "c0124",
    "ANGER_ATTACK": "c0128",
    "HURT_OTHERS": "c0129",
    "CONVICTION": "c0130",
    "DROGEN1": "c0131",
    "Sucht1": "c0132",
    "SEX2": "c0133",
    "SEX3": "c0134",
    "MEDIEN1": "c0135",
    "MEDIEN2": "c0136",
    "MEDIEN3": "c0137",
    "MEDIK_OPIATE": "c0138",
    "MEDIK_BENZO": "c0139",
}


@lru_cache(maxsize=1)
def screening_to_gi_ps() -> dict[str, str]:
    """Screening-Item-ID → gi_ps-Key (fest, unabhängig von Fragebogen-Reihenfolge)."""
    out: dict[str, str] = {}
    for item_id, key in _SCREENING_GI_PS_STABLE.items():
        out[item_id] = key
        out[normalize_answer_key(item_id)] = key
    q_index = 0
    for item in load_questionnaire("screening").items:
        if not item.id.startswith("Q13_"):
            continue
        key = f"c0{140 + q_index:03d}"
        out[item.id] = key
        out[normalize_answer_key(item.id)] = key
        q_index += 1
    return out


def map_answers_to_gi_ps(answers: dict[str, Any]) -> dict[str, Any]:
    """Beliebige Session-Antworten auf gi_ps-Keys abbilden (unbekannte Keys bleiben)."""
    promis = promis_to_gi_ps()
    screening = screening_to_gi_ps()
    mapped: dict[str, Any] = {}
    for raw_key, value in answers.items():
        if value is None or value == "":
            continue
        key = str(raw_key)
        canon = normalize_answer_key(key)
        target = promis.get(key) or promis.get(canon) or screening.get(key) or screening.get(canon)
        if target:
            mapped[target] = value
        else:
            # bereits gi_ps-Key oder freies Feld
            mapped[key] = value
    return mapped


def patient_frame_answers(
    *,
    care_setting: str | None,
    primary_diagnosis: str | None,
    secondary_organic: str | None,
    secondary_psychic: str | None,
    age: int | None,
    sex: str | None,
) -> dict[str, Any]:
    """Rahmenfelder aus Patientenakte (gi_ps c0005…)."""
    out: dict[str, Any] = {}
    if care_setting == "stationaer":
        out["c0005"] = 1
    elif care_setting == "tagesklinik_tk":
        out["c0005"] = 2
    if primary_diagnosis:
        out["c0006"] = primary_diagnosis
    if secondary_organic:
        out["c0007"] = secondary_organic
    if secondary_psychic:
        out["c0008"] = secondary_psychic
    if age is not None:
        out["c0026"] = int(age)
    if sex == "m":
        out["c0027"] = 1
    elif sex == "f":
        out["c0027"] = 2
    elif sex in {"d", "u"}:
        out["c0027"] = 3
    return out
