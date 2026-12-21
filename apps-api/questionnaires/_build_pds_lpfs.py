"""PDS-ICD-11 und LPFS-BF 2.0 JSON aus deutschen PDF-Quellen (arbeit/frageboegen/)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SURVEY_WEB = ROOT.parent.parent / "apps-survey-web" / "public" / "questionnaires"

PDS_DOMAINS: list[tuple[str, list[str]]] = [
    (
        "1. Identität",
        [
            "Ich weiß oft nicht, wer ich bin, besonders in Gesellschaft anderer Menschen.",
            "Ich bin manchmal verwirrt darüber, wer ich bin, besonders in Gesellschaft anderer Menschen.",
            "Ich habe ein stabiles Bild von mir selbst.",
            "Mein Selbstbild ist insgesamt zu starr und einseitig (z.B. in Bezug auf die Arbeit oder eine andere Person).",
            "Mein Selbstbild ist viel zu einseitig und lässt sich nicht verändern, egal was passiert.",
        ],
    ),
    (
        "2. Selbstwert",
        [
            "Die meiste Zeit fühle ich mich wertlos, was sich auf meine Beziehungen zu anderen Menschen auswirkt.",
            "Es fällt mir oft schwer, mich selbst zu mögen, was sich manchmal auf meine Beziehungen zu anderen Menschen auswirkt.",
            "Ich bin normalerweise zufrieden damit, wie ich bin.",
            "Ich habe oft das Gefühl, besser zu sein als andere, was sich auf meine Beziehungen zu anderen Menschen auswirkt.",
            "Ich fühle mich anderen überlegen, was sich auf meine Beziehungen zu anderen Menschen auswirkt.",
        ],
    ),
    (
        "3. Selbstwahrnehmung",
        [
            "Ich habe keine Stärken.",
            "Ich habe wenige Stärken.",
            "Ich kann meine Stärken und Schwächen gut einschätzen.",
            "Ich habe nur wenige Schwächen oder Unzulänglichkeiten.",
            "Ich habe keine Schwächen oder Unzulänglichkeiten.",
        ],
    ),
    (
        "4. Ziele",
        [
            "Ich bin kaum in der Lage, mir Ziele zu setzen und sie zu verfolgen.",
            "Es fällt mir manchmal schwer, mir Ziele zu setzen und sie zu verfolgen.",
            "Ich habe kein Problem damit, mir realistische Ziele zu setzen und sie zu verfolgen.",
            "Es fällt mir manchmal schwer, meine Ziele zu ändern, selbst wenn sie zu schwer zu erreichen sind.",
            "Es fällt mir regelmäßig schwer, meine Ziele zu ändern, selbst wenn sie fast unmöglich zu erreichen sind.",
        ],
    ),
    (
        "5. Interesse an Beziehungen",
        [
            "Ich habe kein Interesse daran, mit anderen Menschen Zeit zu verbringen, und tue alles, um andere zu meiden.",
            "Ich habe wenig Interesse daran, mit anderen Menschen Zeit zu verbringen und meide sie deshalb.",
            "Ich habe ein gutes Gleichgewicht zwischen dem Alleinsein und dem Zusammensein mit anderen.",
            "Ich fühle mich manchmal schlecht, wenn ich nicht mit anderen zusammen bin.",
            "Ich fühle mich oft schlecht, wenn ich nicht mit anderen zusammen bin.",
        ],
    ),
    (
        "6. Perspektivübernahme",
        [
            "Ich denke nie über die Gedanken und Gefühle anderer Menschen nach.",
            "Ich denke oft nicht über die Gedanken und Gefühle anderer Menschen nach.",
            "Ich kann mich gut in die Gedanken und Gefühle anderer Menschen hineinversetzen.",
            "Ich denke oft zu viel darüber nach, wie andere denken und fühlen.",
            "Ich denke immer zu viel darüber nach, wie andere denken und fühlen.",
        ],
    ),
    (
        "7. Gegenseitigkeit in Beziehungen",
        [
            "Andere Menschen beschweren sich immer darüber, dass ich in Beziehungen zu egoistisch bin.",
            "Andere Menschen haben sich manchmal darüber beschwert, dass ich in Beziehungen zu egoistisch bin.",
            "Ich kann enge und für beide Seiten befriedigende Beziehungen aufbauen und aufrechterhalten.",
            "Ich bin manchmal nicht in der Lage, Beziehungen zu beenden, selbst wenn sie schädlich für mich sind.",
            "Ich bin kaum in der Lage, Beziehungen zu beenden, selbst wenn sie schädlich für mich sind.",
        ],
    ),
    (
        "8. Umgang mit Meinungsverschiedenheiten",
        [
            "Ich gerate oft mit anderen Menschen in Meinungsverschiedenheiten, die zu ernsthaften Beziehungsproblemen führen.",
            "Ich gerate manchmal mit anderen Menschen in Meinungsverschiedenheiten, die zu Beziehungsproblemen führen.",
            "Ich kann mit Meinungsverschiedenheiten in Beziehungen auf kooperative Weise umgehen.",
            "Ich vermeide oft Meinungsverschiedenheiten, indem ich anderen nachgebe, auch wenn es für mich von Nachteil ist.",
            "Ich vermeide Meinungsverschiedenheiten und Konflikte mit anderen um jeden Preis.",
        ],
    ),
    (
        "9. Gefühlskontrolle und -ausdruck",
        [
            "Ich kann meine Gefühle oft nicht kontrollieren, was zu ernsthaften Problemen mit anderen führt.",
            "Ich habe manchmal Schwierigkeiten, meine Gefühle zu kontrollieren, was zu gewissen Problemen mit anderen führt.",
            "Ich bin im Allgemeinen in der Lage, meine Gefühle zu kontrollieren und auf angemessene Weise auszudrücken.",
            "Andere Menschen beschweren sich manchmal darüber, dass ich keine Gefühle zeige.",
            "Andere Menschen beschweren sich oft darüber, dass ich überhaupt keine Gefühle zeige.",
        ],
    ),
    (
        "10. Verhaltenskontrolle",
        [
            "Ich handle oft so unüberlegt oder impulsiv, dass es zu ernsthaften Problemen führt.",
            "Ich handle manchmal aus einem Impuls heraus, ohne die Konsequenzen zu bedenken, was zu Problemen führt.",
            "Ich bin im Allgemeinen in der Lage, spontan zu sein und gleichzeitig mein Verhalten auf angemessene Weise zu kontrollieren.",
            "Ich bin manchmal so kontrolliert in meinem Verhalten, dass ich nicht so viel vom Leben habe wie andere.",
            "Ich bin oft so überkontrolliert in meinem Verhalten, dass ich kaum etwas vom Leben habe.",
        ],
    ),
]

PDS_FOUR: list[tuple[str, list[str]]] = [
    (
        "11. Realitätserleben bei Stress",
        [
            "Mein Erleben von Situationen ist in der Regel richtig, selbst wenn ich mich gestresst fühle.",
            "Mein Erleben von Situationen ist etwas verzerrt, wenn ich mich gestresst fühle (z.B. das Schlimmste erwarten; sich abgelehnt fühlen, wenn andere einen kritisieren).",
            "Ich verliere manchmal den Bezug zur Realität, wenn ich mich gestresst fühle (z.B. misstrauisch sein; sich von der Realität abgekoppelt fühlen; Dinge um sich herum wie im Traum erleben).",
            "Ich verliere oft den Bezug zur Realität, wenn ich mich gestresst fühle (z.B. extremes Misstrauen; Dinge sehen oder hören, die andere Menschen nicht wahrnehmen können; außerkörperliche Erfahrungen machen).",
        ],
    ),
    (
        "12. Selbstverletzendes Verhalten",
        [
            "Ich verletze mich nie selbst.",
            "Ich verletze mich in seltenen Fällen selbst.",
            "Ich verletze mich zeitweise selbst.",
            "Ich verletze mich oft selbst.",
        ],
    ),
    (
        "13. Schädigendes Verhalten gegenüber anderen (absichtlich oder unabsichtlich)",
        [
            "Ich füge anderen nie Schaden zu.",
            "Ich füge anderen in seltenen Fällen Schaden zu.",
            "Ich füge anderen zeitweise Schaden zu.",
            "Ich füge anderen oft Schaden zu.",
        ],
    ),
    (
        "14. Beeinträchtigung durch diese Merkmale",
        [
            "Überhaupt nicht",
            "Ein wenig",
            "Mittelmäßig",
            "Sehr stark",
        ],
    ),
]

LPFS_ITEMS: list[str] = [
    "Ich weiß oft nicht, wer ich wirklich bin.",
    "Ich denke oft sehr schlecht über mich selbst.",
    "Meine Gefühle ändern sich, ohne dass ich sie im Griff habe.",
    "Ich habe keine Ahnung, wo ich im Leben hin will.",
    "Ich verstehe oft meine eigenen Gedanken und Gefühle nicht.",
    "Ich stelle oft unrealistische Anforderungen an mich selbst.",
    "Ich habe oft Schwierigkeiten, die Gedanken und Gefühle anderer zu verstehen.",
    "Ich kann es oft schwer aushalten, wenn andere eine andere Meinung haben.",
    "Ich verstehe oft nicht ganz, warum mein Verhalten einen bestimmten Einfluss auf andere hat.",
    "Meine Beziehungen und Freundschaften halten nie lange.",
    "Ich fühle mich oft sehr verletzlich, wenn Beziehungen persönlicher werden.",
    "Es gelingt mir häufig nicht, mit anderen auf eine Weise zusammenzuarbeiten, die für beide Seiten zufriedenstellend ist.",
]


def _pds_json() -> dict:
    items = []
    n = 0
    for title, opts in PDS_DOMAINS:
        n += 1
        items.append(
            {
                "id": f"PDS{n:02d}",
                "section_id": "pds",
                "domain": "personality_icd11",
                "label": f"{title}: Bitte wählen Sie die Aussage, die Sie im Allgemeinen am besten beschreibt.",
                "type": "choice",
                "required": True,
                "options": [{"value": i, "label": text} for i, text in enumerate(opts)],
            }
        )
    for title, opts in PDS_FOUR:
        n += 1
        label = title
        if n == 14:
            label = (
                "Wenn Sie über Ihre Antworten auf die vorherigen Fragen nachdenken, wie sehr "
                "führen diese Merkmale zu Problemen in wichtigen Bereichen Ihres Lebens "
                "(z.B. persönlich, familiär, sozial, schulisch, beruflich)?"
            )
        items.append(
            {
                "id": f"PDS{n:02d}",
                "section_id": "pds",
                "domain": "personality_icd11",
                "label": label,
                "type": "choice",
                "required": True,
                "options": [{"value": i, "label": text} for i, text in enumerate(opts)],
            }
        )
    return {
        "id": "pds_icd11",
        "version": "1.0.0",
        "title": "PDS-ICD-11 – Schweregrad Persönlichkeitsstörung (ICD-11)",
        "short_title": "PDS-ICD-11",
        "locale": "de-DE",
        "status": "active",
        "description": (
            "14 Items zur ICD-11-Persönlichkeitsfunktion. Items 1–10: 5-stufig (Punkte 2-1-0-1-2); "
            "Items 11–14: 4-stufig (0–3). Summe 0–32. Quelle: Bach et al., PDS-ICD-11 (deutsch)."
        ),
        "source_files": ["pds-icd-11-german.pdf"],
        "scoring": {
            "type": "pds_icd11_sum",
            "sum_score": {"min": 0, "max": 32},
        },
        "sections": [
            {
                "id": "pds",
                "title": "PDS-ICD-11",
                "description": "Bitte wählen Sie für jeden Bereich die Aussage, die Sie im Allgemeinen am besten beschreibt.",
            }
        ],
        "items": items,
    }


def _lpfs_json() -> dict:
    items = [
        {
            "id": f"LPFS{i:02d}",
            "section_id": "lpfs",
            "domain": "personality_functioning",
            "label": text,
            "type": "choice",
            "option_set": "lpfs_bf_4",
            "required": True,
        }
        for i, text in enumerate(LPFS_ITEMS, start=1)
    ]
    return {
        "id": "lpfs_bf",
        "version": "2.0.0",
        "title": "LPFS-BF 2.0 – Level of Personality Functioning Scale (Kurzform)",
        "short_title": "LPFS-BF",
        "locale": "de-DE",
        "status": "active",
        "description": (
            "12 Items, Skala 1–4. Summe Gesamt 12–48; Subskalen Selbst (Items 1–6) und "
            "Interpersonal (Items 7–12) je 6–24. Deutsche Adaptation 2021."
        ),
        "source_files": ["LPFS-BF-German-adapted-2021.pdf"],
        "scoring": {
            "type": "lpfs_bf_sum",
            "sum_score": {"min": 12, "max": 48},
        },
        "sections": [
            {
                "id": "lpfs",
                "title": "LPFS-BF 2.0",
                "description": "Bitte geben Sie an, inwieweit die Aussage zurzeit auf Sie zutrifft.",
            }
        ],
        "items": items,
    }


def main() -> None:
    for name, doc in [("pds_icd11.v1.json", _pds_json()), ("lpfs_bf.v1.json", _lpfs_json())]:
        text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
        path = ROOT / name
        path.write_text(text, encoding="utf-8")
        if SURVEY_WEB.is_dir():
            (SURVEY_WEB / name).write_text(text, encoding="utf-8")
        print("wrote", path.name, len(doc["items"]), "items")


if __name__ == "__main__":
    main()