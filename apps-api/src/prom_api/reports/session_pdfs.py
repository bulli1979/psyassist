"""PDF-Berichte nach Survey-Abschluss (gi_ps-Layout wie Beispieldokumente).

Regeln:
- Jeder ausgefüllte Nicht-Screening-Bogen → Befragungs-PDF (+ Gesundheitsstatus bei PROMIS/jipsi)
- Screening ausgefüllt → Screening-PDF
- Nach jeder Runde (Abschluss) → Zusammenfassung über alle Messzeitpunkte neu
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Any

from prom_api.clinic.norms_demographics import session_norms_inputs, store_respondent_demographics
from prom_api.clinic.patient_record import joined_diagnosis
from prom_api.ingest.gi_ps_pdf import load_gi_ps
from prom_api.models import SurveySession
from prom_api.reports.instrument_pdfs import INSTRUMENT_PDFS, WRITERS
from prom_api.reports.item_map import map_answers_to_gi_ps, patient_frame_answers
from prom_api.storage import StorageBundle

logger = logging.getLogger(__name__)


def generate_reports_after_session(storage: StorageBundle, session_uuid: str) -> dict[str, Any]:
    """Synchroner Worker: PDFs für betroffene Welle + Zusammenfassung neu schreiben."""
    session = storage.data.get_survey(session_uuid)
    if session is None or session.status != "completed":
        return {"status": "skipped", "reason": "session missing or not completed"}
    patient = storage.data.get_patient(session.patient_id)
    if patient is None:
        return {"status": "skipped", "reason": "patient missing"}

    waves = {w.id: w for w in storage.data.list_waves_for_patient(patient.id)}
    surveys = [
        s for s in storage.data.list_surveys_for_patient(patient.id) if s.status == "completed"
    ]
    if not surveys:
        return {"status": "skipped", "reason": "no completed surveys"}

    wave_sessions: dict[tuple[int, int], list[SurveySession]] = {}
    wave_by_key: dict[tuple[int, int], Any] = {}
    for s in surveys:
        wave = waves.get(s.wave_id or "")
        if wave is None:
            continue
        key = (int(getattr(wave, "treatment_number", 1) or 1), int(wave.wave_number))
        wave_sessions.setdefault(key, []).append(s)
        wave_by_key[key] = wave

    if not wave_sessions:
        # Sessions ohne Welle (Legacy-Deeplink): eine synthetische Runde B1-MZ1
        wave_sessions[(1, 1)] = surveys

    frame = patient_frame_answers(
        care_setting=patient.care_setting,
        primary_diagnosis=joined_diagnosis(patient, "primary", patient.primary_diagnosis),
        secondary_organic=joined_diagnosis(
            patient, "secondary_organic", patient.secondary_diagnosis_organic
        ),
        secondary_psychic=joined_diagnosis(
            patient, "secondary_psychic", patient.secondary_diagnosis_psychic
        ),
        age=patient.age,
        sex=patient.sex,
    )
    patient_number = str(patient.patient_number or patient.external_ref or patient.id)

    records: list[dict[str, Any]] = []
    wave_meta: dict[str, dict[str, bool]] = {}
    for key in sorted(wave_sessions):
        treatment_number, wave_number = key
        code = f"B{treatment_number}-MZ{wave_number}"
        merged: dict[str, Any] = dict(frame)
        has_prom = False
        has_screening = False
        for s in wave_sessions[key]:
            mapped = map_answers_to_gi_ps(s.answers or {})
            merged.update(mapped)
            qid = (s.questionnaire_id or "").casefold()
            if qid == "screening" or any(k.startswith("c01") for k in mapped):
                has_screening = True
            if qid != "screening" and any(
                k.startswith("c006")
                or k.startswith("c007")
                or k.startswith("c008")
                or k.startswith("c009")
                for k in mapped
            ):
                has_prom = True
            elif qid and qid != "screening":
                has_prom = True
        records.append(
            {
                "patient_number": patient_number,
                # gi_ps erwartet numerische Messzeitpunkte; code bleibt für Report-Slots (B1-MZn).
                "timepoint": wave_number,
                "sequence": treatment_number * 100 + wave_number,
                "answers": merged,
            }
        )
        wave_meta[code] = {"prom": has_prom, "screening": has_screening}

    try:
        gi = load_gi_ps()
        surveys_model = gi.surveys_from_records(records)
    except Exception as exc:  # noqa: BLE001
        logger.exception("gi_ps Laden/Records fehlgeschlagen: %s", exc)
        return {"status": "error", "reason": str(exc)}

    if not surveys_model:
        return {"status": "skipped", "reason": "gi_ps produced no surveys"}

    written_files: list[str] = []
    reports: dict[str, dict[str, str]] = {
        str(item.get("messzeitpunkt")): dict(item)
        for item in (patient.profile.get("reports") or [])
        if isinstance(item, dict) and item.get("messzeitpunkt") is not None
    }

    with tempfile.TemporaryDirectory() as folder:
        dest = Path(folder)
        labeled = list(gi.labeled_surveys(surveys_model))
        for survey, label in labeled:
            mz = str(label)
            meta = wave_meta.get(mz, {"prom": True, "screening": False})
            # Legacy-Nummern → B1-MZn
            if mz.isdigit() and f"B1-MZ{mz}" in wave_meta:
                mz = f"B1-MZ{mz}"
                meta = wave_meta[mz]
            slot = reports.setdefault(mz, {"messzeitpunkt": mz})
            sessions_for_mz: list[SurveySession] = []
            for key, sess_list in wave_sessions.items():
                code = f"B{key[0]}-MZ{key[1]}"
                if code == mz or (mz.isdigit() and key == (1, int(mz))):
                    sessions_for_mz = sess_list
                    break
            if meta.get("prom"):
                name_b = f"befragung-mz-{mz}.pdf"
                gi.write_survey_pdf(dest / name_b, survey, label)
                slot["befragung"] = _put(storage, patient.id, name_b, (dest / name_b).read_bytes())
                written_files.append(name_b)
                name_g = f"gesundheitsstatus-mz-{mz}.pdf"
                gi.write_healthstatus_pdf(dest / name_g, survey, label)
                slot["gesundheitsstatus"] = _put(
                    storage, patient.id, name_g, (dest / name_g).read_bytes()
                )
                written_files.append(name_g)
            if meta.get("screening"):
                name_s = f"screening-mz-{mz}.pdf"
                addiction_block = _screening_addiction_metrics(sessions_for_mz)
                gi.write_screening_pdf(
                    dest / name_s,
                    survey,
                    label,
                    addiction_free_text=addiction_block,
                )
                slot["screening"] = _put(storage, patient.id, name_s, (dest / name_s).read_bytes())
                written_files.append(name_s)

            written_files.extend(
                _write_instrument_pdfs(
                    storage,
                    patient=patient,
                    patient_number=patient_number,
                    mz_label=mz,
                    sessions=sessions_for_mz,
                    dest=dest,
                    slot=slot,
                )
            )

        # Zusammenfassung immer neu über alle vorliegenden Runden
        summary_name = "zusammenfassung.pdf"
        gi.write_summary_pdf(dest / summary_name, surveys_model)
        summary_key = _put(storage, patient.id, summary_name, (dest / summary_name).read_bytes())
        written_files.append(summary_name)

    patient.profile["reports"] = sorted(
        reports.values(),
        key=lambda item: _sort_wave(str(item.get("messzeitpunkt") or "")),
    )
    patient.profile["zusammenfassung"] = summary_key
    storage.data.upsert_patient(patient)
    storage.graph.upsert_patient_node(patient)

    return {
        "status": "ok",
        "patient_id": patient.id,
        "files": written_files,
        "waves": sorted(wave_meta.keys()),
    }


def _write_instrument_pdfs(
    storage: StorageBundle,
    *,
    patient: Any,
    patient_number: str,
    mz_label: str,
    sessions: list[SurveySession],
    dest: Path,
    slot: dict[str, str],
) -> list[str]:
    written: list[str] = []
    mz = str(mz_label)
    by_qid = {
        (s.questionnaire_id or "").casefold(): s
        for s in sessions
        if s.status == "completed" and (s.questionnaire_id or "").casefold() in INSTRUMENT_PDFS
    }
    for qid in INSTRUMENT_PDFS:
        session = by_qid.get(qid)
        if session is None:
            continue
        writer = WRITERS[qid]
        name = f"{qid}-mz-{mz}.pdf"
        path = dest / name
        kwargs: dict[str, Any] = {"patient_label": patient_number, "mz": mz}
        if qid == "scl_k9":
            if session.respondent_age is None:
                store_respondent_demographics(session, patient)
                storage.data.upsert_survey(session)
            sex_norms, age_norms = session_norms_inputs(session, patient)
            kwargs["sex"] = sex_norms
            kwargs["age"] = age_norms
        try:
            writer(path, session, **kwargs)
        except Exception:  # noqa: BLE001
            logger.exception("Instrument-PDF %s fehlgeschlagen", name)
            continue
        slot[qid] = _put(storage, patient.id, name, path.read_bytes())
        written.append(name)
    return written


def _screening_addiction_metrics(sessions: list[SurveySession]) -> dict[str, Any] | None:
    for session in sessions:
        if (session.questionnaire_id or "").casefold() != "screening":
            continue
        block = (session.metrics or {}).get("addiction_free_text")
        if isinstance(block, dict) and (block.get("raw_text") or block.get("matches")):
            return block
    return None


def _put(storage: StorageBundle, pid: str, name: str, payload: bytes) -> str:
    key = f"{pid}/{name}"
    storage.documents.put(key, payload, "application/pdf")
    return key


def _sort_wave(value: str) -> tuple[int, str]:
    number = ""
    for char in value:
        if char.isdigit():
            number += char
        else:
            break
    try:
        return (int(number), value)
    except ValueError:
        return (999, value)
