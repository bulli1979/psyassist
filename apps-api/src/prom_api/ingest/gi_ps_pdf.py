"""Die gestalteten Berichte aus document-cration/gi_ps.

Die Quellen liegen nur noch als CPython-3.13-Bytecode vor. Dieser Lader führt
genau diese Module aus und schreibt Befragung, Gesundheitsstatus, Screening
und die Zusammenfassung.
"""

from __future__ import annotations

import marshal
import os
import sys
import types
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

_PACKAGES = ("render", "sources", "application", "export", "rag")
_BEFORE_FONTS = (
    "models",
    "catalog",
    "promis_tscores",
    "norms",
    "icd",
    "scoring",
    "clinical",
    "render.theme",
)
_AFTER_FONTS = (
    "render.answers",
    "render.blocks",
    "render.health_charts",
    "render.chart_pages",
    "render.report_doc",
    "render.survey_pdf",
    "render.healthstatus_pdf",
    "render.screening_pdf",
    "render.summary_pdf",
)


def gi_ps_root() -> Path:
    """Bevorzugt vendortes Paket unter apps-api/vendor/gi_ps."""
    env = os.getenv("GI_PS_ROOT", "").strip()
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    # …/apps-api/src/prom_api/ingest/gi_ps_pdf.py → apps-api/vendor/gi_ps
    vendor = here.parents[3] / "vendor" / "gi_ps"
    if (vendor / "__pycache__" / "catalog.cpython-313.pyc").is_file() or (
        vendor / "catalog.py"
    ).is_file():
        return vendor
    # Legacy-Fallback (erster Prototyp)
    return here.parents[4] / "document-cration" / "gi_ps"


@lru_cache(maxsize=1)
def load_gi_ps() -> types.SimpleNamespace:
    """gi_ps laden und die Schriften registrieren, bevor die Berichte importieren."""
    if sys.version_info < (3, 13):
        raise RuntimeError("Die gi-ps-Berichte brauchen Python 3.13.")
    root = gi_ps_root()
    if not (root / "__pycache__" / "catalog.cpython-313.pyc").is_file():
        raise RuntimeError(f"gi_ps nicht gefunden: {root}")
    _ensure_package("gi_ps", root)
    for name in _PACKAGES:
        _ensure_package(f"gi_ps.{name}", root / name)
    for name in _BEFORE_FONTS:
        _load(name, root)
    _register_fonts(sys.modules["gi_ps.render.theme"])
    for name in _AFTER_FONTS:
        _load(name, root)
    _disable_suicide_gi_ps()
    return types.SimpleNamespace(
        items=sys.modules["gi_ps.catalog"].ITEMS,
        surveys_from_records=sys.modules["gi_ps.models"].surveys_from_records,
        labeled_surveys=sys.modules["gi_ps.scoring"].labeled_surveys,
        write_survey_pdf=sys.modules["gi_ps.render.survey_pdf"].write_survey_pdf,
        write_healthstatus_pdf=sys.modules["gi_ps.render.healthstatus_pdf"].write_healthstatus_pdf,
        write_screening_pdf=sys.modules["gi_ps.render.screening_pdf"].write_screening_pdf,
        write_summary_pdf=sys.modules["gi_ps.render.summary_pdf"].write_summary_pdf,
    )


def render_patient_reports(rows: list[dict[str, Any]], dest: Path) -> list[tuple[str, str]]:
    """Schreibt die Originalberichte. Liefert (Dateiname, Messzeitpunkt-Label)."""
    gi = load_gi_ps()
    surveys = gi.surveys_from_records(_records(rows, gi.items))
    if not surveys:
        return []
    written: list[tuple[str, str]] = []
    for survey, label in gi.labeled_surveys(surveys):
        gi.write_survey_pdf(dest / f"befragung-mz-{label}.pdf", survey, label)
        gi.write_healthstatus_pdf(dest / f"gesundheitsstatus-mz-{label}.pdf", survey, label)
        gi.write_screening_pdf(dest / f"screening-mz-{label}.pdf", survey, label)
        written.append((f"befragung-mz-{label}.pdf", label))
        written.append((f"gesundheitsstatus-mz-{label}.pdf", label))
        written.append((f"screening-mz-{label}.pdf", label))
    gi.write_summary_pdf(dest / "zusammenfassung.pdf", surveys)
    written.append(("zusammenfassung.pdf", ""))
    return written


def _records(rows: list[dict[str, Any]], items: Any) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in rows:
        cells = row.get("_cells")
        headers = row.get("_headers")
        if not isinstance(cells, list) or not isinstance(headers, list):
            continue
        if len(cells) <= 3 or len(headers) <= 3:
            continue
        if _norm_header(headers[1]) != "id" or _norm_header(headers[3]) != "messzeitpunkt":
            continue
        patient_number = _patient_number(cells[1])
        timepoint = _timepoint(cells[3])
        if patient_number is None or timepoint is None:
            continue
        answers: list[dict[str, Any]] = []
        for item in items:
            index = item.column - 1
            if index >= len(cells) or index < 0:
                continue
            question = headers[index] if index < len(headers) else ""
            answers.append({"item_id": item.key, "value": cells[index], "question": question})
        sequence = row.get("_sequence")
        records.append(
            {
                "patient_number": patient_number,
                "timepoint": timepoint,
                "sequence": int(sequence) if isinstance(sequence, int) else len(records) + 1,
                "answers": answers,
            }
        )
    return records


def _disable_suicide_gi_ps() -> None:
    """Zusammenfassung und Legacy-Bytecode: keine Suizid-Kopfzeile/-Auswertung."""
    import gi_ps.clinical as clinical
    import gi_ps.render.report_doc as report_doc

    report_doc.suicide_alert_for = lambda _survey: False  # type: ignore[attr-defined]

    def _empty_suicide_record(_surveys):  # noqa: ANN001
        return {
            "frage": "",
            "gi_ps_item": 55,
            "excel_spalte": 0,
            "ja_bei": [],
            "antworten": [],
        }

    clinical.suicide_record = _empty_suicide_record  # type: ignore[attr-defined]


def _register_fonts(theme: Any) -> None:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    pairs = (
        (Path(r"C:\Windows\Fonts\arial.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf")),
        (Path("/fonts/arial.ttf"), Path("/fonts/arialbd.ttf")),
    )
    for regular, bold in pairs:
        if regular.is_file() and bold.is_file():
            pdfmetrics.registerFont(TTFont("Body", str(regular)))
            pdfmetrics.registerFont(TTFont("Body-Bold", str(bold)))
            theme.FONT = "Body"
            theme.FONT_BOLD = "Body-Bold"
            pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold")
            return
    theme.register_fonts()


def _ensure_package(name: str, path: Path) -> None:
    mod = sys.modules.get(name)
    if mod is None:
        mod = types.ModuleType(name)
        sys.modules[name] = mod
    mod.__path__ = [str(path)]  # type: ignore[attr-defined]
    mod.__package__ = name


def _load(name: str, root: Path) -> None:
    fullname = f"gi_ps.{name}"
    parts = name.split(".")
    py = root.joinpath(*parts[:-1], parts[-1] + ".py")
    pyc = py.parent / "__pycache__" / f"{py.stem}.cpython-313.pyc"
    if py.is_file():
        code = compile(py.read_text(encoding="utf-8"), str(py), "exec")
    else:
        code = marshal.loads(pyc.read_bytes()[16:])  # noqa: S302
    mod = types.ModuleType(fullname)
    mod.__file__ = str(py)
    mod.__package__ = fullname.rpartition(".")[0]
    sys.modules[fullname] = mod
    parent = sys.modules.get(mod.__package__)
    if parent is not None:
        setattr(parent, parts[-1], mod)
    exec(code, mod.__dict__)  # noqa: S102


def _norm_header(value: Any) -> str:
    return _clean(value).casefold()


def _clean(value: Any) -> str:
    if value is None:
        return ""
    text = unicodedata.normalize("NFC", str(value)).replace("\ufeff", "")
    return " ".join(text.replace("\xa0", " ").split())


def _patient_number(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    text = str(value).strip()
    return text or None


def _timepoint(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    return None
