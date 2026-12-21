"""A4-Ergebnis-PDFs für ACE-D, EBI, SCL-K-9, OPD-SF-12 (volle Seite, klar lesbar)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from reportlab.lib.colors import Color
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, SimpleDocTemplate

from prom_api.models import SurveySession
from prom_api.questionnaires.loader import load_questionnaire, resolve_questionnaire_definition
from prom_api.scoring import pds_icd11_item_score

INK = Color(0.12, 0.14, 0.16)
MUTED = Color(0.45, 0.49, 0.53)
LINE = Color(0.78, 0.81, 0.85)
HEAD = Color(0.94, 0.95, 0.96)
ACCENT = Color(0.18, 0.35, 0.48)
SOFT = Color(0.90, 0.93, 0.95)
HOT = Color(0.14, 0.16, 0.18)
FAINT = Color(0.38, 0.42, 0.46)
BAR_BG = Color(0.90, 0.92, 0.94)
BAR_FG = Color(0.22, 0.42, 0.55)

_FONTS_READY = False
FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"

ACE_LABELS = {
    "ACE1": "emotionaler Missbrauch",
    "ACE2": "körperliche Misshandlung",
    "ACE3": "sexueller Missbrauch",
    "ACE4": "emotionale Vernachlässigung",
    "ACE5": "körperliche Vernachlässigung",
    "ACE6": "Trennung von einem Elternteil",
    "ACE7": "Gewalt gegen die Mutter",
    "ACE8": "Substanzprobleme eines Haushaltsmitglieds",
    "ACE9": "psychische Erkrankung eines Haushaltsmitglieds",
    "ACE10": "Gefängnisaufenthalt eines Haushaltsmitglieds",
}

INSTRUMENT_PDFS = ("ace_d", "ebi", "scl_k9", "opd_sf", "pds_icd11", "lpfs_bf")


def _ensure_fonts() -> None:
    global _FONTS_READY, FONT, FONT_BOLD
    if _FONTS_READY:
        return
    pairs = (
        (Path(r"C:\Windows\Fonts\arial.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf")),
        (Path("/fonts/arial.ttf"), Path("/fonts/arialbd.ttf")),
    )
    for regular, bold in pairs:
        if regular.is_file() and bold.is_file():
            pdfmetrics.registerFont(TTFont("Body", str(regular)))
            pdfmetrics.registerFont(TTFont("Body-Bold", str(bold)))
            FONT = "Body"
            FONT_BOLD = "Body-Bold"
            break
    _FONTS_READY = True


def _ans(session: SurveySession, key: str) -> Any:
    raw = (session.answers or {}).get(key)
    if isinstance(raw, dict) and "value" in raw:
        return raw.get("value")
    return raw


def _as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _doc(path: Path, title: str) -> SimpleDocTemplate:
    return SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
        title=title,
    )


def _wrap(canvas, text: str, font: str, size: float, max_w: float, *, max_lines: int = 3) -> list[str]:
    text = (text or "").strip() or "—"
    if canvas.stringWidth(text, font, size) <= max_w:
        return [text]
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if canvas.stringWidth(trial, font, size) <= max_w:
            current = trial
            continue
        if current:
            lines.append(current)
        current = word
        if len(lines) >= max_lines:
            break
    if current and len(lines) < max_lines:
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
    if lines and canvas.stringWidth(lines[-1], font, size) > max_w:
        keep = lines[-1]
        while keep and canvas.stringWidth(keep + "…", font, size) > max_w:
            keep = keep[:-1]
        lines[-1] = (keep + "…") if keep else "…"
    # Wenn mehr Wörter übrig: letzte Zeile mit Ellipse
    joined = " ".join(lines)
    if joined != text and lines:
        last = lines[-1]
        if not last.endswith("…"):
            while last and canvas.stringWidth(last + "…", font, size) > max_w:
                last = last[:-1]
            lines[-1] = (last + "…") if last else "…"
    return lines or ["—"]


class _ResultSheet(Flowable):
    """Volle Seitenhöhe: Kopf, Kennzahlen, Itemliste mit Umbruch, Fussnote."""

    def __init__(
        self,
        *,
        title: str,
        subtitle: str,
        kpis: list[tuple[str, str]],
        rows: list[tuple[str, str, float | None, bool]],
        note: str,
        bar_max: float | None = None,
    ) -> None:
        super().__init__()
        self.title = title
        self.subtitle = subtitle
        self.kpis = kpis
        self.rows = rows
        self.note = note
        self.bar_max = bar_max
        self.width = 0
        self.height = 0

    def wrap(self, availWidth, availHeight):
        self.width = availWidth
        self.height = max(availHeight, 160)
        return self.width, self.height

    def draw(self):
        c = self.canv
        w = self.width
        y = self.height

        header_h = 26
        c.setFillColor(ACCENT)
        c.roundRect(0, y - header_h, w, header_h, 3, fill=1, stroke=0)
        c.setFillColor(Color(1, 1, 1))
        c.setFont(FONT_BOLD, 13)
        c.drawString(10, y - 16, self.title)
        c.setFont(FONT, 8.5)
        c.drawRightString(w - 10, y - 15, self.subtitle)
        y -= header_h + 12

        n = max(len(self.kpis), 1)
        gap = 8
        card_w = (w - gap * (n - 1)) / n
        card_h = 42
        for i, (label, value) in enumerate(self.kpis):
            x = i * (card_w + gap)
            c.setFillColor(SOFT)
            c.roundRect(x, y - card_h, card_w, card_h, 4, fill=1, stroke=0)
            c.setFillColor(MUTED)
            c.setFont(FONT, 8)
            c.drawString(x + 10, y - 14, label)
            c.setFillColor(INK)
            c.setFont(FONT_BOLD, 18)
            c.drawString(x + 10, y - 34, value)
        y -= card_h + 14

        c.setFillColor(HEAD)
        c.roundRect(0, y - 18, w, 18, 2, fill=1, stroke=0)
        c.setFillColor(MUTED)
        c.setFont(FONT_BOLD, 8.5)
        c.drawString(8, y - 12, "Items / Antworten")
        y -= 26

        note_h = 34
        avail = max(y - note_h - 2, 40)
        count = max(len(self.rows), 1)
        pitch = avail / count
        font_size = 9.0 if pitch >= 22 else (8.2 if pitch >= 16 else 7.4)
        leading = font_size + 2.2
        max_lines = 3 if pitch >= 28 else (2 if pitch >= 18 else 1)
        bar_w = 48 * mm if self.bar_max else 0
        ans_w = 22 * mm
        q_w = w - ans_w - bar_w - 10

        for i, (question, answer, bar_val, hot) in enumerate(self.rows):
            top = y - pitch * i
            if i > 0:
                c.setStrokeColor(LINE)
                c.setLineWidth(0.45)
                c.line(0, top, w, top)
            color = HOT if hot else FAINT
            font = FONT_BOLD if hot else FONT
            q_lines = _wrap(c, question, font, font_size, q_w, max_lines=max_lines)
            block_h = len(q_lines) * leading
            row_y = top - (pitch - block_h) / 2 - leading + 2
            c.setFillColor(color)
            for line in q_lines:
                c.setFont(font, font_size)
                c.drawString(4, row_y, line)
                row_y -= leading
            ans_y = top - pitch / 2 - font_size / 3
            c.setFont(FONT_BOLD if hot else FONT, font_size + 0.4)
            c.setFillColor(color)
            c.drawRightString(w - bar_w - 6, ans_y, answer)
            if self.bar_max and bar_val is not None:
                bx = w - bar_w
                bh = 8
                c.setFillColor(BAR_BG)
                c.roundRect(bx, ans_y - 1, bar_w - 2, bh, 2, fill=1, stroke=0)
                frac = max(0.0, min(1.0, float(bar_val) / float(self.bar_max)))
                if frac > 0:
                    c.setFillColor(BAR_FG if hot else Color(0.55, 0.60, 0.65))
                    c.roundRect(bx, ans_y - 1, max((bar_w - 2) * frac, 2), bh, 2, fill=1, stroke=0)

        c.setFillColor(HEAD)
        c.roundRect(0, 0, w, note_h - 2, 2, fill=1, stroke=0)
        c.setFillColor(MUTED)
        c.setFont(FONT, 7.5)
        words = self.note.split()
        line = ""
        lines: list[str] = []
        for word in words:
            trial = f"{line} {word}".strip()
            if c.stringWidth(trial, FONT, 7.5) <= w - 14:
                line = trial
            else:
                if line:
                    lines.append(line)
                line = word
        if line:
            lines.append(line)
        ty = note_h - 14
        for ln in lines[:2]:
            c.drawString(8, ty, ln)
            ty -= 10


def _build(path: Path, title: str, sheet: _ResultSheet) -> None:
    _ensure_fonts()
    doc = _doc(path, title)
    doc.build([sheet])


def write_ace_d_pdf(path: Path, session: SurveySession, *, patient_label: str, mz: str) -> dict[str, Any]:
    q = load_questionnaire("ace_d")
    yes: list[str] = []
    rows: list[tuple[str, str, float | None, bool]] = []
    total = 0
    for item in q.items:
        val = _as_int(_ans(session, item.id))
        hot = val == 1
        if hot:
            total += 1
            yes.append(ACE_LABELS.get(item.id, item.id))
        label = ACE_LABELS.get(item.id, item.id)
        rows.append((label, "Ja" if hot else "Nein", 1.0 if hot else 0.0, hot))
    sheet = _ResultSheet(
        title="ACE-D · Belastende Kindheitserfahrungen",
        subtitle=f"Patient {patient_label}  ·  MZ {mz}",
        kpis=[
            ("Summenwert", f"{total} / 10"),
            ("Ja-Kategorien", str(total)),
            ("Interpretation", "deskriptiv"),
        ],
        rows=rows,
        note=(
            "Höherer Summenwert = mehr unterschiedliche Belastungstypen "
            "(nicht Häufigkeit oder Schwere). Keine Individualnormen."
        ),
        bar_max=1.0,
    )
    _build(path, "ACE-D", sheet)
    return {"sum_score": total, "yes_categories": yes}


def write_ebi_pdf(path: Path, session: SurveySession, *, patient_label: str, mz: str) -> dict[str, Any]:
    q = load_questionnaire("ebi")
    values: list[float] = []
    rows: list[tuple[str, str, float | None, bool]] = []
    for item in q.items:
        raw = _as_float(_ans(session, item.id))
        if raw is None:
            continue
        values.append(raw)
        label = (item.label or item.id).strip()
        hot = raw >= 50
        rows.append((label, f"{raw:g}", raw, hot))
    mean = round(sum(values) / len(values), 1) if values else None
    sheet = _ResultSheet(
        title="EBI · Emotional Breakthrough Inventory",
        subtitle=f"Patient {patient_label}  ·  MZ {mz}",
        kpis=[
            ("Gesamtwert (Mittel)", f"{mean if mean is not None else '—'} / 100"),
            ("Items", str(len(values))),
            ("Skala", "VAS 0–100"),
        ],
        rows=rows,
        note=(
            "Gesamtwert = Mittelwert der sechs Items. Keine repräsentativen Normen. "
            "Deutsche Arbeitsübersetzung (Roseman et al. 2019)."
        ),
        bar_max=100.0,
    )
    _build(path, "EBI", sheet)
    return {"mean": mean, "n": len(values)}


def write_scl_k9_pdf(
    path: Path,
    session: SurveySession,
    *,
    patient_label: str,
    mz: str,
    sex: str | None,
    age: int | None,
) -> dict[str, Any]:
    from prom_api.scoring_scl_k9 import score_scl_k9

    q = load_questionnaire("scl_k9")
    items = [_as_int(_ans(session, item.id)) for item in q.items]
    scored = (
        score_scl_k9(items, sex=sex, age=age)
        if sex in ("m", "f") and age is not None
        else score_scl_k9(items)
    )
    rows: list[tuple[str, str, float | None, bool]] = []
    for item, val in zip(q.items, items, strict=False):
        label = (item.label or item.id).strip()
        v = 0 if val is None else val
        hot = v >= 3
        rows.append((label, str(val) if val is not None else "—", float(v), hot))
    pct = scored.get("percentile")
    kpi_pct = f"{pct}" if pct is not None else "—"
    band = scored.get("age_band") or "—"
    sheet = _ResultSheet(
        title="SCL-K-9 · Psychische Symptombelastung",
        subtitle=f"Patient {patient_label}  ·  MZ {mz}",
        kpis=[
            ("Summenwert", f"{scored['sum_score']} / 36"),
            ("GSI (Mittel)", f"{scored['gsi_mean']}"),
            ("Perzentil", f"{kpi_pct}  ({band})"),
        ],
        rows=rows,
        note=(
            "Normierung: Petrowski et al. 2019 (Geschlecht × Altersband). "
            "Höhere Werte = stärkere subjektive Symptombelastung."
        ),
        bar_max=4.0,
    )
    _build(path, "SCL-K-9", sheet)
    return scored


def write_opd_sf_pdf(path: Path, session: SurveySession, *, patient_label: str, mz: str) -> dict[str, Any]:
    q = load_questionnaire("opd_sf")
    values: list[int] = []
    rows: list[tuple[str, str, float | None, bool]] = []
    for item in q.items:
        val = _as_int(_ans(session, item.id))
        if val is None:
            continue
        values.append(val)
        label = (item.label or item.id).strip()
        hot = val >= 3
        rows.append((label, str(val), float(val), hot))
    total = sum(values) if values else None
    mean = round(sum(values) / len(values), 2) if values else None
    sheet = _ResultSheet(
        title="OPD-SF-12 · Strukturfragebogen (Kurzversion)",
        subtitle=f"Patient {patient_label}  ·  MZ {mz}",
        kpis=[
            ("Summe", f"{total if total is not None else '—'} / 48"),
            ("Mittelwert", f"{mean if mean is not None else '—'} / 4"),
            ("Items", str(len(values))),
        ],
        rows=rows,
        note=(
            "Kurzversion mit 12 Items (Skala 0–4). Höhere Werte = stärkere strukturelle "
            "Beeinträchtigung. Vollversion 95 Items / 21 Subdimensionen noch nicht angebunden."
        ),
        bar_max=4.0,
    )
    _build(path, "OPD-SF-12", sheet)
    return {"sum_score": total, "mean": mean, "n": len(values)}


def write_pds_icd11_pdf(path: Path, session: SurveySession, *, patient_label: str, mz: str) -> dict[str, Any]:
    q = resolve_questionnaire_definition("pds_icd11")
    rows: list[tuple[str, str, float | None, bool]] = []
    total = 0
    answered = 0
    for idx, item in enumerate(q.items, start=1):
        raw = _as_int(_ans(session, item.id))
        if raw is None:
            continue
        answered += 1
        scored = pds_icd11_item_score(idx, raw)
        total += scored
        label = (item.label or item.id).strip()
        hot = scored >= 2
        rows.append((label, f"{scored} (Antwort {raw})", float(scored), hot))
    sheet = _ResultSheet(
        title="PDS-ICD-11 · Schweregrad Persönlichkeitsstörung",
        subtitle=f"Patient {patient_label}  ·  MZ {mz}",
        kpis=[
            ("Summe", f"{total if answered else '—'} / 32"),
            ("Items beantwortet", str(answered)),
        ],
        rows=rows,
        note=(
            "Items 1–10: Auswertung 2-1-0-1-2 über fünf Antwortstufen; Items 11–14: direkt 0–3. "
            "Höhere Summe = stärkere Beeinträchtigung der Persönlichkeitsfunktion (ICD-11)."
        ),
        bar_max=3.0,
    )
    _build(path, "PDS-ICD-11", sheet)
    return {"sum_score": total if answered else None, "n": answered}


def write_lpfs_bf_pdf(path: Path, session: SurveySession, *, patient_label: str, mz: str) -> dict[str, Any]:
    q = load_questionnaire("lpfs_bf")
    values: list[int] = []
    self_vals: list[int] = []
    interp_vals: list[int] = []
    rows: list[tuple[str, str, float | None, bool]] = []
    for i, item in enumerate(q.items, start=1):
        val = _as_int(_ans(session, item.id))
        if val is None:
            continue
        values.append(val)
        if i <= 6:
            self_vals.append(val)
        else:
            interp_vals.append(val)
        label = (item.label or item.id).strip()
        hot = val >= 3
        rows.append((label, str(val), float(val), hot))
    total = sum(values) if values else None
    sheet = _ResultSheet(
        title="LPFS-BF 2.0 · Level of Personality Functioning (Kurzform)",
        subtitle=f"Patient {patient_label}  ·  MZ {mz}",
        kpis=[
            ("Summe", f"{total if total is not None else '—'} / 48"),
            ("Selbst (1–6)", f"{sum(self_vals) if self_vals else '—'} / 24"),
            ("Interpersonal (7–12)", f"{sum(interp_vals) if interp_vals else '—'} / 24"),
        ],
        rows=rows,
        note="Skala 1–4 je Item. Höhere Werte = stärkere Beeinträchtigung der Persönlichkeitsfunktion.",
        bar_max=4.0,
    )
    _build(path, "LPFS-BF", sheet)
    return {
        "sum_score": total,
        "self_sum": sum(self_vals) if self_vals else None,
        "interpersonal_sum": sum(interp_vals) if interp_vals else None,
        "n": len(values),
    }


WRITERS = {
    "ace_d": write_ace_d_pdf,
    "ebi": write_ebi_pdf,
    "scl_k9": write_scl_k9_pdf,
    "opd_sf": write_opd_sf_pdf,
    "pds_icd11": write_pds_icd11_pdf,
    "lpfs_bf": write_lpfs_bf_pdf,
}
