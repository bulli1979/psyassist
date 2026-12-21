"""Screening-Bericht im klinischen gi-ps-Layout (Frage · Antwort · Kategorie).

Massgeblich ist der Klinik-Report (gi-ps Screening). Die Keys folgen dem
aktuellen Screening-Fragebogen (c01xx in Definitionsreihenfolge).

Darstellung: Abschnitte bis Trauma, Kategorie horizontal klein,
Fragen umbrochen (lesbar). Vorerkrankungen bewusst ausgelassen.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from reportlab.lib.colors import Color
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Paragraph, Spacer

from gi_ps.render.blocks import body_style
from gi_ps.render.report_doc import GiPsReportDoc
from gi_ps.render.theme import FONT, FONT_BOLD, INK, MUTED, xml

# Klinik-PDF-Reihenfolge bis Trauma. Keys = gi_ps c01xx aus screening.v1.json 1.3.0.
_SECTIONS: list[dict[str, Any]] = [
    {
        "label": "Abhängigkeit",
        "rows": [
            ("c0109", "Trinken Sie Alkohol?", {1: "Ja", 0: "Nein"}, "ja"),
            (
                "c0131",
                "Nutzen Sie hin und wieder eine der folgenden Substanzen: Cannabis, Ecstasy, Kokain, GHB/GBL, Amphetamine, Ketamin, Crystal, LSD, 2CB?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
            (
                "c0114",
                "Rauchen Sie (einschließlich E-Zigaretten)?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
            (
                "c0132",
                "Haben Sie in den letzten 12 Monaten das Gefühl gehabt, ein bestimmtes Verhalten geradezu suchtartig auszuführen oder ist Ihnen gesagt worden, dass Sie süchtig nach diesem Verhalten seien?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
        ],
    },
    {
        "label": "Essstörung",
        "rows": [
            (
                "c0100",
                "Haben Sie öfter das Gefühl, dass Sie nicht kontrollieren können, wie viel und was Sie essen?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
            (
                "c0101",
                "Kreisen Ihre Gedanken oft um das Essen und haben Sie ständig Angst, Gewicht zuzunehmen?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
            (
                "c0102",
                "Essen Sie regelmäßig und ausgewogen (auch Obst und Gemüse, wenig Fastfood)?",
                {1: "Ja", 0: "Nein"},
                "nein",
            ),
        ],
    },
    {
        "label": "Medien",
        "rows": [
            (
                "c0135",
                "Haben Sie den Eindruck, dass Ihre Nutzung von Smartphone, Internet oder sozialen Medien zu viel Raum in Ihrem Alltag einnimmt und andere Lebensbereiche (z.B. Schlaf, Arbeit, Partnerschaft, Freizeit) beeinträchtigt?",
                {
                    0: "trifft gar nicht zu",
                    1: "trifft eher nicht zu",
                    2: "teils / teils",
                    3: "trifft eher zu",
                    4: "trifft völlig zu",
                },
                "media_high",
            ),
            (
                "c0136",
                "Wieviel Zeit verbringen Sie durchschnittlich am Tag am Smartphone/Tablet?",
                {
                    0: "unter 1 Stunde",
                    1: "1–2 Stunden",
                    2: "2–3 Stunden",
                    3: "3–5 Stunden",
                    4: "mehr als 5 Stunden",
                },
                "media_time",
            ),
            ("c0137", "Womit verbringen Sie die meiste Zeit?", {}, "text"),
        ],
    },
    {
        "label": "Medikamente",
        "rows": [
            (
                "c0138",
                "Werden Sie mit Opiaten behandelt oder nehmen sie diese ohne Verordnung ein (z.B. Fentanylpflaster, Morphine)?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
            (
                "c0139",
                "Werden Sie mit Benzodiazepinen behandelt oder nehmen sie diese ohne Verordnung ein (z.B. Tavor, Diazepam)?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
        ],
    },
    {
        "label": "SVV",
        "rows": [
            (
                "c0122",
                "Haben Sie sich jemals absichtlich verletzt oder Schmerzen zugefügt?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
            (
                "c0124",
                "Ist Ihre Belastung derzeit manchmal so hoch, dass Sie sich selber verletzen?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
            (
                "c0128",
                "Haben Sie sich in der Vergangenheit jemals so wütend gefühlt, dass Sie jemand anderen angegriffen haben?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
            (
                "c0129",
                "Haben Sie derzeit das Gefühl, andere verletzen zu wollen?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
            (
                "c0130",
                "Sind Sie jemals rechtskräftig verurteilt worden?",
                {1: "Ja", 0: "Nein"},
                "ja",
            ),
        ],
    },
    {
        "label": "Trauma",
        "rows": [
            (
                "c0103",
                "Haben Sie ein traumatisches Ereignis erlebt, in dem Sie oder jemand anderes von sexueller Gewalt bedroht waren?",
                {
                    0: "Nein",
                    1: "Einmalig",
                    2: "Mehrmals",
                    3: "Über einen längeren Zeitraum gehäuft",
                },
                "trauma",
            ),
            (
                "c0105",
                "Haben Sie selber oder als Zeuge/Zeugin einen gewalttätigen Angriff erlebt (körperlich angegriffen, angeschossen oder mit einer Schusswaffe bedroht werden, Stichverletzung zugefügt bekommen)?",
                {
                    0: "Nein",
                    1: "Einmalig",
                    2: "Mehrmals",
                    3: "Über einen längeren Zeitraum gehäuft",
                },
                "trauma",
            ),
            (
                "c0106",
                "Sind Sie im Rahmen einer beruflichen Tätigkeit (Polizei, Militär, Wachschutz o.ä.) körperlich angegriffen, angeschossen oder mit einer Schusswaffe bedroht worden?",
                {
                    0: "Nein",
                    1: "Einmalig",
                    2: "Mehrmals",
                    3: "Über einen längeren Zeitraum gehäuft",
                },
                "trauma",
            ),
            (
                "c0107",
                "Waren Sie zu einem Kampfeinsatz im Krieg, oder haben Sie sich in einem Kriegsgebiet aufgehalten?",
                {
                    0: "Nein",
                    1: "Einmalig",
                    2: "Mehrmals",
                    3: "Über einen längeren Zeitraum gehäuft",
                },
                "trauma",
            ),
            (
                "c0108",
                "Waren Sie jemals in Gefangenschaft (z.B. Strafgefangener, Kriegsgefangener, Geisel), bzw. sind Sie jemals gefoltert worden?",
                {
                    0: "Nein",
                    1: "Einmalig",
                    2: "Mehrmals",
                    3: "Über einen längeren Zeitraum gehäuft",
                },
                "trauma",
            ),
        ],
    },
]

_FAINT = Color(0.62, 0.66, 0.70)
_HEADER_BG = Color(0.93, 0.94, 0.95)


def write_screening_pdf(
    path: Path,
    survey,
    timepoint_label: str,
    *,
    addiction_free_text: dict[str, Any] | None = None,
) -> None:
    """Klinisches Screening-Blatt: Abschnitte horizontal, Fragen lesbar umbrochen."""
    path.parent.mkdir(parents=True, exist_ok=True)
    document = GiPsReportDoc(
        path,
        survey.patient_number,
        f"Screening · Messzeitpunkt {timepoint_label}",
        suicide_alert=False,
    )
    title = ParagraphStyle(
        "screen-title",
        fontName=FONT_BOLD,
        fontSize=14,
        leading=17,
        textColor=INK,
        spaceAfter=2,
    )
    story: list = []
    story.append(Paragraph("Screening", title))
    story.append(
        Paragraph(
            xml(f"Messzeitpunkt {timepoint_label}"),
            body_style(8, 10, MUTED),
        )
    )
    story.append(Spacer(1, 4))
    story.append(_ScreeningSheet(survey))
    if addiction_free_text:
        story.append(Spacer(1, 6))
        story.append(_AddictionMatchNote(addiction_free_text))
    document.build(story)


def _value_of(survey, key: str) -> Any:
    raw = (survey.answers or {}).get(key)
    if raw is None:
        return None
    return getattr(raw, "value", raw)


def _as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _label(value: Any, options: dict[int, str], *, rule: str) -> str:
    if rule == "text":
        if value is None or value == "":
            return "—"
        return str(value)
    number = _as_int(value)
    if number is None:
        return "—"
    if options:
        return options.get(number, str(value))
    return str(value)


def _concerning(rule: str, value: Any) -> bool:
    if rule == "text":
        return bool(value) and str(value).strip() not in {"", "—"}
    number = _as_int(value)
    if number is None:
        return False
    if rule == "ja":
        return number == 1
    if rule == "nein":
        return number == 0
    if rule == "trauma":
        return number != 0
    if rule == "media_high":
        return number >= 3
    if rule == "media_time":
        return number >= 3
    return False


class _ScreeningSheet(Flowable):
    def __init__(self, survey) -> None:
        super().__init__()
        self.survey = survey
        self._sections = _build_sections(survey)
        self.width = 0
        self.height = 0

    def wrap(self, availWidth, availHeight):
        self.width = availWidth
        self.height = max(availHeight, 120)
        return self.width, self.height

    def draw(self):
        canvas = self.canv
        answer_width = 38 * mm
        q_width = self.width - answer_width - 4
        blocks = _layout_blocks(self._sections)
        if not blocks:
            return

        # Zwei Durchläufe: passende Schrift finden, dann mit Abstand verteilen.
        for font_size, leading, header_size, gap in (
            (7.4, 9.2, 7.0, 3.0),
            (7.0, 8.6, 6.6, 2.4),
            (6.6, 8.0, 6.2, 2.0),
        ):
            measured = _measure(canvas, blocks, q_width, answer_width, font_size, leading, header_size, gap)
            total = sum(h for _, h in measured)
            if total <= self.height - 2:
                break
        else:
            measured = _measure(canvas, blocks, q_width, answer_width, 6.4, 7.6, 6.0, 1.6)
            total = sum(h for _, h in measured)

        spare = max(self.height - 2 - total, 0)
        stretch = spare / max(len(measured), 1)

        y = self.height - 1
        for (kind, payload), height in measured:
            block_h = height + stretch
            if kind == "header":
                _draw_header(canvas, payload, y, block_h, self.width, header_size)
            elif kind == "note":
                canvas.setFillColor(_KI_DISCLAIMER_RED)
                canvas.setFont(FONT_BOLD, 6.6)
                note_lines = _wrap(canvas, payload, FONT_BOLD, 6.6, self.width)
                note_y = y - 7
                for line in note_lines:
                    canvas.drawString(0, note_y, line)
                    note_y -= 8
            else:
                question, answer, hot = payload
                _draw_row(
                    canvas,
                    question,
                    answer,
                    hot,
                    y,
                    block_h,
                    q_width,
                    answer_width,
                    self.width,
                    font_size,
                    leading,
                )
            y -= block_h


def _layout_blocks(sections: list[dict[str, Any]]) -> list[tuple[str, Any]]:
    blocks: list[tuple[str, Any]] = []
    for section in sections:
        blocks.append(("header", section["label"]))
        for question, answer, hot in section["rows"]:
            blocks.append(("row", (question, answer, hot)))
            if question == "Womit verbringen Sie die meiste Zeit?" and answer not in {"", "—"}:
                blocks.append(
                    (
                        "note",
                        "Hinweis: Die Hervorhebung dieser Antwort wurde durch KI erstellt "
                        "und muss durch Fachpersonal überprüft werden.",
                    )
                )
    return blocks


def _measure(canvas, blocks, q_width, answer_width, font_size, leading, header_size, gap):
    measured: list[tuple[tuple[str, Any], float]] = []
    for kind, payload in blocks:
        if kind == "header":
            measured.append(((kind, payload), header_size + gap + 4))
            continue
        if kind == "note":
            note_lines = _wrap(canvas, payload, FONT_BOLD, 6.6, q_width + answer_width + 4)
            measured.append(((kind, payload), len(note_lines) * 8 + gap))
            continue
        question, answer, hot = payload
        font = FONT_BOLD if hot else FONT
        q_lines = _wrap(canvas, question, font, font_size, q_width)
        a_lines = _wrap(canvas, answer, FONT_BOLD if hot else FONT, font_size, answer_width - 2)
        lines = max(len(q_lines), len(a_lines), 1)
        measured.append(((kind, payload), lines * leading + gap))
    return measured


def _draw_header(canvas, label: str, y_top: float, height: float, width: float, size: float) -> None:
    pad = 1.5
    bar_h = size + 3
    bar_y = y_top - bar_h - pad
    canvas.setFillColor(_HEADER_BG)
    canvas.roundRect(0, bar_y, width, bar_h, 2, fill=1, stroke=0)
    canvas.setFillColor(MUTED)
    canvas.setFont(FONT_BOLD, size)
    canvas.drawString(3, bar_y + 2.2, label)


def _draw_row(
    canvas,
    question: str,
    answer: str,
    hot: bool,
    y_top: float,
    height: float,
    q_width: float,
    answer_width: float,
    width: float,
    font_size: float,
    leading: float,
) -> None:
    color = INK if hot else _FAINT
    q_font = FONT_BOLD if hot else FONT
    a_font = FONT_BOLD if hot else FONT
    q_lines = _wrap(canvas, question, q_font, font_size, q_width)
    a_lines = _wrap(canvas, answer, a_font, font_size, answer_width - 2)
    canvas.setFillColor(color)
    y = y_top - leading
    for i in range(max(len(q_lines), len(a_lines))):
        if i < len(q_lines):
            canvas.setFont(q_font, font_size)
            canvas.drawString(0, y, q_lines[i])
        if i < len(a_lines):
            canvas.setFont(a_font, font_size)
            canvas.drawRightString(width - 1, y, a_lines[i])
        y -= leading


def _wrap(canvas, text: str, font: str, size: float, max_width: float) -> list[str]:
    text = (text or "").strip() or "—"
    if canvas.stringWidth(text, font, size) <= max_width:
        return [text]
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if canvas.stringWidth(trial, font, size) <= max_width:
            current = trial
            continue
        if current:
            lines.append(current)
        if canvas.stringWidth(word, font, size) <= max_width:
            current = word
            continue
        # Sehr langes Einzelwort: hart trennen.
        chunk = ""
        for ch in word:
            if canvas.stringWidth(chunk + ch, font, size) <= max_width:
                chunk += ch
            else:
                if chunk:
                    lines.append(chunk)
                chunk = ch
        current = chunk
    if current:
        lines.append(current)
    return lines or ["—"]


_HOT_MATCH = Color(0.55, 0.22, 0.18)
_NOTE_BG = Color(0.97, 0.95, 0.92)
_KI_DISCLAIMER_RED = Color(0.78, 0.12, 0.10)
_KI_DISCLAIMER_TEXT = (
    "Hinweis: Diese Einschätzung wurde durch KI (automatisierte Auswertung) erstellt "
    "und muss durch Fachpersonal überprüft werden."
)


class _AddictionMatchNote(Flowable):
    """KI-gestützter Abgleich MEDIEN3 (Hinweis, keine Diagnose)."""

    def __init__(self, payload: dict[str, Any]) -> None:
        super().__init__()
        self.payload = payload
        self.width = 0
        self.height = 40 * mm

    def wrap(self, availWidth, availHeight):
        self.width = availWidth
        return self.width, min(self.height, availHeight)

    def draw(self):
        canvas = self.canv
        matches = self.payload.get("matches") or []
        raw = str(self.payload.get("raw_text") or "").strip()
        low_only = bool(self.payload.get("low_risk_only"))
        pad = 3 * mm
        y0 = self.height - pad
        canvas.setFillColor(_NOTE_BG)
        canvas.roundRect(0, 2, self.width, self.height - 4, 3, fill=1, stroke=0)
        canvas.setFillColor(MUTED)
        canvas.setFont(FONT_BOLD, 7.2)
        canvas.drawString(
            pad,
            y0 - 8,
            "Abgleich Medien-Freitext (KI-Einschätzung, kein Diagnosewerkzeug)",
        )
        canvas.setFont(FONT, 7.0)
        canvas.drawString(pad, y0 - 16, f"Patientenantwort: {raw[:200]}{'…' if len(raw) > 200 else ''}")
        if matches:
            labels = ", ".join(str(m.get("label_de") or m.get("id") or "") for m in matches)
            canvas.setFillColor(_HOT_MATCH)
            canvas.setFont(FONT_BOLD, 7.4)
            canvas.drawString(pad, y0 - 24, f"Mögliche Bezüge: {labels}")
        elif low_only:
            canvas.setFillColor(INK)
            canvas.drawString(pad, y0 - 24, "Kein suchtspezifischer Treffer (alltägliche Aktivität).")
        else:
            canvas.setFillColor(INK)
            canvas.drawString(pad, y0 - 24, "Kein Treffer im Sucht-/Medien-Katalog.")

        disclaimer_y = y0 - 31
        canvas.setFillColor(_KI_DISCLAIMER_RED)
        canvas.setFont(FONT_BOLD, 6.8)
        max_w = self.width - 2 * pad
        for i, line in enumerate(_wrap(canvas, _KI_DISCLAIMER_TEXT, FONT_BOLD, 6.8, max_w)):
            canvas.drawString(pad, disclaimer_y - i * 8, line)


def _build_sections(survey) -> list[dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    for section in _SECTIONS:
        rows = []
        for key, question, options, rule in section["rows"]:
            value = _value_of(survey, key)
            label = _label(value, options, rule=rule)
            hot = _concerning(rule, value)
            rows.append((question, label, hot))
        sections.append({"label": section["label"], "rows": rows})
    return sections
