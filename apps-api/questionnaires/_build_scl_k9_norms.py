"""Einmal-Skript: Petrowski 2019 Normtabellen → JSON."""

from __future__ import annotations

import json
from pathlib import Path

AGES = ["14-24", "25-34", "35-44", "45-54", "55-64", "65-74", "75-94"]

MALES = {
    0: [43.5, 40.1, 41.1, 34.7, 33.2, 32.5, 16.9],
    1: [55.0, 53.5, 52.6, 47.9, 47.6, 46.6, 30.8],
    2: [62.6, 63.4, 64.1, 58.4, 60.6, 55.5, 44.6],
    3: [71.8, 77.5, 71.4, 68.9, 67.8, 63.4, 53.8],
    4: [77.9, 78.9, 77.6, 75.3, 73.6, 70.7, 63.1],
    5: [80.9, 82.4, 81.8, 80.5, 76.9, 78.0, 69.2],
    6: [85.5, 85.2, 85.9, 84.2, 82.7, 82.2, 78.5],
    7: [87.0, 86.6, 87.0, 87.9, 85.1, 85.9, 83.1],
    8: [90.1, 89.4, 89.1, 88.9, 87.5, 89.5, 84.6],
    9: [91.6, 91.5, 90.6, 91.1, 89.9, 91.1, 86.2],
    10: [94.7, 91.5, 91.7, 92.6, 90.9, 91.6, 89.2],
    11: [94.7, 93.0, 92.7, 93.2, 93.3, 93.7, 89.2],
    12: [95.4, 94.4, 94.3, 94.7, 95.2, 95.8, 92.3],
    13: [96.2, 94.4, 94.3, 95.8, 95.7, 96.3, 93.8],
    14: [96.9, 95.8, 94.8, 96.8, 96.6, 96.3, 93.8],
    15: [98.5, 96.5, 96.4, 97.4, 96.6, 97.9, 93.8],
    16: [99.2, 96.5, 96.4, 98.4, 97.1, 98.4, 93.8],
    17: [99.2, 98.6, 96.9, 98.4, 97.1, 98.4, 93.8],
    18: [99.2, 99.3, 97.4, 98.9, 97.1, 99.0, 93.8],
    19: [99.2, 99.3, 97.9, 99.5, 98.1, 99.0, 95.4],
    20: [99.2, 99.3, 99.0, 99.5, 98.1, 99.5, 95.4],
    21: [99.2, 99.3, 99.5, 99.5, 99.0, 99.5, 95.4],
    22: [100, 100, 99.5, 99.5, 99.5, 99.5, 95.4],
    23: [None, None, 99.5, 99.5, 100, 99.5, 95.4],
    24: [None, None, 100, 99.5, 100, None, 96.9],
    25: [None, None, None, 100, 100, None, None],
}

FEMALES = {
    0: [30.0, 31.6, 30.2, 32.6, 25.5, 26.2, 20.3],
    1: [43.8, 43.9, 40.9, 47.4, 40.0, 38.7, 32.2],
    2: [51.5, 56.1, 53.3, 62.2, 51.4, 48.2, 44.1],
    3: [63.1, 64.7, 63.9, 68.3, 62.3, 58.6, 54.2],
    4: [70.0, 72.7, 70.1, 73.9, 67.7, 63.9, 64.4],
    5: [74.6, 79.7, 75.6, 80.0, 71.8, 71.2, 68.6],
    6: [79.2, 81.8, 81.8, 85.2, 75.0, 75.9, 72.9],
    7: [80.0, 85.6, 84.9, 87.8, 80.9, 79.1, 76.3],
    8: [83.1, 87.7, 87.6, 90.0, 82.3, 82.7, 79.7],
    9: [85.4, 89.3, 90.0, 92.2, 86.8, 85.9, 82.2],
    10: [86.2, 90.9, 92.4, 92.6, 90.5, 89.0, 84.7],
    11: [86.9, 92.0, 93.8, 94.3, 90.9, 90.6, 85.6],
    12: [87.7, 93.0, 94.5, 95.2, 92.7, 91.1, 89.0],
    13: [90.0, 94.7, 94.8, 95.2, 95.0, 91.6, 89.8],
    14: [90.8, 95.2, 95.5, 95.2, 97.3, 91.6, 93.2],
    15: [92.3, 95.2, 95.9, 97.0, 97.7, 92.7, 94.1],
    16: [95.4, 95.7, 97.3, 97.8, 98.2, 93.2, 95.8],
    17: [96.9, 97.9, 97.6, 97.8, 99.5, 94.8, 95.8],
    18: [97.7, 98.4, 98.6, 98.3, 99.5, 96.3, 96.6],
    19: [98.5, 99.5, 98.6, 98.3, 99.5, 96.3, 98.3],
    20: [99.2, 99.5, 98.6, 99.1, 100, 97.4, 98.3],
    21: [99.2, 99.5, 98.6, 99.6, None, 98.4, 99.2],
    22: [100, 99.5, 99.0, 99.6, None, 98.4, 99.2],
    23: [None, 100, 99.0, 100, None, 98.4, 99.2],
    24: [None, None, 99.0, None, None, 98.4, 99.2],
    25: [None, None, 99.0, None, None, 98.4, 99.2],
    26: [None, None, 99.0, None, None, 99.5, 99.2],
    27: [None, None, 99.3, None, None, 99.5, 100],
    28: [None, None, 99.3, None, None, 100, None],
    29: [None, None, 99.3, None, None, None, None],
    30: [None, None, 99.3, None, None, None, None],
    31: [None, None, 99.3, None, None, None, None],
    32: [None, None, 99.3, None, None, None, None],
    33: [None, None, 99.3, None, None, None, None],
    34: [None, None, 99.3, None, None, None, None],
    35: [None, None, 99.3, None, None, None, None],
    36: [None, None, 100, None, None, None, None],
}


def to_band_map(rows: dict[int, list]) -> dict[str, dict[str, float]]:
    out = {a: {} for a in AGES}
    for score, vals in rows.items():
        for age, value in zip(AGES, vals):
            if value is not None:
                out[age][str(score)] = value
    return out


def main() -> None:
    doc = {
        "id": "scl_k9_norms_petrowski2019",
        "instrument": "SCL-K-9",
        "citation": "petrowski2019sclk9",
        "doi": "10.1371/journal.pone.0213490",
        "source_pdf": (
            "literatur/Petrowski et al. - 2019 - Symptom-Checklist-K-9 "
            "Norm values and factorial structure in a representative German sample.pdf"
        ),
        "scoring": {
            "item_scale": [0, 1, 2, 3, 4],
            "item_labels_en": [
                "not at all",
                "sometimes",
                "rather intense",
                "intense",
                "very intense",
            ],
            "item_labels_de_draft": [
                "überhaupt nicht",
                "ein wenig",
                "ziemlich",
                "stark",
                "sehr stark",
            ],
            "n_items": 9,
            "sum_score": (
                "Summe der 9 Itemwerte (0–36). " "Petrowski-Normtabellen nutzen diesen Sum Score."
            ),
            "gsi_mean": "Optional: GSI = Summe / 9 (0–4), klassische SCL-Mittelwert-Logik.",
            "time_frame": "letzte 7 Tage",
            "note": (
                "Ein Faktor (psychische Belastung). Keine Subskalen. "
                "Perzentile nach Geschlecht und Altersgruppe."
            ),
        },
        "age_bands": AGES,
        "percentiles": {
            "male": to_band_map(MALES),
            "female": to_band_map(FEMALES),
        },
        "sample_notes": {"males_n": 1119, "females_n": 1367, "complete_n": 2486},
    }
    out = Path(__file__).with_name("scl_k9_norms.petrowski2019.json")
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
