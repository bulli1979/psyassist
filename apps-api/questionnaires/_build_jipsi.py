"""Schreibt den vollen GIPSY-Bogen aus dem LimeSurvey-Export.

Jede Frage aus survey_789839 ausser Screening, Scores und Technikfeldern.
Der Schwerpunkt (domain) ordnet die Frage einer Skala zu; die Frage selbst bleibt im Bogen.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frageboegen"))

from _build_fragenkatalog import gipsy_from_limesurvey  # noqa: E402

CAT = Path(__file__).resolve().parent
TARGETS = [
    CAT / "jipsi.v1.json",
    ROOT / "apps-survey-web" / "public" / "questionnaires" / "jipsi.v1.json",
]


def _num(value):
    text = str(value).strip()
    if text.isdigit() or (text.startswith("-") and text[1:].isdigit()):
        return int(text)
    try:
        number = float(text.replace(",", "."))
    except ValueError:
        return value
    if number.is_integer():
        return int(number)
    return number


def _norm_options(options: list[dict]) -> list[dict]:
    out = []
    for opt in options:
        label = str(opt.get("label") or "").strip()
        out.append({"value": _num(opt.get("value")), "label": label})
    return out


def _signature(options: list[dict]) -> frozenset:
    return frozenset((opt["value"], opt["label"].casefold()) for opt in options)


def _load_sets() -> dict[str, frozenset]:
    raw = json.loads((CAT / "option_sets.json").read_text(encoding="utf-8"))
    signatures = {}
    for key, block in (raw.get("sets") or {}).items():
        signatures[key] = _signature(_norm_options(block.get("options") or []))
    return signatures


def _domains() -> dict[str, str]:
    raw = json.loads(
        (
            ROOT / "apps-api" / "src" / "prom_api" / "data" / "limesurvey_promis_tscores.json"
        ).read_text(encoding="utf-8")
    )
    mapping: dict[str, str] = {}
    for domain, ids in (raw.get("raw_sums") or {}).items():
        for item_id in ids:
            mapping[str(item_id)] = domain
    mapping["GLOBAL07"] = "schmerz"
    return mapping


def _kind(item_id: str, options: list[dict], declared: str, set_key: str | None) -> str:
    if declared == "number":
        return "number"
    if declared == "text" or not options:
        return "text"
    if set_key == "scale_0_10" or (
        len(options) >= 7 and all(str(opt["label"]).isdigit() for opt in options)
    ):
        return "scale10"
    if set_key in {"yes_no", "yes_no_lower"} or len(options) <= 2:
        return "choice"
    return "likert"


# Wutzler et al. 2023: gi-ps Modul 1 (Items 1–13) und Modul 2 (Items 14–49).
# Modul 3 ist der eigene Screening-Bogen. OPD, SCL, Medikamente und Katamnese gehören nicht dazu.
_LABELS = {
    "AN3": "Es fiel mir schwer, etwas anzufangen, weil ich müde war.",
    "FATEXP41": "Ich fühlte mich im Allgemeinen schlapp.",
    "FATEXP40": "Ich war im Allgemeinen erschöpft.",
    "GLOBAL07": "Wie würden Sie Ihre Schmerzen im Allgemeinen einschätzen?",
    "Q13_4": "Beinschmerz bei Laufen",
    "Q13_15": "Magen-Darm-Erkrankungen",
    "Q13_16": "Hauterkrankungen",
    "Q13_18": "Chronische Schmerzerkrankung",
    "Q13_19": "Depression",
    "Q13_20": "Angststörung",
    "Q13_25": "sonstige",
}


def _keep(item_id: str, scored: set[str]) -> bool:
    if item_id in scored or item_id == "GLOBAL07":
        return True
    if item_id in {"Q01", "Q02", "Q10a"}:
        return False
    return item_id in {f"Q{number:02d}" for number in range(1, 13)}


def _paper_options(item_id: str, options: list[dict]) -> list[dict]:
    if item_id == "Q09":
        return [
            {"value": 0, "label": "keine Arbeitsunfähigkeit"},
            {"value": 1, "label": "bis zu 6 Wochen"},
            {"value": 2, "label": "7 Wochen bis 6 Monate"},
            {"value": 3, "label": "7 bis 18 Monate"},
            {"value": 4, "label": "länger als 18 Monate"},
        ]
    if item_id == "Q12":
        return [
            {"value": 0, "label": "keine Glaubensgemeinschaft"},
            {"value": 1, "label": "christlich"},
            {"value": 2, "label": "muslimisch"},
            {"value": 3, "label": "jüdisch"},
            {"value": 4, "label": "andere Glaubensgemeinschaft"},
        ]
    return options


def build() -> dict:
    source = gipsy_from_limesurvey()
    sets = _load_sets()
    domains = _domains()
    sections = [{"id": "gesundheit", "title": "Allgemeine Gesundheit"}]
    seen = {"gesundheit"}
    for section in source["sections"]:
        if section["id"] not in seen:
            seen.add(section["id"])
            sections.append(section)

    items = []
    seen_ids: set[str] = set()
    for raw in source["items"]:
        item_id = raw["id"]
        if item_id in seen_ids:
            continue
        seen_ids.add(item_id)
        if not _keep(item_id, set(domains)):
            continue
        options = _paper_options(item_id, _norm_options(raw.get("options") or []))
        if item_id.startswith("Q13") and {(o["value"], o["label"]) for o in options} == {
            (1, "Ja"),
            (0, "Nicht Gewählt"),
        }:
            options = [{"value": 1, "label": "Ja"}, {"value": 0, "label": "Nein"}]
        signature = _signature(options)
        set_key = next((key for key, sig in sets.items() if sig == signature), None)
        kind = _kind(item_id, options, raw["type"], set_key)
        section_id = raw["section_id"]
        if item_id.startswith("GLOBAL") and item_id != "GLOBAL07":
            section_id = "gesundheit"
        domain = domains.get(item_id, section_id)
        item = {
            "id": item_id,
            "section_id": section_id,
            "domain": domain,
            "label": _LABELS.get(item_id, raw["label"]),
            "type": kind,
            "required": kind != "text",
        }
        if item_id == "GLOBAL07":
            item["note"] = "0 = keine Schmerzen. 10 = schlimmster vorstellbarer Schmerz."
        if kind == "scale10":
            item["min"] = 0
            item["max"] = 10
            if set_key:
                item["option_set"] = set_key
            elif options:
                item["options"] = options
        elif set_key:
            item["option_set"] = set_key
        elif options:
            item["options"] = options
        items.append(item)

    used = {item["section_id"] for item in items}
    return {
        "id": "jipsi",
        "version": "1.2.0",
        "title": "GIPSY – Gesundheitsinventar Psychosomatik",
        "short_title": "GIPSY",
        "locale": "de-DE",
        "status": "active",
        "description": (
            "gi-ps nach Wutzler et al. 2023, ohne Screening. "
            "Modul 1 nur Soziodemografie, Modul 2 der psychosomatische Gesundheitszustand (PROMIS und SSS-8). "
            "Chronische Erkrankungen und die übrigen Screening-Fragen stehen im Screening-Bogen. "
            "Kennzahlen entstehen je Schwerpunkt aus den zugeordneten Fragen."
        ),
        "sections": [section for section in sections if section["id"] in used],
        "items": items,
    }


def main() -> None:
    payload = build()
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    for path in TARGETS:
        path.write_text(text, encoding="utf-8")
        print(path, len(payload["items"]))


if __name__ == "__main__":
    main()
