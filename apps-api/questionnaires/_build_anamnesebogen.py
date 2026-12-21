"""Anamnesebogen.doc → anamnesebogen.v1.json (API und Survey-Web)."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTS = [
    Path(__file__).resolve().parent / "anamnesebogen.v1.json",
    ROOT / "apps-survey-web" / "public" / "questionnaires" / "anamnesebogen.v1.json",
]

YN = "yes_no"
STUETZEND = [
    (1, "sehr stützend"),
    (2, "ziemlich stützend"),
    (3, "ziemlich belastend"),
    (4, "sehr belastend"),
    (0, "weder noch"),
]
ZUFRIEDEN = [
    (1, "sehr zufrieden"),
    (2, "ziemlich zufrieden"),
    (3, "ziemlich unzufrieden"),
    (4, "sehr unzufrieden"),
]
GELD = [
    (1, "sehr gut"),
    (2, "ziemlich gut"),
    (3, "ziemlich schlecht"),
    (4, "sehr schlecht"),
]
RELIGION = [
    (1, "absolut zentral"),
    (2, "ziemlich wichtig"),
    (3, "hintergründig"),
    (4, "gar keine Rolle"),
]
ENTW = [(1, "normal"), (2, "verzögert"), (0, "weiß nicht")]
FAMSTAND = [(1, "ledig"), (2, "verheiratet"), (3, "geschieden")]


def text(item_id: str, section: str, label: str) -> dict:
    return {
        "id": item_id,
        "section_id": section,
        "domain": "anamnese",
        "label": label,
        "type": "text",
        "required": False,
    }


def number(item_id: str, section: str, label: str) -> dict:
    return {
        "id": item_id,
        "section_id": section,
        "domain": "anamnese",
        "label": label,
        "type": "number",
        "required": False,
    }


def yesno(item_id: str, section: str, label: str) -> dict:
    return {
        "id": item_id,
        "section_id": section,
        "domain": "anamnese",
        "label": label,
        "type": "choice",
        "option_set": YN,
        "required": False,
    }


def choice(item_id: str, section: str, label: str, options: list[tuple]) -> dict:
    return {
        "id": item_id,
        "section_id": section,
        "domain": "anamnese",
        "label": label,
        "type": "choice",
        "options": [{"value": value, "label": text_} for value, text_ in options],
        "required": False,
    }


def slots(section: str, prefix: str, count: int, fields: list[tuple[str, str]]) -> list[dict]:
    items: list[dict] = []
    for index in range(1, count + 1):
        for suffix, label in fields:
            items.append(text(f"{prefix}_R{index}_{suffix}", section, f"{label} ({index})"))
    return items


def parent(code: str, person: str) -> list[dict]:
    section = "familie"
    prefix = f"ANA_2_{code}"
    if person == "Vater":
        labels = {
            "alter_geburt": "Sein Alter bei Ihrer Geburt",
            "alter_jetzt": "Sein aktuelles Alter",
            "beruf_erl": "Sein erlernter Beruf",
            "beruf_aus": "Sein hauptsächlich ausgeübter Beruf",
            "bildung": "Seine Schul- und Hochschulbildung",
            "abschluss": "Welchen Abschluss hat er?",
            "rente": "Ist er berentet? Wenn ja, seit wann?",
            "rente_grund": "Grund der Berentung",
            "tod": "Evtl. verstorben? Wenn ja, wann?",
            "wesen": "Was für ein Mensch war Ihr Vater, als Sie Kind waren?",
            "geliebt": "Fühlten Sie sich von Ihrem Vater geliebt und akzeptiert?",
            "abgehalten": "Was hielt Ihren Vater davon ab, sich Ihnen als Kind mehr zu widmen?",
            "krank": "Welche Krankheiten, psychische oder soziale Probleme hatte er?",
            "gefuehl": "Wie drückte Ihr Vater Ihnen gegenüber Gefühle aus?",
            "beispiel": "Nennen Sie eine Beispielsituation.",
        }
    else:
        labels = {
            "alter_geburt": "Ihr Alter bei Ihrer Geburt",
            "alter_jetzt": "Ihr aktuelles Alter",
            "beruf_erl": "Ihr erlernter Beruf",
            "beruf_aus": "Ihr hauptsächlich ausgeübter Beruf",
            "bildung": "Ihre Schul- und Hochschulbildung",
            "abschluss": "Welchen Abschluss hat sie?",
            "rente": "Ist sie berentet? Wenn ja, seit wann?",
            "rente_grund": "Grund der Berentung",
            "tod": "Evtl. verstorben? Wenn ja, wann?",
            "wesen": "Was für ein Mensch war Ihre Mutter, als Sie Kind waren?",
            "geliebt": "Fühlten Sie sich von Ihrer Mutter geliebt und akzeptiert?",
            "abgehalten": "Was hielt Ihre Mutter davon ab, sich Ihnen als Kind mehr zu widmen?",
            "krank": "Welche Krankheiten, psychische oder soziale Probleme hatte sie?",
            "gefuehl": "Wie drückte Ihre Mutter Ihnen gegenüber Gefühle aus?",
            "beispiel": "Nennen Sie eine Beispielsituation.",
        }
    stem = f"{person}: "
    items = [
        number(f"{prefix}_ALTER_GEBURT", section, stem + labels["alter_geburt"]),
        number(f"{prefix}_ALTER_JETZT", section, stem + labels["alter_jetzt"]),
        text(f"{prefix}_BERUF_ERL", section, stem + labels["beruf_erl"]),
        text(f"{prefix}_BERUF_AUS", section, stem + labels["beruf_aus"]),
        text(f"{prefix}_BILDUNG", section, stem + labels["bildung"]),
        text(f"{prefix}_ABSCHLUSS", section, stem + labels["abschluss"]),
        text(f"{prefix}_RENTE", section, stem + labels["rente"]),
        text(f"{prefix}_RENTE_GRUND", section, stem + labels["rente_grund"]),
        text(f"{prefix}_TOD", section, stem + labels["tod"]),
    ]
    for index in range(1, 6):
        items.append(
            text(f"{prefix}_EIG{index}", section, f"{stem}{labels['wesen']} Eigenschaft {index}")
        )
    items.extend(
        [
            yesno(f"{prefix}_GELIEBT", section, stem + labels["geliebt"]),
            text(f"{prefix}_ABGEHALTEN", section, stem + labels["abgehalten"]),
            text(f"{prefix}_KRANK", section, stem + labels["krank"]),
            text(f"{prefix}_GEFUEHL", section, stem + labels["gefuehl"]),
            text(f"{prefix}_BEISPIEL", section, stem + labels["beispiel"]),
        ]
    )
    return items


def build() -> dict:
    items: list[dict] = []
    b = "beschwerden"
    f = "familie"
    k = "kindheit"
    s = "sexualitaet"
    ber = "beruf"
    e = "erleben"
    a = "aktuell"
    p = "partnerschaft"
    v = "veraenderungen"
    pos = "positiv"
    ab = "abschluss"

    items.extend(
        [
            text(
                "ANA_1_1",
                b,
                "Welche Beschwerden führten Sie zu uns? (Nennen Sie alles, worunter Sie leiden, so wie es Ihnen jetzt gerade einfällt, so vollständig wie möglich.)",
            ),
            text("ANA_1_1_HAUPT", b, "Die 3 Hauptbeschwerden"),
            text("ANA_1_2_1", b, "Wann begann Hauptbeschwerde 1 (Monat und Jahr)?"),
            text("ANA_1_2_2", b, "Wann begann Hauptbeschwerde 2 (Monat und Jahr)?"),
            text("ANA_1_2_3", b, "Wann begann Hauptbeschwerde 3 (Monat und Jahr)?"),
            text(
                "ANA_1_3",
                b,
                "Hatte sich vor dem Beginn dieser Beschwerden in Ihrem Leben etwas Bemerkenswertes geändert (im guten wie im schlechten Sinne)?",
            ),
            text(
                "ANA_1_4",
                b,
                "Oder gab es vor Beginn der Hauptbeschwerden eine anhaltende Belastung in Ihrem Leben?",
            ),
            text(
                "ANA_1_5",
                b,
                "Was war ausschlaggebend, dass Sie gerade jetzt den Entschluss zu einer Psychotherapie gefasst haben?",
            ),
            text(
                "ANA_1_6",
                b,
                "Sind Sie aktuell in sonstiger Behandlung (ärztlich, psychotherapeutisch, physiotherapeutisch, homöopathisch, …)? Wenn ja, bei wem? Bitte geben Sie Name und Adresse an.",
            ),
        ]
    )
    items.extend(
        slots(
            b,
            "ANA_1_7",
            5,
            [
                ("ZEIT", "Frühere ambulante Behandlung: Zeitraum (Monat/Jahr–Monat/Jahr)"),
                ("NAME", "Frühere ambulante Behandlung: Name, Ort"),
                ("SYMPT", "Frühere ambulante Behandlung: Symptome"),
            ],
        )
    )
    items.append(
        text(
            "ANA_1_8",
            b,
            "Weitere frühere Behandlungen (Einlegeblatt): Zeitraum, Name und Ort, Symptome",
        )
    )
    items.extend(
        [
            text(
                "ANA_1_9",
                b,
                "Trugen diese Erkrankungen zur Entstehung Ihrer jetzigen Krankheit bei? Wenn ja: welche und wie?",
            ),
            text(
                "ANA_1_10",
                b,
                "War eine dieser Erkrankungen zufälligerweise kurz vor oder während des Beginns Ihrer jetzigen Erkrankung? Wenn ja: welche?",
            ),
            choice(
                "ANA_2_1",
                f,
                "Ich war als Kind",
                [
                    (1, "erwünscht"),
                    (2, "unerwünscht"),
                    (3, "als andersgeschlechtliches Kind erwünscht"),
                    (0, "weiß nicht"),
                ],
            ),
            choice(
                "ANA_2_2_VERLAUF",
                f,
                "Schwangerschaft und Entbindung (als Sie geboren wurden) verliefen",
                [(1, "leicht"), (2, "schwer")],
            ),
            choice(
                "ANA_2_2_KOMPL",
                f,
                "Schwangerschaft und Entbindung verliefen",
                [(1, "ohne Komplikationen"), (2, "mit Komplikationen")],
            ),
        ]
    )
    items.extend(parent("V", "Vater"))
    items.extend(parent("M", "Mutter"))
    items.extend(
        slots(
            f,
            "ANA_2_4_GEF",
            3,
            [
                ("KIND", "Welche Gefühle hatten Sie als Kind am häufigsten?"),
                ("VATER", "Wie reagierte Ihr Vater darauf?"),
                ("MUTTER", "Wie reagierte Ihre Mutter darauf?"),
            ],
        )
    )
    items.extend(
        [
            text(
                "ANA_2_4_ELTERN",
                f,
                "Wie war die Beziehung Ihrer Eltern zueinander? Erinnern Sie sich z. B., dass sie sich oft stritten oder dass sie liebevoll miteinander umgingen?",
            ),
            choice(
                "ANA_2_4_BESTIMMTE",
                f,
                "Wer von beiden bestimmte eher, was getan wurde?",
                [(1, "Vater"), (2, "Mutter")],
            ),
            choice(
                "ANA_2_4_INNIGER",
                f,
                "Zu wem von beiden hatten Sie als Kind das innigere Verhältnis?",
                [(1, "Vater"), (2, "Mutter")],
            ),
            choice(
                "ANA_2_4_MILIEU",
                f,
                "Von welchem Milieu war Ihre Kindheit geprägt?",
                [
                    (1, "Arbeiterschaft"),
                    (2, "Angestellte / Beamtentum"),
                    (3, "Gehobene Gesellschaft"),
                    (4, "sonstiges"),
                ],
            ),
            text("ANA_2_4_MILIEU_SONST", f, "Sonstiges Milieu"),
            number("ANA_2_4_AUSZUG", f, "Wann sind Sie von zu Hause ausgezogen? (Ihr Lebensalter)"),
            text("ANA_2_4_ANLASS", f, "Was war der Anlass für den Auszug?"),
        ]
    )
    for index in range(1, 4):
        prefix = f"ANA_2_5_R{index}"
        items.append(
            choice(
                f"{prefix}_GESCHL",
                f,
                f"Geschwister {index}",
                [(1, "Bruder"), (2, "Schwester")],
            )
        )
        items.extend(
            [
                number(f"{prefix}_ALTER", f, f"Geschwister {index}: aktuelles Alter"),
                text(f"{prefix}_ABSTAND", f, f"Geschwister {index}: Altersabstand zu Ihnen (+/−)"),
                text(f"{prefix}_BILDUNG", f, f"Geschwister {index}: Bildungsstand, Abschluss"),
                text(f"{prefix}_BERUF", f, f"Geschwister {index}: Beruf"),
                choice(f"{prefix}_FAM", f, f"Geschwister {index}: Familienstand", FAMSTAND),
                text(f"{prefix}_KINDER", f, f"Geschwister {index}: eigene Kinder"),
                text(f"{prefix}_KRANK", f, f"Geschwister {index}: Krankheiten"),
            ]
        )
        for trait in range(1, 4):
            items.append(
                text(
                    f"{prefix}_EIG{trait}",
                    f,
                    f"Geschwister {index}: Eigenschaft in der Kindheit {trait}",
                )
            )
        items.extend(
            [
                text(f"{prefix}_FRUEHER", f, f"Geschwister {index}: frühere Beziehung zueinander"),
                text(f"{prefix}_HEUTE", f, f"Geschwister {index}: heutige Beziehung zueinander"),
            ]
        )
    items.append(
        text(
            "ANA_2_5_WEITER",
            f,
            "Weitere Geschwister (Einlegeblatt): Geschlecht, Alter, Abstand, Bildung, Beruf, Familienstand, Kinder, Krankheiten, Eigenschaften, Beziehung",
        )
    )
    for index in range(1, 3):
        prefix = f"ANA_2_6_R{index}"
        items.extend(
            [
                text(f"{prefix}_WER", f, f"Bezugsperson {index}: Wer war das?"),
                number(f"{prefix}_ALTER", f, f"Bezugsperson {index}: heutiges Alter"),
                text(f"{prefix}_VERW", f, f"Bezugsperson {index}: Verwandtschaftsgrad"),
                text(f"{prefix}_BERUF", f, f"Bezugsperson {index}: Beruf"),
                text(
                    f"{prefix}_AUFGABE",
                    f,
                    f"Bezugsperson {index}: Welche erzieherische Aufgabe hatte sie/er?",
                ),
            ]
        )
        for trait in range(1, 4):
            items.append(
                text(f"{prefix}_EIG{trait}", f, f"Bezugsperson {index}: Eigenschaft {trait}")
            )
        items.extend(
            [
                text(f"{prefix}_FRUEHER", f, f"Bezugsperson {index}: frühere Beziehung zueinander"),
                text(f"{prefix}_HEUTE", f, f"Bezugsperson {index}: heutige Beziehung zueinander"),
            ]
        )

    items.extend(
        [
            text("ANA_3_1_KIGA_KINDER", k, "Im Kindergarten: Rolle zu anderen Kindern"),
            text("ANA_3_1_KIGA_ERW", k, "Im Kindergarten: Rolle zur Kindergärtnerin"),
            text("ANA_3_1_SCHULE_KINDER", k, "Schulklasse: Rolle zu den Schulkameraden"),
            text("ANA_3_1_SCHULE_LEHRER", k, "Schulklasse: Rolle zum Lehrer"),
            text("ANA_3_1_SPIEL", k, "Spielkameraden"),
            text("ANA_3_1_FREUNDE", k, "Wie viele Freunde hatten Sie?"),
            text("ANA_3_1_HEUTE", k, "Welche Rolle nehmen Sie heute in Gruppen ein?"),
            yesno(
                "ANA_3_2_WOHNUNG",
                k,
                "Hatten die Eltern zum Zeitpunkt Ihrer Geburt eine eigene Wohnung?",
            ),
            yesno("ANA_3_2_ZUSAMMEN", k, "Lebten die Eltern zum Zeitpunkt Ihrer Geburt zusammen?"),
            text("ANA_3_2_HAUSHALT", k, "Wer lebte noch im Haushalt der Eltern?"),
            choice("ANA_3_3_SITZEN", k, "Entwicklung von Sitzen/Laufen", ENTW),
            choice("ANA_3_3_SPRACHE", k, "Sprachentwicklung", ENTW),
            choice("ANA_3_3_SAUBER", k, "Sauberkeitsentwicklung", ENTW),
            yesno("ANA_3_4_DAUMEN", k, "Traf in der Kindheit zu: Daumenlutschen"),
            yesno("ANA_3_4_NAEGEL", k, "Traf in der Kindheit zu: Nägelkauen"),
            yesno("ANA_3_4_SCHLAF", k, "Traf in der Kindheit zu: Schlafstörungen"),
            yesno("ANA_3_4_ANGST", k, "Traf in der Kindheit zu: ausgeprägte Ängste"),
            yesno("ANA_3_4_EINNAESSEN", k, "Traf in der Kindheit zu: erneutes Einnässen"),
            yesno("ANA_3_5_TRENNUNG", k, "Einschneidendes Erlebnis: Trennung der Eltern"),
            yesno(
                "ANA_3_5_TOD",
                k,
                "Einschneidendes Erlebnis: schwere Erkrankung bzw. Tod eines Familienangehörigen",
            ),
            yesno("ANA_3_5_KLINIK", k, "Einschneidendes Erlebnis: eigene Klinikaufenthalte"),
            yesno("ANA_3_5_UNFALL", k, "Einschneidendes Erlebnis: Unfälle"),
            text("ANA_3_5_ANDERE", k, "Andere einschneidende Erlebnisse in der Kindheit"),
            choice(
                "ANA_3_6_GROESSE",
                k,
                "Wie groß waren Sie im Vergleich zu Gleichaltrigen?",
                [(1, "normal"), (2, "kleiner"), (3, "größer")],
            ),
            yesno("ANA_3_6_KIND_DUENN", k, "Waren Sie als Kind sehr dünn?"),
            yesno("ANA_3_6_KIND_DICK", k, "Waren Sie als Kind sehr dick?"),
            yesno("ANA_3_6_KIND_KRAFT", k, "Waren Sie als Kind kraftvoll?"),
            yesno("ANA_3_6_KIND_SCHWACH", k, "Waren Sie als Kind schwächlich?"),
            yesno("ANA_3_6_HEUTE_DUENN", k, "Sind Sie heute sehr dünn?"),
            yesno("ANA_3_6_HEUTE_DICK", k, "Sind Sie heute sehr dick?"),
            yesno("ANA_3_6_HEUTE_KRAFT", k, "Sind Sie heute kraftvoll?"),
            yesno("ANA_3_6_HEUTE_SCHWACH", k, "Sind Sie heute schwächlich?"),
            text(
                "ANA_3_6_BESONDERHEIT",
                k,
                "Gab es eine körperliche Besonderheit, derentwegen Sie gehänselt wurden? Wenn ja, welche?",
            ),
            text("ANA_3_7_KIGA", k, "Wie ging es Ihnen am ersten Tag im Kindergarten?"),
            text("ANA_3_7_SCHULE", k, "Wie ging es Ihnen am ersten Tag in der Schule?"),
            yesno("ANA_3_8_DAUMEN", k, "Kinderangst oder Kinderproblem: langes Daumenlutschen"),
            yesno("ANA_3_8_NACHT", k, "Kinderangst oder Kinderproblem: Nachtangst"),
            yesno("ANA_3_8_BETT", k, "Kinderangst oder Kinderproblem: Bettnässen"),
            yesno("ANA_3_8_NAEGEL", k, "Kinderangst oder Kinderproblem: Nägelkauen"),
            yesno(
                "ANA_3_8_TIERE", k, "Kinderangst oder Kinderproblem: Angst vor bestimmten Tieren"
            ),
            text("ANA_3_8_TIERE_WELCHE", k, "Angst vor bestimmten Tieren: welche?"),
            yesno(
                "ANA_3_8_PHANTASIE",
                k,
                "Kinderangst oder Kinderproblem: Angst vor Phantasiegestalten",
            ),
            text("ANA_3_8_PHANTASIE_WELCHE", k, "Angst vor Phantasiegestalten: welche?"),
            yesno("ANA_3_8_STEHLEN", k, "Kinderangst oder Kinderproblem: Stehlen"),
            yesno("ANA_3_8_STOTTERN", k, "Kinderangst oder Kinderproblem: Stottern"),
            yesno("ANA_3_8_ALP", k, "Kinderangst oder Kinderproblem: häufige Alpträume"),
            yesno("ANA_3_8_WANDERN", k, "Kinderangst oder Kinderproblem: Schlafwandeln"),
            text("ANA_3_8_SONST", k, "Sonstige Kinderängste oder Kinderprobleme"),
        ]
    )
    items.extend(
        slots(
            k,
            "ANA_3_9",
            4,
            [
                ("EREIGNIS", "Belastendes Ereignis in Kindheit oder Jugend"),
                ("ALTER", "Ihr damaliges Alter"),
                ("AUSWIRKUNG", "Konkrete Auswirkung"),
                ("GEFUEHL", "Ihr Gefühl"),
            ],
        )
    )

    items.extend(
        [
            text("ANA_4_1", s, "Wie wurde in Ihrer Familie mit dem Nacktsein umgegangen?"),
            number(
                "ANA_4_2_PUBERTAET",
                s,
                "In welchem Alter kam es bei Ihnen zu ersten Anzeichen der Pubertät (Stimmbruch, Schambehaarung, Brustwarzenveränderung, Brustveränderung)?",
            ),
            number(
                "ANA_4_2_REGEL",
                s,
                "Zum Zeitpunkt der ersten Regelblutung bzw. des ersten Samenergusses waren Sie wie viele Jahre alt?",
            ),
            text("ANA_4_2_REAKTION", s, "Wie reagierten Sie gefühlsmäßig auf diese Ereignisse?"),
        ]
    )
    for suffix, label in [
        ("ELTERN", "im Elternhaus"),
        ("FREUNDE", "durch Freunde"),
        ("SCHULE", "durch die Schule"),
        ("BUECHER", "durch Bücher"),
        ("ZEITSCHRIFT", "durch Zeitschriften"),
        ("FILME", "durch Spielfilme"),
        ("PORNO", "durch pornographische Filme"),
        ("GAR_NICHT", "gar nicht"),
    ]:
        items.append(yesno(f"ANA_4_3_{suffix}", s, f"Die sexuelle Aufklärung erfolgte {label}"))
    items.extend(
        [
            choice(
                "ANA_4_4",
                s,
                "Wie war Ihre Erfahrung mit Selbstbefriedigung?",
                [(1, "gut"), (2, "unangenehm"), (3, "gar nicht"), (4, "sonstiges")],
            ),
            text("ANA_4_4_SONST", s, "Erfahrung mit Selbstbefriedigung: sonstiges"),
            yesno(
                "ANA_4_5",
                s,
                "Gab es irgendwann traumatische, beängstigende Erlebnisse, die für Ihr weiteres Sexualleben bestimmend wurden?",
            ),
            text("ANA_4_6", s, "Wie würden Sie Ihre ersten sexuellen Erfahrungen beschreiben?"),
            text("ANA_4_7", s, "Wie empfinden Sie Ihre aktuelle Sexualität?"),
            yesno(
                "ANA_4_8_SCHULD",
                s,
                "War Ihr Sexualleben selbst zu den besten Zeiten beeinträchtigt: durch Schuldgefühle?",
            ),
            yesno(
                "ANA_4_8_ANGST",
                s,
                "War Ihr Sexualleben selbst zu den besten Zeiten beeinträchtigt: durch Angst?",
            ),
            yesno(
                "ANA_4_8_FUNKTION",
                s,
                "War Ihr Sexualleben selbst zu den besten Zeiten beeinträchtigt: durch eine Störung der sexuellen Funktion?",
            ),
            text("ANA_4_8_FUNKTION_ART", s, "Störung der sexuellen Funktion: welche Art?"),
            yesno(
                "ANA_4_8_GENUSS",
                s,
                "War Ihr Sexualleben selbst zu den besten Zeiten beeinträchtigt: durch verminderte Genussfähigkeit?",
            ),
            text("ANA_4_8_SONST", s, "Sonstige Beeinträchtigung des Sexuallebens"),
            number("ANA_4_9_GEBURTEN", s, "Für Frauen: Zahl der Geburten"),
            number("ANA_4_9_FEHL", s, "Für Frauen: Zahl der Fehl- und Todgeburten"),
            number("ANA_4_9_ABBRUCH", s, "Für Frauen: Zahl der Schwangerschaftsabbrüche"),
            yesno(
                "ANA_4_10",
                s,
                "Trugen sexuelle Probleme zur Entstehung Ihrer jetzigen Erkrankung eventuell bei?",
            ),
        ]
    )

    items.extend(
        [
            number("ANA_5_1_JAHR", ber, "Einschulung im Jahr"),
            number("ANA_5_1_ALTER", ber, "Einschulung im Alter von (Jahren)"),
            text("ANA_5_1_GERN", ber, "Wie gern gingen Sie zur Schule?"),
            text("ANA_5_1_GERN_FACH", ber, "Was lernten Sie gern?"),
            text("ANA_5_1_SCHWER", ber, "Was fiel Ihnen besonders schwer?"),
            text("ANA_5_1_NOTEN_ANFANG", ber, "Wie waren Ihre Schulnoten anfangs?"),
            text("ANA_5_1_NOTEN_SPAETER", ber, "Wie waren Ihre Schulnoten später?"),
            text("ANA_5_1_WUNSCH_KIND", ber, "Berufswunsch als Kind"),
            text("ANA_5_1_WUNSCH_ABSCHLUSS", ber, "Berufswunsch bei Schulabschluss"),
            number("ANA_5_1_ABSCHLUSS_JAHR", ber, "Schulabschluss im Jahr"),
            text("ANA_5_1_ABSCHLUSS_ART", ber, "Art des Schulabschlusses"),
            text("ANA_5_1_ABSCHLUSS_NOTE", ber, "Note des Abschlusses"),
            choice(
                "ANA_5_1_HALTUNG",
                ber,
                "Was trifft auf Sie am ehesten zu?",
                [
                    (1, "lernunwillig"),
                    (2, "uninteressiert"),
                    (3, "lernfreudig"),
                    (4, "lernbegierig"),
                ],
            ),
            text(
                "ANA_5_2_VATER_ERWARTUNG", ber, "Welche Leistungen erwartete Ihr Vater von Ihnen?"
            ),
            text("ANA_5_2_VATER_ERFOLG", ber, "Auf meine Erfolge reagierte er"),
            text("ANA_5_2_VATER_MISSERFOLG", ber, "Auf meine Misserfolge reagierte er"),
            text(
                "ANA_5_2_MUTTER_ERWARTUNG",
                ber,
                "Welche Leistungen erwartete Ihre Mutter von Ihnen?",
            ),
            text("ANA_5_2_MUTTER_ERFOLG", ber, "Auf meine Erfolge reagierte sie"),
            text("ANA_5_2_MUTTER_MISSERFOLG", ber, "Auf meine Misserfolge reagierte sie"),
            choice(
                "ANA_5_2_WICHTIGER",
                ber,
                "Wem von beiden waren Ihre Leistungen wichtiger?",
                [(1, "Mutter"), (2, "Vater")],
            ),
            choice(
                "ANA_5_2_AEHNLICH",
                ber,
                "Wem von beiden sind Sie in dieser Hinsicht heute ähnlicher?",
                [(1, "Mutter"), (2, "Vater")],
            ),
            text(
                "ANA_5_3_SITUATION", ber, "Beschreiben Sie kurz Ihre aktuelle berufliche Situation."
            ),
            number(
                "ANA_5_3_WECHSEL",
                ber,
                "Wie oft haben Sie in den letzten fünf Jahren die Arbeitsstelle gewechselt?",
            ),
            text("ANA_5_3_WECHSEL_WEIL", ber, "Arbeitsstellenwechsel, weil"),
            yesno(
                "ANA_5_3_BERUFSTAETIG",
                ber,
                "Waren Sie im letzten Jahr vor Ihrer Erkrankung berufstätig?",
            ),
            text("ANA_5_3_BERUF", ber, "Welchen Beruf üben Sie aus?"),
            text("ANA_5_3_BRANCHE", ber, "Welcher Branche gehört Ihr Betrieb an?"),
            text("ANA_5_3_POSITION", ber, "Welche Position haben Sie in diesem Betrieb?"),
            text("ANA_5_3_VORGESETZTER", ber, "Beschreiben Sie Ihren zuständigen Vorgesetzten."),
            text("ANA_5_3_BEZIEHUNG", ber, "Welche Beziehung haben Sie zueinander?"),
            text("ANA_5_3_BEISPIEL", ber, "Nennen Sie eine typische Beispielsituation."),
            text(
                "ANA_5_3_KONFLIKT",
                ber,
                "Gibt es Probleme oder Konflikte mit Ihrem Vorgesetzten? Wenn ja, welche?",
            ),
            text("ANA_5_3_BELASTUNG", ber, "Wie belastend sind diese Probleme für Sie?"),
            yesno(
                "ANA_5_3_BEITRAG",
                ber,
                "Trugen diese Probleme zur Entstehung Ihrer jetzigen Krankheit eventuell bei?",
            ),
            choice(
                "ANA_5_3_SKALA",
                ber,
                "Die Beziehung zum Vorgesetzten ist im Moment überwiegend",
                STUETZEND,
            ),
            text(
                "ANA_5_3_STATTDESSEN",
                ber,
                "Wenn weder noch: stattdessen ist die Beziehung zum Vorgesetzten",
            ),
            text(
                "ANA_5_4_KOLLEGEN",
                ber,
                "Beschreiben Sie kurz Ihre wichtigsten gleichrangigen Arbeitskollegen.",
            ),
            text(
                "ANA_5_4_BEZIEHUNG", ber, "Wie ist Ihre Beziehung zu den gleichrangigen Kollegen?"
            ),
            yesno("ANA_5_4_PROBLEM", ber, "Haben Sie ein Problem mit gleichrangigen Kollegen?"),
            text("ANA_5_4_WELCHES", ber, "Wenn ja, welches Problem?"),
            text("ANA_5_4_BELASTUNG", ber, "Wie belastend sind diese Probleme für Sie?"),
            yesno(
                "ANA_5_4_BEITRAG",
                ber,
                "Trugen diese Probleme zur Entstehung Ihrer jetzigen Krankheit eventuell bei?",
            ),
            choice(
                "ANA_5_4_SKALA",
                ber,
                "Die Beziehung zu gleichgestellten Kollegen ist zurzeit überwiegend",
                STUETZEND,
            ),
            text(
                "ANA_5_4_STATTDESSEN",
                ber,
                "Wenn weder noch: stattdessen ist die Beziehung zu den Kollegen",
            ),
            yesno("ANA_5_5_UNTER", ber, "Haben Sie untergeordnete Kollegen?"),
            text("ANA_5_5_BESCHREIBUNG", ber, "Wenn ja, beschreiben Sie diese."),
            text("ANA_5_5_BEZIEHUNG", ber, "Wie ist Ihre Beziehung zueinander?"),
            text("ANA_5_5_BEISPIEL", ber, "Nennen Sie eine typische Beispielsituation."),
            text(
                "ANA_5_5_KONFLIKT",
                ber,
                "Gibt es Probleme oder Konflikte mit untergeordneten Kollegen? Wenn ja, welche?",
            ),
            text("ANA_5_5_BELASTUNG", ber, "Wie belastend sind diese Probleme für Sie?"),
            yesno(
                "ANA_5_5_BEITRAG",
                ber,
                "Trugen diese Probleme zur Entstehung Ihrer jetzigen Krankheit eventuell bei?",
            ),
            choice(
                "ANA_5_5_SKALA",
                ber,
                "Die Beziehung zu den untergeordneten Kollegen ist im Moment überwiegend",
                STUETZEND,
            ),
            text(
                "ANA_5_5_STATTDESSEN",
                ber,
                "Wenn weder noch: stattdessen ist die Beziehung zu den untergeordneten Kollegen",
            ),
            text(
                "ANA_5_6_PROBLEM",
                ber,
                "Gibt es ein großes berufliches Problem, das bisher noch nicht angesprochen wurde? Wenn ja, welches?",
            ),
            text("ANA_5_6_BELASTUNG", ber, "Wie belastend ist dieses Problem für Sie?"),
            yesno(
                "ANA_5_6_BEITRAG",
                ber,
                "Trug dieses Problem zur Entstehung Ihrer jetzigen Krankheit eventuell bei?",
            ),
            choice(
                "ANA_5_7",
                ber,
                "Empfinden Sie Ihre berufliche Tätigkeit nach all dem Besprochenen insgesamt eher",
                [(1, "stützend"), (2, "belastend")],
            ),
        ]
    )
    items.extend(
        slots(
            ber,
            "ANA_5_8",
            4,
            [
                ("VONBIS", "Ausbildung: von–bis"),
                ("ART", "Art der Ausbildung"),
                ("ABSCHLUSS", "Abschluss als"),
                ("NOTE", "Note"),
            ],
        )
    )
    items.extend(
        slots(
            ber,
            "ANA_5_9",
            4,
            [
                ("VONBIS", "Bisherige Tätigkeit: von–bis"),
                ("ART", "Art der Tätigkeit"),
            ],
        )
    )

    items.extend(
        slots(
            e,
            "ANA_6_1",
            4,
            [
                ("EREIGNIS", "Belastendes Ereignis im Erwachsenenalter"),
                ("ALTER", "Ihr damaliges Alter"),
                ("AUSWIRKUNG", "Konkrete Auswirkung"),
                ("GEFUEHL", "Ihr Gefühl"),
            ],
        )
    )
    items.extend(
        [
            yesno(
                "ANA_6_1_BEITRAG",
                e,
                "Trug dieses Problem zur Entstehung Ihrer jetzigen Krankheit eventuell bei?",
            ),
            text("ANA_6_1_WELCHES", e, "Wenn ja, welches?"),
        ]
    )
    life_events = [
        ("TOD_PARTNER", "Tod des Ehepartners"),
        ("SCHEIDUNG", "Scheidung"),
        ("TRENNUNG", "Trennung vom Partner"),
        ("TOD_FAMILIE", "Tod eines Familienangehörigen"),
        ("KRANKHEIT", "Erhebliche eigene Krankheit"),
        ("ARBEIT_VERLUST", "Verlust des Arbeitsplatzes"),
        ("VERSOEHNUNG", "Versöhnung mit dem Partner nach erheblicher Krise"),
        ("BERENTUNG", "Berentung"),
        ("KRANK_FAMILIE", "Erhebliche Erkrankung eines Familienangehörigen"),
        ("SCHWANGERSCHAFT", "Schwangerschaft"),
        ("SEXUELL", "Sexuelle Schwierigkeiten"),
        ("ZUWACHS", "Familienzuwachs"),
        ("BERUFSWECHSEL", "Berufswechsel"),
        ("EINKOMMEN", "Erhebliche Einkommensänderung"),
        ("KREDIT", "Große Kreditaufnahme"),
        ("TOD_FREUND", "Tod eines guten Freundes"),
        ("GESCHAEFT", "Geschäftliche Veränderung"),
        ("KINDER_AUSZUG", "Ihre Kinder ziehen aus"),
        ("AERGER_PARTNERFAM", "Ärger mit der Familie Ihres Partners"),
        ("ERFOLG", "Großer persönlicher Erfolg"),
        ("PARTNER_BERUF", "Anfang oder Ende der Berufstätigkeit des Partners"),
        ("WOHNUNG", "Wohnungswechsel"),
        ("ARBEITSSTELLE", "Arbeitsstellenwechsel"),
        ("AUSBILDUNG_BEGINN", "Beginn einer Schul- oder Berufsausbildung oder Umschulung"),
        ("AUSBILDUNG_ENDE", "Abschluss einer dieser Ausbildungen"),
        ("AUSBILDUNG_ABBRUCH", "Abbruch oder Scheitern einer Ausbildung"),
    ]
    for code, label in life_events:
        items.append(yesno(f"ANA_6_2_{code}", e, f"Fand dieses Lebensereignis statt: {label}"))
        items.append(text(f"ANA_6_2_{code}_JAHR", e, f"{label}: Jahreszahl oder Jahreszahlen"))
    items.extend(
        [
            yesno(
                "ANA_6_2_BEITRAG",
                e,
                "Trug dieses Problem zur Entstehung Ihrer jetzigen Krankheit eventuell bei?",
            ),
            text("ANA_6_2_WELCHES", e, "Wenn ja, welches?"),
            yesno(
                "ANA_6_2_ZUFALL",
                e,
                "War eines dieser Ereignisse, obwohl Sie keinen Zusammenhang sehen, zufällig kurz vor oder während des Beginns Ihrer jetzigen Erkrankung?",
            ),
            text("ANA_6_2_ZUFALL_WELCHES", e, "Wenn ja, welches?"),
            yesno(
                "ANA_6_2_SUIZID",
                e,
                "Hatten Sie während obiger Erkrankung Selbstmordgedanken oder -versuche?",
            ),
            text("ANA_6_2_SUIZID_WANN", e, "Wenn ja, wann?"),
        ]
    )

    for index in range(1, 7):
        items.append(
            text(f"ANA_7_1_P{index}", a, f"Ich lebe mit folgender Person zusammen ({index})")
        )
    for index in range(1, 5):
        items.append(text(f"ANA_7_1_H{index}", a, f"Außerdem gehören zum Haushalt noch ({index})"))
    for suffix, label in [
        ("GEHALT", "Gehalt"),
        ("LOHN", "Lohn"),
        ("ALG", "Arbeitslosengeld"),
        ("ALHI", "Arbeitslosenhilfe"),
        ("EU_RENTE", "Erwerbsunfähigkeitsrente"),
        ("SOZIAL", "Sozialhilfe"),
        ("KEIN", "kein eigenes Einkommen"),
    ]:
        items.append(yesno(f"ANA_7_2_{suffix}", a, f"Ich beziehe zur Zeit: {label}"))
    items.append(text("ANA_7_2_SONST", a, "Ich lebe von"))
    items.extend(
        [
            yesno("ANA_7_3", a, "Haben Sie derzeit Probleme mit Schulden?"),
            choice(
                "ANA_7_4",
                a,
                "Wie wohnen Sie?",
                [
                    (1, "zur Miete"),
                    (2, "in einer Eigentumswohnung oder einem eigenen Haus"),
                    (3, "nur in einem Zimmer zur Untermiete oder in einer WG"),
                    (4, "noch oder wieder bei meinen Eltern"),
                    (5, "sonstiges"),
                ],
            ),
            text("ANA_7_4_SONST", a, "Wohnsituation: sonstiges"),
            text("ANA_7_5", a, "Seit wann sind Sie krankgeschrieben?"),
            yesno("ANA_7_6", a, "Sind Sie arbeitsunfähig?"),
            text("ANA_7_6_SEIT", a, "Arbeitsunfähig seit"),
            yesno("ANA_7_7", a, "Haben Sie einen Rentenantrag gestellt?"),
            choice("ANA_7_8", a, "Wie kommen Sie mit Ihrem Geld aus?", GELD),
            choice("ANA_7_9", a, "Wie zufrieden sind Sie mit Ihrer Wohnsituation?", ZUFRIEDEN),
            choice(
                "ANA_8_1",
                p,
                "Ihr derzeitiger Familienstand",
                [
                    (1, "ledig"),
                    (2, "verheiratet"),
                    (3, "geschieden"),
                    (4, "verwitwet"),
                    (5, "mit Partner oder Partnerin zusammen lebend"),
                ],
            ),
            text("ANA_8_1_SEIT", p, "Familienstand seit"),
        ]
    )
    for index in range(1, 5):
        prefix = f"ANA_8_2_R{index}"
        items.extend(
            [
                choice(
                    f"{prefix}_ART",
                    p,
                    f"Feste Partnerschaft oder Ehe {index}",
                    [(1, "Partnerschaft"), (2, "Ehe")],
                ),
                text(f"{prefix}_VONBIS", p, f"Partnerschaft oder Ehe {index}: von–bis"),
                text(f"{prefix}_GRUND", p, f"Partnerschaft oder Ehe {index}: Trennungsgrund"),
            ]
        )
    items.extend(
        [
            yesno("ANA_8_2_WEITERE", p, "Gab es darüber hinaus weitere feste Partnerschaften?"),
            yesno(
                "ANA_8_2_KURZ",
                p,
                "Gab es darüber hinaus weitere kurze partnerschaftliche Kontakte?",
            ),
            number("ANA_8_2_KURZ_N", p, "Wenn ja, wie viele kurze partnerschaftliche Kontakte?"),
            text(
                "ANA_8_3_BESCHREIBUNG",
                p,
                "Beschreiben Sie Ihren jetzigen Lebenspartner oder Ihre Lebenspartnerin.",
            ),
            number("ANA_8_3_ALTER", p, "Alter des Partners oder der Partnerin"),
            text("ANA_8_3_ABSTAND", p, "Altersunterschied zu Ihnen"),
            text("ANA_8_3_BERUF_ERL", p, "Erlernter Beruf"),
            text("ANA_8_3_BERUF_AUS", p, "Zuletzt ausgeübter Beruf"),
            text("ANA_8_3_BILDUNG", p, "Schul- und Hochschulbildung"),
            choice(
                "ANA_8_3_VERGLEICH",
                p,
                "Wie ist sein oder ihr Bildungsstand bzw. die berufliche Qualifikation im Vergleich zu der Ihren?",
                [(1, "niedriger"), (2, "gleich"), (3, "höher")],
            ),
            yesno("ANA_8_3_BERUFSTAETIG", p, "Ist er oder sie zurzeit berufstätig?"),
            text("ANA_8_3_WARUM_NICHT", p, "Wenn nein, warum nicht?"),
            yesno("ANA_8_3_LIEBER", p, "Wäre er oder sie lieber berufstätig?"),
            text(
                "ANA_8_3_PSYCH",
                p,
                "Hat Ihr Partner oder Ihre Partnerin soziale oder psychische Probleme? Welche?",
            ),
            text("ANA_8_3_GESUND", p, "Hat er oder sie gesundheitliche Probleme? Wenn ja, welche?"),
            yesno(
                "ANA_8_3_BEITRAG_GESUND",
                p,
                "Trugen diese Probleme eventuell zur Entstehung Ihrer jetzigen Krankheit bei?",
            ),
            choice(
                "ANA_8_3_ZUFRIEDEN", p, "Wie zufrieden sind Sie mit Ihrer Partnerschaft?", ZUFRIEDEN
            ),
            choice(
                "ANA_8_3_STUETZEND", p, "Wie unterstützend empfinden Sie Ihre Beziehung?", STUETZEND
            ),
            text(
                "ANA_8_3_PROBLEM",
                p,
                "Gibt es in Ihrer Partnerschaft ein großes Problem? Wenn ja, welches?",
            ),
            yesno(
                "ANA_8_3_BEITRAG_PROBLEM",
                p,
                "Trug dieses Problem eventuell zur Entstehung Ihrer jetzigen Krankheit bei?",
            ),
            text("ANA_8_3_AENDERUNG", p, "Wollen Sie, dass sich etwas ändert? Wenn ja, was?"),
        ]
    )
    for index in range(1, 11):
        items.append(
            text(
                f"ANA_8_4_P{index}",
                p,
                f"Wen zählen Sie zu Ihrer Familie (einschließlich Herkunftsfamilie)? Person {index}",
            )
        )
    items.extend(
        [
            text(
                "ANA_8_4_ZENTRUM",
                p,
                "Welche dieser Personen ist am ehesten das Zentrum der Familie?",
            ),
            text("ANA_8_4_WARUM", p, "Was macht sie oder ihn dazu?"),
            text(
                "ANA_8_4_KONFLIKT_NR",
                p,
                "Mit welchen dieser Personen haben Sie Probleme oder Konflikte? Nummer",
            ),
            text("ANA_8_4_KONFLIKT", p, "Was für Konflikte sind das?"),
            yesno(
                "ANA_8_4_BEITRAG",
                p,
                "Haben diese Schwierigkeiten eventuell zu Ihrer jetzigen Erkrankung beigetragen?",
            ),
            yesno("ANA_8_5", p, "Haben Sie eigene Kinder?"),
            text("ANA_8_5_WARUM_NICHT", p, "Wenn nein, warum nicht?"),
        ]
    )
    for index in range(1, 4):
        prefix = f"ANA_8_5_R{index}"
        items.append(
            choice(f"{prefix}_GESCHL", p, f"Eigenes Kind {index}", [(1, "Junge"), (2, "Mädchen")])
        )
        items.extend(
            [
                text(f"{prefix}_NAME", p, f"Eigenes Kind {index}: Name"),
                text(f"{prefix}_GEBURT", p, f"Eigenes Kind {index}: Geburtsdatum"),
                number(f"{prefix}_ALTER", p, f"Eigenes Kind {index}: Ihr Alter damals"),
                text(f"{prefix}_TAETIGKEIT", p, f"Eigenes Kind {index}: Tätigkeit"),
                choice(
                    f"{prefix}_WOHN",
                    p,
                    f"Eigenes Kind {index}: Wohnsituation",
                    [(1, "zu Hause"), (2, "ausgezogen")],
                ),
                choice(f"{prefix}_FAM", p, f"Eigenes Kind {index}: Familienstand", FAMSTAND),
                text(f"{prefix}_ENKEL", p, f"Eigenes Kind {index}: eigene Kinder (Enkel)"),
                text(
                    f"{prefix}_KRANK", p, f"Eigenes Kind {index}: Krankheiten (evtl. Todesursache)"
                ),
            ]
        )
        for trait in range(1, 4):
            items.append(
                text(f"{prefix}_EIG{trait}", p, f"Eigenes Kind {index}: Eigenschaft {trait}")
            )
        items.extend(
            [
                text(f"{prefix}_BEZIEHUNG", p, f"Eigenes Kind {index}: Beziehung zueinander"),
                text(
                    f"{prefix}_PROBLEM",
                    p,
                    f"Eigenes Kind {index}: Wenn Sie ein Problem miteinander haben, welches ist das?",
                ),
                yesno(
                    f"{prefix}_BEITRAG",
                    p,
                    f"Eigenes Kind {index}: Hat dieses Problem zu Ihrer Erkrankung eventuell beigetragen?",
                ),
            ]
        )
    items.append(
        text(
            "ANA_8_6",
            p,
            "Gibt es ein großes Problem in Ihrer Familie, das bisher noch nicht angesprochen wurde? Wenn ja, welches?",
        )
    )
    items.extend(
        [
            text(
                "ANA_9_1",
                v,
                "Welche größeren Veränderungen (im guten wie im schlechten Sinne) traten in den letzten zwei Jahren vor Beginn Ihrer jetzigen Erkrankung auf?",
            ),
            text("ANA_9_2", v, "Wie reagierten Sie gefühlsmäßig auf diese Veränderungen?"),
            text(
                "ANA_9_3",
                v,
                "Welche konkreten Auswirkungen hatten diese Veränderungen auf Ihr Leben?",
            ),
            text(
                "ANA_10_1",
                pos,
                "Was gibt Ihnen in der jetzigen Situation Halt, Freude und Sicherheit?",
            ),
            text(
                "ANA_10_2",
                pos,
                "Welche Bereiche in Ihrem Leben werden von der Krankheit, dem Krankheitsauslöser oder den Problemen nicht berührt?",
            ),
            text(
                "ANA_10_3",
                pos,
                "Welche Fähigkeiten stehen Ihnen trotz der Erkrankung weiterhin zur Verfügung?",
            ),
            text("ANA_10_4_SPORT", pos, "Welche Sportarten trieben Sie vor Ihrer Erkrankung?"),
            number("ANA_10_4_WOCHE", pos, "Wie oft pro Woche?"),
            number("ANA_10_4_STUNDEN", pos, "Wie viele Stunden pro Tag?"),
            text(
                "ANA_10_5",
                pos,
                "Welche Hobbys, Liebhabereien und Freizeitbeschäftigungen hatten oder haben Sie?",
            ),
            text(
                "ANA_10_6",
                pos,
                "Sind Sie darüber hinaus einem Ihnen sehr wichtigen Engagement aktiv nachgegangen? Wenn ja, welchem?",
            ),
            choice(
                "ANA_10_7",
                pos,
                "Welche Rolle spielt Religion oder Spiritualität in Ihrem Leben?",
                RELIGION,
            ),
            yesno("ANA_10_7_GEMEINDE", pos, "Gehören Sie einer Religionsgemeinschaft an?"),
            text("ANA_10_7_WELCHE", pos, "Wenn ja, welcher?"),
            yesno(
                "ANA_10_8", pos, "Helfen Ihnen die hier angesprochenen Unterstützungsmöglichkeiten?"
            ),
            text(
                "ANA_10_9",
                pos,
                "Am meisten hilft mir, gibt mir Kraft oder lenkt mich von meinen Problemen ab",
            ),
            yesno("ANA_10_10", pos, "Haben Sie enge Freunde?"),
            yesno("ANA_10_11", pos, "Können Sie mit Ihren Freunden über Ihre Probleme reden?"),
            text("ANA_10_12_HAEUFIG", pos, "Wie häufig ist der Kontakt zu Ihren Freunden?"),
            choice(
                "ANA_10_12",
                pos,
                "Wie zufrieden sind Sie mit der Unterstützung Ihrer Bekannten und Freunde?",
                ZUFRIEDEN,
            ),
            text("ANA_11_1", ab, "Mein Hauptproblem"),
            text("ANA_11_2", ab, "Mein 2. Problem"),
            text("ANA_11_3", ab, "Mein 3. Problem"),
        ]
    )

    ids = [item["id"] for item in items]
    if len(ids) != len(set(ids)):
        raise SystemExit("doppelte Item-IDs")

    return {
        "id": "anamnesebogen",
        "version": "1.0.0",
        "title": "Anamnesebogen",
        "short_title": "Anamnese",
        "locale": "de-DE",
        "status": "draft",
        "description": (
            "Anamnesebogen. "
            "Leer gebliebene Stellen gelten als vergessen, mit ?! gekennzeichnete Stellen als bewusst ausgelassen. "
            "Weitere Behandlungen und weitere Geschwister stehen als Einlegeblatt-Freitext. "
            "Abschnitt Sexualität nur soweit angeben, wie gewollt. "
            "Tabellen sind als feste Zeilen abgebildet. "
            "Die im Word-Bogen doppelt stehende Zeile «Tod des Ehepartners» ist einmal enthalten."
        ),
        "sections": [
            {"id": "beschwerden", "title": "1. Angaben zu den Beschwerden"},
            {"id": "familie", "title": "2. Ursprungsfamilie"},
            {"id": "kindheit", "title": "3. Kindheit und Entwicklung"},
            {"id": "sexualitaet", "title": "4. Sexualität"},
            {"id": "beruf", "title": "5. Schule und Beruf"},
            {"id": "erleben", "title": "6. Belastende Erlebnisse im Erwachsenenalter"},
            {"id": "aktuell", "title": "7. Aktuelle Situation"},
            {"id": "partnerschaft", "title": "8. Familie und Partnerschaft"},
            {"id": "veraenderungen", "title": "9. Allgemeine Veränderungen"},
            {"id": "positiv", "title": "10. Positives im Leben / Unterstützung"},
            {"id": "abschluss", "title": "11. Abschluss"},
        ],
        "items": items,
    }


def main() -> None:
    payload = build()
    raw = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    for path in OUTS:
        path.write_text(raw, encoding="utf-8")
        print(f"{path} ({len(payload['items'])} items)")


if __name__ == "__main__":
    main()
