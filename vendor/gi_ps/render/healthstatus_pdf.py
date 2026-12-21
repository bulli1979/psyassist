"""Gesundheitsstatus: alle Bereiche auf einem Blatt."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Spacer

from gi_ps.render.blocks import SuicideBanner, body_style
from gi_ps.render.health_charts import ChartLegend, SnapshotTScale
from gi_ps.render.report_doc import GiPsReportDoc, suicide_alert_for
from gi_ps.render.theme import INK, MUTED, xml
from gi_ps.scoring import is_norm_ok, score_survey_domains


def write_healthstatus_pdf(path: Path, survey, timepoint_label: str) -> None:
    """Ein Blatt je Messzeitpunkt: jede Domäne als horizontale T-Skala."""
    path.parent.mkdir(parents=True, exist_ok=True)
    alert = suicide_alert_for(survey)
    document = GiPsReportDoc(
        path,
        survey.patient_number,
        f"Gesundheitsstatus · Messzeitpunkt {timepoint_label}",
        suicide_alert=alert,
    )
    title = ParagraphStyle(
        "health-title",
        fontName="Body",
        fontSize=14,
        leading=17,
        textColor=INK,
        spaceAfter=1,
    )
    story: list = []
    if alert:
        story.append(SuicideBanner(timepoints=[timepoint_label]))
        story.append(Spacer(1, 4))

    story.append(Paragraph("Gesundheitsstatus", title))
    story.append(
        Paragraph(
            xml(f"Messzeitpunkt {timepoint_label} · alle Bereiche auf einem Blatt"),
            body_style(8, 10, MUTED),
        )
    )
    story.append(Spacer(1, 4))
    story.append(ChartLegend())
    story.append(Spacer(1, 4))

    for domain, value in score_survey_domains(survey):
        story.append(
            SnapshotTScale(
                domain.title,
                domain,
                value,
                subtitle="",
                large=False,
                in_norm=is_norm_ok(value, domain) if value is not None else None,
            )
        )

    document.build(story)
