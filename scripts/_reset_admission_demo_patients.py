"""Demo-Patienten: Wellen/Sessions leeren, Aufnahme gestern, offene Bögen bei Aufnahme (MZ2)."""
from __future__ import annotations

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
from prom_api.waves.plan import load_wave_plan  # noqa: E402
from prom_api.waves.provisioning import ensure_admission_waves, provision_waves_for_patient  # noqa: E402
from prom_api.waves.window import wave_window_state  # noqa: E402

TARGET_NUMBERS = ("1008", "1009", "1010", "2001", "2002")
NOW = utcnow()
ADMITTED = (NOW - timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)


def _open_days(storage, patient) -> int:
    plan = load_wave_plan(storage, seed=True, care_setting=patient.care_setting or "stationaer")
    return int(plan.open_days or 4)


def _clear_waves_and_surveys(storage, patient) -> None:
    root = storage.data.root
    pid = patient.id
    for wave in list(storage.data.list_waves_for_patient(pid)):
        for uid in wave.session_uuids:
            path = root / "surveys" / f"{uid}.json"
            if path.exists():
                path.unlink()
        path = root / "waves" / f"{wave.id}.json"
        if path.exists():
            path.unlink()
    for session in storage.data.list_surveys_for_patient(pid):
        path = root / "surveys" / f"{session.uuid}.json"
        if path.exists():
            path.unlink()
    patient.profile.pop("reports", None)
    patient.profile.pop("zusammenfassung", None)
    storage.data.upsert_patient(patient)
    try:
        doc_root = storage.documents.root / pid
        if doc_root.exists():
            for file in doc_root.rglob("*"):
                if file.is_file():
                    file.unlink()
    except Exception:  # noqa: BLE001
        pass


def _reset_sessions_draft(storage, wave) -> int:
    count = 0
    for uid in wave.session_uuids:
        session = storage.data.get_survey(uid)
        if session is None:
            continue
        session.status = "draft"
        session.answers = {}
        session.progress_index = 0
        session.metrics = {}
        session.completed_at = None
        storage.data.upsert_survey(session)
        count += 1
    return count


def reset_patient(storage, patient) -> dict:
    _clear_waves_and_surveys(storage, patient)
    patient.admitted_at = ADMITTED
    patient.discharged_at = None
    patient.discharge_notes = None
    storage.data.upsert_patient(patient)
    storage.graph.upsert_patient_node(patient)

    open_days = _open_days(storage, patient)
    provision_waves_for_patient(storage, patient, wave_numbers={1})
    waves = {w.wave_number: w for w in storage.data.list_waves_for_patient(patient.id)}
    mz1 = waves.get(1)
    if mz1:
        mz1.valid_from = ADMITTED - timedelta(days=10)
        mz1.valid_until = ADMITTED - timedelta(days=1)
        storage.data.upsert_wave(mz1)
        _reset_sessions_draft(storage, mz1)

    ensure_admission_waves(storage, patient)
    waves = {w.wave_number: w for w in storage.data.list_waves_for_patient(patient.id)}
    mz2 = waves.get(2)
    drafts_mz2 = 0
    if mz2:
        mz2.valid_from = ADMITTED
        mz2.valid_until = ADMITTED + timedelta(days=open_days)
        storage.data.upsert_wave(mz2)
        drafts_mz2 = _reset_sessions_draft(storage, mz2)
        for n in (3, 4, 5, 6):
            w = waves.get(n)
            if w and w.valid_from < ADMITTED + timedelta(days=1):
                w.valid_from = ADMITTED + timedelta(days=max(14, n * 10))
                w.valid_until = w.valid_from + timedelta(days=open_days)
                storage.data.upsert_wave(w)

    mz2_state = wave_window_state(mz2, now=NOW) if mz2 else "no_wave"
    return {
        "number": patient.patient_number,
        "name": f"{patient.first_name} {patient.last_name}".strip(),
        "admitted": ADMITTED.date().isoformat(),
        "mz2_open": mz2_state == "open",
        "mz2_drafts": drafts_mz2,
        "mz2_code": mz2.access_code if mz2 else None,
    }


def main() -> None:
    storage = get_storage()
    by_number = {p.patient_number: p for p in storage.data.list_patients()}
    print("Aufnahme (Demo):", ADMITTED.isoformat())
    for number in TARGET_NUMBERS:
        patient = by_number.get(number)
        if patient is None:
            print("SKIP", number, "nicht gefunden")
            continue
        row = reset_patient(storage, patient)
        print(
            row["number"],
            row["name"],
            "Aufnahme",
            row["admitted"],
            "MZ2",
            "offen" if row["mz2_open"] else "zu",
            f"({row['mz2_drafts']} Bögen)",
            "Code",
            row["mz2_code"],
        )
    print("Fertig.")


if __name__ == "__main__":
    main()