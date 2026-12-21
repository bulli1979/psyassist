"""gi-ps Report-Rahmen ohne Suizid-Kopfzeile."""

from __future__ import annotations

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate

from gi_ps.render.theme import FONT, INK, LINE, MUTED


def suicide_alert_for(survey) -> bool:  # noqa: ARG001
    """Suizid-Hinweise in Berichten deaktiviert (Projekt-Vorgabe)."""
    return False


class GiPsReportDoc(BaseDocTemplate):
    def __init__(
        self,
        path,
        patient_number,
        footer_left: str = "",
        *,
        suicide_alert: bool = False,
    ):
        top = 18 * mm
        super().__init__(
            str(path),
            pagesize=A4,
            leftMargin=16 * mm,
            rightMargin=16 * mm,
            topMargin=top,
            bottomMargin=16 * mm,
            title="",
            author=str(patient_number),
        )
        self.patient_number = patient_number
        self.footer_left = footer_left
        self.suicide_alert = False
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="body")
        self.addPageTemplates(
            [PageTemplate(id="report", frames=[frame], onPage=self._decorate)]
        )

    def _decorate(self, canvas, doc) -> None:
        canvas.saveState()
        canvas.setFillColor(INK)
        canvas.setFont(FONT, 12)
        canvas.drawRightString(
            A4[0] - 16 * mm,
            A4[1] - 12 * mm,
            str(self.patient_number),
        )
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.4)
        canvas.line(16 * mm, A4[1] - 15 * mm, A4[0] - 16 * mm, A4[1] - 15 * mm)
        canvas.setFillColor(MUTED)
        canvas.setFont(FONT, 8)
        canvas.drawString(16 * mm, 10 * mm, self.footer_left)
        canvas.drawRightString(A4[0] - 16 * mm, 10 * mm, f"Seite {doc.page}")
        canvas.restoreState()