"""Alle Patienten in Behandlung: Wellen, Sessions, PDFs löschen und Fragebögen neu anlegen."""
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
_REPO = _SCRIPT.parents[1]
_api_src = _REPO / "apps-api" / "src"
if _api_src.is_dir():
    sys.path.insert(0, str(_api_src))

from prom_api.deps import get_storage  # noqa: E402
from prom_api.models import utcnow  # noqa: E402
from prom_api.waves.provisioning import (  # noqa: E402
    ensure_admission_waves,
    provision_waves_for_patient,
)
from prom_api.waves.window import wave_window_state  # noqa: E402

NOW = utcnow()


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


def _count_draft_sessions(storage, patient) -> tuple[int, int]:
    drafts = 0
    total = 0
    for session in storage.data.list_surveys_for_patient(patient.id):
        total += 1
        if session.status == "draft":
            drafts += 1
    return drafts, total


def reset_questionnaires(storage, patient) -> dict:
    tx = max(1, int(patient.current_treatment_number or 1))
    _clear_waves_and_surveys(storage, patient)
    storage.graph.upsert_patient_node(patient)

    provision_waves_for_patient(
        storage,
        patient,
        wave_numbers={1},
        treatment_number=tx,
    )
    if patient.admitted_at is not None:
        ensure_admission_waves(storage, patient)

    waves = {w.wave_number: w for w in storage.data.list_waves_for_patient(patient.id) if w.treatment_number == tx}
    open_waves: list[str] = []
    for n, wave in sorted(waves.items()):
        state = wave_window_state(wave, now=NOW)
        if state == "open":
            open_waves.append(f"MZ{n}")

    drafts, total = _count_draft_sessions(storage, patient)
    open_code = None
    mz2 = waves.get(2)
    if mz2 and wave_window_state(mz2, now=NOW) == "open":
        open_code = mz2.access_code

    return {
        "number": patient.patient_number or patient.id[:8],
        "name": f"{patient.first_name or ''} {patient.last_name or ''}".strip() or "—",
        "treatment": tx,
        "sessions": total,
        "drafts": drafts,
        "open_waves": open_waves,
        "mz2_code": open_code,
    }


def main() -> None:
    storage = get_storage()
    in_treatment = [p for p in storage.data.list_patients() if p.discharged_at is None]
    if not in_treatment:
        print("Keine Patienten in Behandlung.")
        return
    print(f"Zurücksetzen: {len(in_treatment)} Patient(en), Stand {NOW.isoformat()}")
    for patient in sorted(in_treatment, key=lambda p: (p.patient_number or "", p.last_name or "")):
        row = reset_questionnaires(storage, patient)
        open_label = ", ".join(row["open_waves"]) if row["open_waves"] else "—"
        print(
            row["number"],
            row["name"],
            f"B{row['treatment']}",
            f"{row['drafts']}/{row['sessions']} Bögen (Entwurf)",
            "offen:",
            open_label,
            ("Code " + row["mz2_code"]) if row["mz2_code"] else "",
        )
    print("Fertig.")


if __name__ == "__main__":
    main()