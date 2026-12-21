"""6 stationäre Testpatienten in Gruppe 1, Bögen ausgefüllt, MZ3/4 teilweise fällig."""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta
from pathlib import Path

from prom_api.deps import get_storage
from prom_api.models import Patient, utcnow
from prom_api.questionnaires.loader import resolve_questionnaire_definition
from prom_api.reports.session_pdfs import generate_reports_after_session
from prom_api.scoring import compute_metrics_for_questionnaire
from prom_api.waves.provisioning import ensure_admission_waves, provision_waves_for_patient
from prom_api.waves.window import wave_window_state

GROUP1 = "c79a9166-87d6-4b1c-91dd-4cfea825fb92"
NOW = utcnow()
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


def _dt(days_ago: float) -> datetime:
    return NOW - timedelta(days=days_ago)


def _age(birth: date) -> int:
    today = NOW.date()
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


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


def complete_session(storage, session, answers: dict, when: datetime, patient) -> None:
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


def backdate_wave(storage, wave, valid_from: datetime, open_days: int = 4) -> None:
    wave.valid_from = valid_from
    wave.valid_until = valid_from + timedelta(days=open_days)
    storage.data.upsert_wave(wave)


def fill_wave(
    storage,
    patient,
    wave_number: int,
    when: datetime,
    rng: random.Random,
    *,
    make_reports: bool,
) -> list[str]:
    waves = {w.wave_number: w for w in storage.data.list_waves_for_patient(patient.id)}
    wave = waves.get(wave_number)
    if wave is None:
        return []
    done: list[str] = []
    for uuid in wave.session_uuids:
        session = storage.data.get_survey(uuid)
        if session is None or session.status == "completed":
            continue
        qid = session.questionnaire_id
        if not qid:
            continue
        complete_session(storage, session, fake_answers(qid, rng), when, patient)
        done.append(uuid)
        if make_reports and qid in REPORT_QIDS:
            try:
                generate_reports_after_session(storage, uuid)
            except Exception as exc:  # noqa: BLE001
                print("REPORT_WARN", qid, exc)
    return done


def remove_patient_by_number(storage, number: str) -> None:
    root: Path = storage.data.root
    existing = next((p for p in storage.data.list_patients() if p.patient_number == number), None)
    if existing is None:
        return
    pid = existing.id
    for wave in storage.data.list_waves_for_patient(pid):
        for uid in wave.session_uuids:
            path = root / "surveys" / f"{uid}.json"
            if path.exists():
                path.unlink()
        path = root / "waves" / f"{wave.id}.json"
        if path.exists():
            path.unlink()
        # wave code index cleanup happens lazily
    for session in storage.data.list_surveys_for_patient(pid):
        path = root / "surveys" / f"{session.uuid}.json"
        if path.exists():
            path.unlink()
    docs = root / "patients" / pid / "documents"
    if docs.exists():
        for p in docs.rglob("*"):
            if p.is_file():
                p.unlink()
    path = root / "patients" / f"{pid}.json"
    if path.exists():
        path.unlink()
    print("removed", number)


def make_patient(
    storage,
    *,
    number: str,
    first: str,
    last: str,
    sex: str,
    birth: str,
    admitted_ago_days: int,
    mz1_ago_days: int,
    complete_through: int,
    leave_open: int | None,
    rng: random.Random,
) -> dict:
    birth_date = date.fromisoformat(birth)
    patient = Patient(
        patient_number=number,
        external_ref=number,
        first_name=first,
        last_name=last,
        sex=sex,  # type: ignore[arg-type]
        care_setting="stationaer",
        group_id=GROUP1,
        birth_date=birth_date,
        age=_age(birth_date),
        primary_diagnosis="F32.1",
        diagnoses=["F32.1"],
        admitted_at=None,
        created_at=_dt(mz1_ago_days + 1),
    )
    storage.data.upsert_patient(patient)
    storage.graph.upsert_patient_node(patient)

    provision_waves_for_patient(storage, patient, wave_numbers={1})
    waves = {w.wave_number: w for w in storage.data.list_waves_for_patient(patient.id)}
    backdate_wave(storage, waves[1], _dt(mz1_ago_days))
    fill_wave(
        storage,
        patient,
        1,
        _dt(mz1_ago_days) + timedelta(hours=6),
        rng,
        make_reports=True,
    )

    patient.admitted_at = _dt(admitted_ago_days)
    storage.data.upsert_patient(patient)
    storage.graph.upsert_patient_node(patient)
    ensure_admission_waves(storage, patient)

    if complete_through >= 2:
        fill_wave(
            storage,
            patient,
            2,
            patient.admitted_at + timedelta(hours=8),
            rng,
            make_reports=True,
        )
    if complete_through >= 3:
        fill_wave(
            storage,
            patient,
            3,
            patient.admitted_at + timedelta(days=15),
            rng,
            make_reports=True,
        )
    if complete_through >= 4:
        fill_wave(
            storage,
            patient,
            4,
            patient.admitted_at + timedelta(days=36),
            rng,
            make_reports=True,
        )

    waves = sorted(storage.data.list_waves_for_patient(patient.id), key=lambda w: w.wave_number)
    open_info = []
    for w in waves:
        drafts = [
            s.questionnaire_id
            for uid in w.session_uuids
            for s in [storage.data.get_survey(uid)]
            if s and s.status != "completed"
        ]
        completed = sum(
            1
            for uid in w.session_uuids
            for s in [storage.data.get_survey(uid)]
            if s and s.status == "completed"
        )
        open_info.append(
            {
                "mz": w.wave_number,
                "from": w.valid_from.date().isoformat(),
                "until": w.valid_until.date().isoformat(),
                "state": wave_window_state(w, now=NOW),
                "completed": completed,
                "drafts": drafts,
                "target": w.wave_number == leave_open,
            }
        )
    return {
        "number": number,
        "name": f"{first} {last}",
        "admitted": patient.admitted_at.date().isoformat() if patient.admitted_at else None,
        "leave_open": leave_open,
        "waves": open_info,
    }


def main() -> None:
    storage = get_storage()
    g = storage.data.get_group(GROUP1)
    if g is None:
        raise SystemExit(f"Gruppe 1 fehlt: {GROUP1}")

    specs = [
        dict(
            number="2011",
            first="Jonas",
            last="Vogel",
            sex="m",
            birth="1988-03-12",
            admitted_ago_days=35,
            mz1_ago_days=42,
            complete_through=3,
            leave_open=4,
        ),
        dict(
            number="2012",
            first="Sara",
            last="Keller",
            sex="f",
            birth="1992-07-21",
            admitted_ago_days=36,
            mz1_ago_days=45,
            complete_through=3,
            leave_open=4,
        ),
        dict(
            number="2013",
            first="Tim",
            last="Brunner",
            sex="m",
            birth="1979-11-02",
            admitted_ago_days=14,
            mz1_ago_days=40,
            complete_through=2,
            leave_open=3,
        ),
        dict(
            number="2014",
            first="Nora",
            last="Meier",
            sex="f",
            birth="1985-01-30",
            admitted_ago_days=15,
            mz1_ago_days=41,
            complete_through=2,
            leave_open=3,
        ),
        dict(
            number="2015",
            first="Lea",
            last="Hoffmann",
            sex="f",
            birth="1995-05-08",
            admitted_ago_days=22,
            mz1_ago_days=43,
            complete_through=3,
            leave_open=None,
        ),
        dict(
            number="2016",
            first="Paul",
            last="Steiner",
            sex="m",
            birth="1975-09-18",
            admitted_ago_days=28,
            mz1_ago_days=50,
            complete_through=3,
            leave_open=None,
        ),
    ]

    for spec in specs:
        remove_patient_by_number(storage, spec["number"])

    results = []
    for i, spec in enumerate(specs):
        rng = random.Random(1000 + i)
        print("creating", spec["number"], "...")
        results.append(make_patient(storage, rng=rng, **spec))

    print("NOW", NOW.isoformat())
    due = 0
    for row in results:
        print("---")
        print(row["number"], row["name"], "Aufnahme", row["admitted"], "offen lassen MZ", row["leave_open"])
        for w in row["waves"]:
            if w["mz"] > 4:
                continue
            mark = " << DRÁN" if w["target"] and w["state"] == "open" and w["drafts"] else ""
            if mark:
                due += 1
            print(
                f"  MZ{w['mz']} {w['from']}→{w['until']} [{w['state']}] "
                f"done={w['completed']} drafts={w['drafts'] or '-'}{mark}"
            )
    print("DUE_COUNT", due)


if __name__ == "__main__":
    main()
