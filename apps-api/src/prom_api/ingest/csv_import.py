"""CSV-Import für Excel-/Legacy-Exporte (UTF-8, ; oder ,).

Primäre Laufzeit-Quelle ist die Survey-App (local_db). CSV bleibt für
einmalige Migrationen / Demo-Uploads.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

from prom_api.ingest.responses import responses_to_documents
from prom_api.scoring import coerce_number

# Spaltenmap historisch aus gi-ps-/Excel-Exporten (Dateiname unverändert)
_MAP_PATH = Path(__file__).resolve().parent.parent / "data" / "limesurvey_csv_column_map.json"
_WS = re.compile(r"\s+")
_UNSAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")
_MULTI_DASH = re.compile(r"-{2,}")
_UMLAUT = str.maketrans(
    {
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "ß": "ss",
        "Ä": "AE",
        "Ö": "OE",
        "Ü": "UE",
        "ẞ": "SS",
    }
)


@lru_cache(maxsize=1)
def load_column_map() -> dict[str, Any]:
    return json.loads(_MAP_PATH.read_text(encoding="utf-8"))


def _norm_header(value: str) -> str:
    return _WS.sub(" ", str(value or "").strip())


def detect_delimiter(sample: str) -> str:
    """Excel DE oft ';', sonst ',' — anhand der Kopfzeile."""
    first = sample.splitlines()[0] if sample else ""
    if first.count(";") >= first.count(",") and first.count(";") > 0:
        return ";"
    return ","


def safe_id_part(value: str, *, limit: int = 80) -> str:
    """Dateinamen und Zeilen-IDs auf das Storage-Segment bringen (kein Ü, kein Leerzeichen)."""
    text = str(value or "").translate(_UMLAUT)
    text = _UNSAFE_ID.sub("-", text)
    text = _MULTI_DASH.sub("-", text).strip("-._")
    if not text:
        text = "x"
    return text[:limit]


def _put_mapped(mapped: dict[str, Any], header: str, code: str, decoded: Any) -> None:
    """Sortierung bleibt die Zeilen-ID; eine zweite Spalte ID ist die Person."""
    name = _norm_header(header).lstrip("\ufeff").casefold()
    if code == "id" and "id" in mapped:
        if name == "sortierung":
            mapped.setdefault("patient_id", mapped["id"])
            mapped["id"] = decoded
            return
        mapped["patient_id"] = decoded
        return
    mapped[code] = decoded


def map_header(header: str, label_to_code: dict[str, str]) -> str | None:
    h = _norm_header(header)
    if not h:
        return None
    if h in label_to_code:
        return label_to_code[h]
    # BOM / Excel-Artefakte
    if h.lstrip("\ufeff") in label_to_code:
        return label_to_code[h.lstrip("\ufeff")]
    # Codes ohne Map-Eintrag (z. B. zusätzliche Spalten) durchreichen
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", h):
        return h
    return None


def _clean_header(value: str | None) -> str:
    text = unicodedata.normalize("NFC", str(value or "")).replace("\ufeff", "")
    return " ".join(text.replace("\xa0", " ").split())


def _excel_cell(raw: Any) -> Any:
    """Leere Zellen wie Excel als None, Zahlen als int/float, sonst Text."""
    if raw is None:
        return None
    text = str(raw).strip()
    if text == "" or text.lower() in {"na", "n/a", "null", "#null!", "#nv"}:
        return None
    num = coerce_number(text)
    if num is None:
        return text
    return int(num) if num == int(num) else num


def decode_cell(code: str, raw: Any, value_maps: dict[str, dict[str, Any]]) -> Any:
    if raw is None:
        return None
    text = str(raw).strip()
    if text == "" or text.lower() in {"na", "n/a", "null", "#null!", "#nv"}:
        return None
    num = coerce_number(text)
    if num is not None:
        return int(num) if num == int(num) else num
    vmap = value_maps.get(code) or {}
    if text in vmap:
        return vmap[text]
    # leichte Normalisierung
    key = _norm_header(text)
    if key in vmap:
        return vmap[key]
    return text


def rows_from_csv_text(
    text: str, *, column_map: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    cmap = column_map or load_column_map()
    label_to_code: dict[str, str] = dict(cmap.get("label_to_code") or {})
    value_maps: dict[str, dict[str, Any]] = dict(cmap.get("value_maps") or {})
    delim = detect_delimiter(text)
    reader = csv.DictReader(text.splitlines(), delimiter=delim)
    if not reader.fieldnames:
        return []

    header_map: dict[str, str] = {}
    for raw_h in reader.fieldnames:
        code = map_header(raw_h or "", label_to_code)
        if code:
            header_map[raw_h] = code

    headers = [_clean_header(name) for name in reader.fieldnames]
    rows: list[dict[str, Any]] = []
    for sequence, row in enumerate(reader, start=1):
        mapped: dict[str, Any] = {}
        for raw_h, val in row.items():
            if raw_h not in header_map:
                continue
            code = header_map[raw_h]
            decoded = decode_cell(code, val, value_maps)
            if decoded is None:
                continue
            _put_mapped(mapped, raw_h, code, decoded)
        if not mapped:
            continue
        mapped["_headers"] = headers
        mapped["_cells"] = [_excel_cell(row.get(name)) for name in reader.fieldnames]
        mapped["_sequence"] = sequence
        rows.append(mapped)
    return rows


def decode_csv_bytes(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def load_csv_responses(path: Path) -> list[dict[str, Any]]:
    return rows_from_csv_text(decode_csv_bytes(path.read_bytes()))


def documents_from_responses(
    filename: str,
    responses: list[dict[str, Any]],
    *,
    survey_id: str = "csv",
) -> list[dict[str, Any]]:
    stem = safe_id_part(Path(filename).stem or "upload")
    docs = responses_to_documents(responses, survey_id=survey_id)
    for doc in docs:
        doc["source"] = "upload"
        doc["file"] = Path(filename).name
        rid = safe_id_part(str(doc.get("response_id") or doc.get("id") or "0"), limit=40)
        doc_id = f"csv-{stem}-{rid}"
        if len(doc_id) > 128:
            doc_id = doc_id[:128].rstrip("-._")
        doc["id"] = doc_id
    return docs


def csv_bytes_to_documents(
    filename: str,
    raw: bytes,
    *,
    survey_id: str = "csv",
) -> list[dict[str, Any]]:
    return documents_from_responses(
        filename,
        rows_from_csv_text(decode_csv_bytes(raw)),
        survey_id=survey_id,
    )


def csv_file_to_documents(
    path: Path,
    *,
    survey_id: str = "csv",
) -> list[dict[str, Any]]:
    docs = csv_bytes_to_documents(path.name, path.read_bytes(), survey_id=survey_id)
    for doc in docs:
        doc["source"] = "local_files"
    return docs
