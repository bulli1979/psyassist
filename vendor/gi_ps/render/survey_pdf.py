"""Befragung: 1 Seite Überblick, danach alle T-Diagramme kompakt (2 nebeneinander)."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, Spacer, Table, TableStyle

from gi_ps.catalog import (
    BENZO_ITEM,
    DIAGNOSIS_MAIN,
    DIAGNOSIS_MEDICAL,
    DIAGNOSIS_PSYCH,
    OPIATE_ITEM,
    OTHER_MED_ITEM,
    OTHER_MED_TEXT,
    SUICIDE_ITEM,
)
from gi_ps.clinical import is_yes
from gi_ps.icd import diagnosis_line
from gi_ps.models import Survey
from gi_ps.norms import promis_t_score
from gi_ps.render.blocks import SuicideBanner, body_style
from gi_ps.render.health_charts import ChartLegend, SnapshotTScale
from gi_ps.render.report_doc import GiPsReportDoc, suicide_alert_for
from gi_ps.render.theme import INK, LINE, MUTED, format_score, xml
from gi_ps.scoring import burden_z, is_norm_ok, score_survey_domains, severity_band, sss8_band

_SETTING = "c0005"
_AGE = "c0026"
_GENDER = "c0027"

_SCREENING_FLAGS = (
    ("c0118", "Selbstverletzung"),
    ("c0119", "Suizidgedanken (7 Tage)"),
    ("c0105", "Alkohol"),
    ("c0110", "Rauchen"),
    ("c0120", "Substanzen"),
    ("c0100", "Esskontrolle"),
    ("c0101", "Essgedanken / Gewichtsangst"),
    ("c0121", "Verhaltenssucht"),
)


def write_survey_pdf(path: Path, survey: Survey, timepoint_label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    alert = suicide_alert_for(survey)
    document = GiPsReportDoc(
        path,
        survey.patient_number,
        f"Befragung · Messzeitpunkt {timepoint_label}",
        suicide_alert=alert,
    )
    title = ParagraphStyle(
        "survey-overview-title",
        fontName="Body",
        fontSize=14,
        leading=17,
        textColor=INK,
        spaceAfter=2,
    )
    story: list = []
    if alert:
        story.append(SuicideBanner(timepoints=[timepoint_label]))
        story.append(Spacer(1, 4))

    story.append(Paragraph("Befragung · Überblick", title))
    story.append(
        Paragraph(
            xml(
                f"Messzeitpunkt {timepoint_label} · Seite 1 Kennzahlen, "
                "Seite 2 T-Diagramme (2 nebeneinander)"
            ),
            body_style(8, 10, MUTED),
        )
    )
    story.append(Spacer(1, 4))

    story.extend(_profile_block(survey))
    story.append(Spacer(1, 3))
    story.extend(_diagnosis_block(survey))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Modul 2 · Domänen</b>", body_style(9, 11, INK, bold=True)))
    story.append(
        Paragraph(
            xml("T≈50 Norm; Einschätzung nach Wutzler-Stufen / SSS-8."),
            body_style(7.5, 9, MUTED),
        )
    )
    story.append(Spacer(1, 2))
    story.append(_domain_table(survey))
    story.append(Spacer(1, 4))
    story.extend(_screening_block(survey))
    story.append(Spacer(1, 3))
    story.extend(_medication_block(survey))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            xml("T-Skalen-Diagramme folgen auf der nächsten Seite (kompakt, 2 je Zeile)."),
            body_style(7, 9, MUTED),
        )
    )

    charts = _domain_charts(survey)
    if charts:
        story.append(PageBreak())
        story.append(Paragraph("Befragung · T-Diagramme", title))
        story.append(
            Paragraph(
                xml(
                    f"Modul 2 · Messzeitpunkt {timepoint_label} · "
                    "Median 50, 68-%-Normbereich, 95-%-Band (Wutzler et al. 2023)."
                ),
                body_style(8, 10, MUTED),
            )
        )
        story.append(Spacer(1, 3))
        story.append(ChartLegend())
        story.append(Spacer(1, 4))
        story.append(_chart_grid(charts))

    document.build(story)


def _domain_subtitle(domain, value) -> str:
    if value is None:
        return "Zu wenige Antworten für einen Skalenwert"
    parts = [f"Ergebnis {format_score(value, domain.aggregate, domain.maximum)}"]
    t = promis_t_score(value, domain)
    if t is not None:
        parts.append(f"T {t:.0f}")
    if domain.id == "somatisierung":
        band = sss8_band(value)
    else:
        band = severity_band(burden_z(value, domain))
    if band:
        parts.append(band)
    return " · ".join(parts)


def _sort_domain_rows(rows: list) -> list:
    def key(row) -> tuple[int, str]:
        domain, value = row
        ok = is_norm_ok(value, domain)
        if ok is None:
            return (2, domain.title)
        if ok:
            return (1, domain.title)
        return (0, domain.title)

    return sorted(rows, key=key)


def _domain_charts(survey: Survey) -> list[SnapshotTScale]:
    rows = _sort_domain_rows(score_survey_domains(survey))
    charts: list[SnapshotTScale] = []
    for domain, value in rows:
        if value is None:
            continue
        charts.append(
            SnapshotTScale(
                domain.title,
                domain,
                value,
                subtitle=_domain_subtitle(domain, value),
                large=False,
                in_norm=is_norm_ok(value, domain),
            )
        )
    return charts


def _chart_grid(charts: list[SnapshotTScale]) -> Table:
    """Zwei kleine Diagramme nebeneinander; alle auf einer Seite."""
    cells: list[list] = []
    row: list = []
    for chart in charts:
        row.append(chart)
        if len(row) == 2:
            cells.append(row)
            row = []
    if row:
        row.append(Paragraph("", body_style(7, 8, MUTED)))
        cells.append(row)

    col = 82 * mm
    table = Table(cells, colWidths=[col, col])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 1),
                ("RIGHTPADDING", (0, 0), (-1, -1), 1),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return table


def _profile_block(survey: Survey) -> list:
    age = _answer_value(survey, _AGE)
    gender = _answer_value(survey, _GENDER)
    setting = _answer_value(survey, _SETTING)
    gender_label = {0: "männlich", 1: "weiblich", 2: "divers"}.get(
        _as_int(gender), f"Code {gender}" if gender is not None else "—"
    )
    setting_label = {1: "Station", 2: "Tagesklinik"}.get(
        _as_int(setting), f"Code {setting}" if setting is not None else "—"
    )
    age_label = str(int(age)) if isinstance(age, float) and age.is_integer() else (str(age) if age is not None else "—")
    text = f"Alter {age_label} · Geschlecht {gender_label} · Setting {setting_label}"
    return [
        Paragraph("<b>Kurzprofil</b>", body_style(9, 11, INK, bold=True)),
        Paragraph(xml(text), body_style(8, 10, INK)),
    ]


def _diagnosis_block(survey: Survey) -> list:
    flowables = [Paragraph("<b>Diagnosen</b>", body_style(9, 11, INK, bold=True))]
    main = _diagnosis_text(survey, DIAGNOSIS_MAIN)
    flowables.append(Paragraph(xml(f"Haupt: {main or '—'}"), body_style(8, 10, INK)))
    psych = [line for line in (_diagnosis_text(survey, key) for key in DIAGNOSIS_PSYCH) if line]
    medical = [line for line in (_diagnosis_text(survey, key) for key in DIAGNOSIS_MEDICAL) if line]
    if psych:
        flowables.append(
            Paragraph(xml("Psych. Neben: " + "; ".join(psych)), body_style(7.5, 9.5, INK))
        )
    if medical:
        flowables.append(
            Paragraph(xml("Med. Neben: " + "; ".join(medical)), body_style(7.5, 9.5, INK))
        )
    if not main and not psych and not medical:
        flowables.append(Paragraph(xml("keine Angaben"), body_style(8, 10, MUTED)))
    return flowables


def _domain_table(survey: Survey) -> Table:
    header = ["Bereich", "Ergebnis", "T", "Einschätzung"]
    rows = [header]
    for domain, value in score_survey_domains(survey):
        if value is None:
            continue
        raw = format_score(value, domain.aggregate, domain.maximum)
        t = promis_t_score(value, domain)
        t_label = f"{t:.0f}" if t is not None else "—"
        if domain.id == "somatisierung":
            band = sss8_band(value) or "—"
        else:
            z = burden_z(value, domain)
            band = severity_band(z) if z is not None else "—"
        flag = is_norm_ok(value, domain)
        if flag is True and band == "—":
            band = "unauffällig"
        elif flag is False and band == "—":
            band = "abweichend"
        rows.append([domain.title, raw, t_label, band])

    table = Table(rows, colWidths=[55 * mm, 28 * mm, 16 * mm, 55 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Body-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Body"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("LEADING", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
                ("TEXTCOLOR", (0, 1), (-1, -1), INK),
                ("LINEBELOW", (0, 0), (-1, 0), 0.4, LINE),
                ("LINEBELOW", (0, 1), (-1, -2), 0.2, LINE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ]
        )
    )
    return table


def _screening_block(survey: Survey) -> list:
    positives: list[str] = []
    suicide = survey.answers.get(SUICIDE_ITEM)
    if suicide is not None and is_yes(suicide.value):
        positives.append("Suizidgedanken (7 Tage)")
    for key, label in _SCREENING_FLAGS:
        if key == SUICIDE_ITEM:
            continue
        answer = survey.answers.get(key)
        if answer is not None and is_yes(answer.value):
            positives.append(label)
    flowables = [Paragraph("<b>Screening · Auffälligkeiten</b>", body_style(9, 11, INK, bold=True))]
    if positives:
        flowables.append(Paragraph(xml("; ".join(positives)), body_style(8, 10, INK)))
    else:
        flowables.append(
            Paragraph(xml("keine der gelisteten Kernflags mit Ja"), body_style(8, 10, MUTED))
        )
    flowables.append(
        Paragraph(xml("Vollständige Screening-Items: screening-mz-PDF."), body_style(7, 9, MUTED))
    )
    return flowables


def _medication_block(survey: Survey) -> list:
    parts = [
        f"Opiate: {_yes_no(survey, OPIATE_ITEM)}",
        f"Benzodiazepine: {_yes_no(survey, BENZO_ITEM)}",
    ]
    other_flag = survey.answers.get(OTHER_MED_ITEM)
    other_text = survey.answers.get(OTHER_MED_TEXT)
    if other_flag is not None and is_yes(other_flag.value):
        detail = ""
        if other_text is not None and str(other_text.value).strip():
            detail = f" ({other_text.value})"
        parts.append(f"weitere Medikamente: ja{detail}")
    elif other_text is not None and str(other_text.value).strip():
        parts.append(f"weitere Medikamente: {other_text.value}")
    else:
        parts.append("weitere Medikamente: nein")
    return [
        Paragraph("<b>Medikamente</b>", body_style(9, 11, INK, bold=True)),
        Paragraph(xml(" · ".join(parts)), body_style(8, 10, INK)),
    ]


def _diagnosis_text(survey: Survey, key: str) -> str | None:
    answer = survey.answers.get(key)
    if answer is None or answer.value in (None, ""):
        return None
    return diagnosis_line(str(answer.value))


def _answer_value(survey: Survey, key: str):
    answer = survey.answers.get(key)
    return None if answer is None else answer.value


def _as_int(value) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, int):
        return value
    try:
        return int(str(value).strip())
    except ValueError:
        return None


def _yes_no(survey: Survey, key: str) -> str:
    answer = survey.answers.get(key)
    if answer is None or answer.value is None:
        return "—"
    return "ja" if is_yes(answer.value) else "nein"
