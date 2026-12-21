"""Testpatienten: abgeschlossene MZ1+MZ2 befüllen und PDF-Berichte neu schreiben."""
from __future__ import annotations

import random
import sys
from datetime import timedelta
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
_REPO = _SCRIPT.parents[1]
_api_src = _REPO / "apps-api" / "src"
if _api_src.is_dir():
    sys.path.insert(0, str(_api_src))

from prom_api.deps import get_storage  # noqa: E402
from prom_api.models import utcnow  # noqa: E402
from prom_api.questionnaires.loader import resolve_questionnaire_definition  # noqa: E402
from prom_api.reports.session_pdfs import generate_reports_after_session  # noqa: E402
from prom_api.scoring import compute_metrics_for_questionnaire  # noqa: E402

TARGET_NUMBERS = (
    "1008",
    "1009",
    "1010",
    "2001",
    "2002",
    "2011",
    "2012",
    "2013",
    "2014",
    "2015",
    "2016",
)
REPORT_QIDS = {
    "jipsi",
    "screening",
    "ace_d",
    "ebi",
    "scl_k9",
    "opd_sf",
    "pds_icd11",
    "lpfs_bf",
}


def fake_answers(qid: str, rng: random.Random) -> dict:
    definition = resolve_questionnaire_definition(qid)
    out: dict = {}
    for item in definition.items:
        opts = list(item.options or [])
        if opts:
            out[item.id] = opts[rng.randrange(len(opts))].value
            continue
        if item.type in {"number", "integer", "scale10"}:
            lo = int(item.min if item.min is not None else 0)
            hi = int(item.max if item.max is not None else 10)
            if hi < lo:
                hi = lo
            out[item.id] = rng.randint(lo, hi)
            continue
        if item.type == "text":
            out[item.id] = "Testdaten"
            continue
        out[item.id] = 0
    if qid == "ace_d":
        for key in ("ACE2", "ACE4", "ACE9"):
            out[key] = 1
        for key in ("ACE1", "ACE3", "ACE5", "ACE6", "ACE7", "ACE8", "ACE10"):
            out[key] = 0
    if qid == "ebi":
        for i, key in enumerate(["EBI1", "EBI2", "EBI3", "EBI4", "EBI5", "EBI6"]):
            out[key] = 28 + i * 9
    if qid == "screening":
        out["MEDIEN3"] = "Fortnite und Playstation zocken"
    return out


def complete_session(storage, session, answers: dict, when, patient) -> None:
    definition = resolve_questionnaire_definition(session.questionnaire_id)
    session.answers = answers
    session.progress_index = len(answers)
    session.status = "completed"
    session.completed_at = when
    session.definition_version = definition.version
    from prom_api.clinic.norms_demographics import (
        session_norms_inputs,
        store_respondent_demographics,
    )

    store_respondent_demographics(session, patient)
    sex_norms, age_norms = session_norms_inputs(session, patient)
    session.metrics = compute_metrics_for_questionnaire(
        session.questionnaire_id,
        answers,
        sex=sex_norms,
        age=age_norms,
    )
    storage.data.upsert_survey(session)


def fill_wave(storage, patient, wave_number: int, when, rng: random.Random) -> str | None:
    waves = {w.wave_number: w for w in storage.data.list_waves_for_patient(patient.id)}
    wave = waves.get(wave_number)
    if wave is None:
        return None
    last_uuid: str | None = None
    for uid in wave.session_uuids:
        session = storage.data.get_survey(uid)
        if session is None or session.status == "completed":
            last_uuid = uid
            continue
        qid = session.questionnaire_id
        if not qid:
            continue
        complete_session(storage, session, fake_answers(qid, rng), when, patient)
        last_uuid = uid
    return last_uuid


def restore_patient(storage, patient, rng: random.Random) -> dict:
    admitted = patient.admitted_at or (utcnow() - timedelta(days=1))
    mz1_when = admitted - timedelta(days=8)
    mz2_when = admitted + timedelta(hours=6)
    last = fill_wave(storage, patient, 1, mz1_when, rng)
    last = fill_wave(storage, patient, 2, mz2_when, rng) or last
    if last is None:
        sessions = [s for s in storage.data.list_surveys_for_patient(patient.id) if s.status == "completed"]
        if not sessions:
            return {"number": patient.patient_number, "status": "skipped", "reason": "keine Wellen"}
        sessions.sort(key=lambda s: s.completed_at or "")
        last = sessions[-1].uuid
    result = generate_reports_after_session(storage, last)
    reports = storage.data.get_patient(patient.id).profile.get("reports") or []
    return {
        "number": patient.patient_number,
        "name": f"{patient.first_name} {patient.last_name}".strip(),
        "status": result.get("status"),
        "files": len(result.get("files") or []),
        "waves_in_profile": len(reports),
    }


def main() -> None:
    storage = get_storage()
    by_number = {p.patient_number: p for p in storage.data.list_patients()}
    for i, number in enumerate(TARGET_NUMBERS):
        patient = by_number.get(number)
        if patient is None:
            print("SKIP", number)
            continue
        rng = random.Random(8000 + i)
        row = restore_patient(storage, patient, rng)
        print(row["number"], row.get("name", ""), row["status"], "PDFs", row.get("files"), "Wellen", row.get("waves_in_profile"))
    print("Fertig.")


if __name__ == "__main__":
    main()