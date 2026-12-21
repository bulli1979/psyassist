"""Messwerte für den Listenexport, ohne Name und Geburtsdatum."""

from __future__ import annotations

from typing import Any

from prom_api.models import Patient
from prom_api.storage import StorageBundle


def measurement_rows(storage: StorageBundle, patients: list[Patient]) -> list[dict[str, Any]]:
    """Eine Zeile je abgeschlossenem Bogen. Dieselbe Patienten-ID kann mehrfach stehen."""
    rows: list[dict[str, Any]] = []
    for patient in patients:
        waves = {wave.id: wave for wave in storage.data.list_waves_for_patient(patient.id)}
        for session in storage.data.list_surveys_for_patient(patient.id):
            if session.status != "completed":
                continue
            wave = waves.get(session.wave_id or "")
            completed = session.completed_at.isoformat() if session.completed_at else None
            rows.append(
                {
                    "patient_id": patient.id,
                    "patient_number": patient.patient_number,
                    "wave_number": wave.wave_number if wave else None,
                    "wave_label": wave.label if wave else "",
                    "questionnaire_id": session.questionnaire_id,
                    "completed_at": completed,
                    "scores": _scalar_scores(session.metrics),
                }
            )
    rows.sort(key=_row_sort)
    return rows


def _scalar_scores(metrics: dict[str, Any] | None) -> dict[str, int | float | str]:
    raw = (metrics or {}).get("scores") or {}
    scores: dict[str, int | float | str] = {}
    for key, value in raw.items():
        if isinstance(value, bool) or value is None or value == "":
            continue
        if isinstance(value, int | float | str):
            scores[str(key)] = value
    return scores


def _row_sort(row: dict[str, Any]) -> tuple[str, int, str]:
    number = str(row.get("patient_number") or row.get("patient_id") or "")
    wave = row.get("wave_number")
    wave_number = wave if isinstance(wave, int) else 999
    questionnaire = str(row.get("questionnaire_id") or "")
    return (number, wave_number, questionnaire)
