"""Erzeugt diagnosis_catalog.json aus der BfArM ICD-10-GM ClaML-XML.

Quellenangabe: siehe ../../icd10gm2026syst-claml/ATTRIBUTION.md
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
XML = (
    ROOT / "icd10gm2026syst-claml" / "Klassifikationsdateien" / "icd10gm2026syst_claml_20250912.xml"
)
OUT = ROOT / "apps-api" / "questionnaires" / "diagnosis_catalog.json"

# Optionale Klinik-Aliase (nicht Teil der amtlichen Klassifikation)
LOCAL_ALIASES = [
    "Depression",
    "Angststörung",
    "Somatoforme Störung",
    "PTBS",
    "Essstörung",
]


def preferred_label(class_elem: ET.Element) -> str | None:
    for rub in class_elem.findall("Rubric"):
        if rub.get("kind") != "preferred":
            continue
        lab = rub.find("Label")
        if lab is None:
            continue
        text = " ".join("".join(lab.itertext()).split())
        return text or None
    return None


def main() -> None:
    if not XML.is_file():
        raise SystemExit(f"ClaML nicht gefunden: {XML}")

    entries: set[str] = set()
    category_count = 0
    for _event, elem in ET.iterparse(XML, events=("end",)):
        if elem.tag != "Class":
            continue
        if elem.get("kind") == "category":
            code = (elem.get("code") or "").strip()
            if code:
                entries.add(code)
                label = preferred_label(elem)
                if label:
                    entries.add(label)
                category_count += 1
        elem.clear()

    for alias in LOCAL_ALIASES:
        entries.add(alias)

    ordered = sorted(entries, key=lambda s: (s.casefold(), s))
    payload = {
        "version": 2,
        "description": (
            "Soft-Validierung Diagnosen (Freitext erlaubt; unbekannte Werte nur markieren). "
            "Basis: ICD-10-GM 2026 Systematisches Verzeichnis (ClaML), BfArM. "
            "Siehe icd10gm2026syst-claml/ATTRIBUTION.md."
        ),
        "source": {
            "classification": "ICD-10-GM",
            "version": "2026",
            "oid": "1.2.276.0.76.5.554",
            "stand": "2025-09-12",
            "file": "icd10gm2026syst-claml/Klassifikationsdateien/icd10gm2026syst_claml_20250912.xml",
            "publisher": "Bundesinstitut für Arzneimittel und Medizinprodukte (BfArM)",
            "category_classes": category_count,
        },
        "entries": ordered,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT} ({len(ordered)} entries from {category_count} categories)")


if __name__ == "__main__":
    main()
