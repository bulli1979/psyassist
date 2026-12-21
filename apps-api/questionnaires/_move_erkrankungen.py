"""Verschiebt die chronischen Erkrankungen aus GIPSY ins Screening."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = Path(__file__).resolve().parent
PUBLIC = ROOT / "apps-survey-web" / "public" / "questionnaires"

jipsi = json.loads((API / "jipsi.v1.json").read_text(encoding="utf-8"))
screening = json.loads((API / "screening.v1.json").read_text(encoding="utf-8"))
diseases = [item for item in jipsi["items"] if item["id"].startswith("Q13")]
known = {item["id"] for item in screening["items"]}
if not any(section["id"] == "erkrankungen" for section in screening["sections"]):
    screening["sections"].append({"id": "erkrankungen", "title": "Chronische Erkrankungen"})
for item in diseases:
    if item["id"] in known:
        continue
    item = dict(item)
    item["section_id"] = "erkrankungen"
    item["domain"] = "erkrankungen"
    screening["items"].append(item)
screening["version"] = "1.1.0"
screening["description"] = (
    "Modul 3 des gi-ps plus die chronischen Erkrankungen. "
    "Essstörung, Trauma, Alkohol, Nikotin, Selbstverletzung, Substanzen, "
    "Verhaltenssucht, Sexualität und bekannte Erkrankungen. "
    "Dieselben Fragen stehen nicht noch einmal im GIPSY-Bogen."
)
text = json.dumps(screening, ensure_ascii=False, indent=2) + "\n"
for path in (API / "screening.v1.json", PUBLIC / "screening.v1.json"):
    path.write_text(text, encoding="utf-8")
    print(path, len(screening["items"]))
