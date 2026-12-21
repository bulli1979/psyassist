"""PDFs je Patient: die gestalteten gi-ps-Berichte."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from prom_api.ingest.cases import response_key
from prom_api.ingest.gi_ps_pdf import render_patient_reports
from prom_api.storage import StorageBundle


def write_case_pdfs(
    storage: StorageBundle,
    rows: list[dict[str, Any]],
    links: dict[str, dict[str, str]],
) -> int:
    """Befragung, Gesundheitsstatus, Screening je Messzeitpunkt und die Zusammenfassung."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for index, row in enumerate(rows):
        link = links.get(response_key(row, index))
        if not link:
            continue
        grouped.setdefault(link["patient_id"], []).append(row)

    written = 0
    for pid, group in grouped.items():
        with tempfile.TemporaryDirectory() as folder:
            names = render_patient_reports(group, Path(folder))
            if not names:
                continue
            reports: dict[str, dict[str, str]] = {}
            summary_key = ""
            for name, label in names:
                key = _put(storage, pid, name, (Path(folder) / name).read_bytes())
                written += 1
                if name == "zusammenfassung.pdf":
                    summary_key = key
                    continue
                slot = reports.setdefault(label, {"messzeitpunkt": label})
                if name.startswith("befragung-"):
                    slot["befragung"] = key
                elif name.startswith("gesundheitsstatus-"):
                    slot["gesundheitsstatus"] = key
                elif name.startswith("screening-"):
                    slot["screening"] = key
        patient = storage.data.get_patient(pid)
        if patient is None:
            continue
        patient.profile["reports"] = sorted(
            reports.values(),
            key=lambda item: _sort_wave(str(item.get("messzeitpunkt") or "")),
        )
        if summary_key:
            patient.profile["zusammenfassung"] = summary_key
        storage.data.upsert_patient(patient)
    return written


def _put(storage: StorageBundle, pid: str, name: str, payload: bytes) -> str:
    key = f"{pid}/{name}"
    storage.documents.put(key, payload, "application/pdf")
    return key


def _sort_wave(value: str) -> tuple[int, str]:
    text = value
    number = ""
    for char in text:
        if char.isdigit():
            number += char
        else:
            break
    try:
        return (int(number), text)
    except ValueError:
        return (999, text)
