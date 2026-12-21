"""Alle gespeicherten PDF-Berichte neu erzeugen (z. B. nach Layout-Änderungen)."""
from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_api_src = _REPO / "apps-api" / "src"
if _api_src.is_dir():
    sys.path.insert(0, str(_api_src))

from prom_api.deps import get_storage  # noqa: E402
from prom_api.reports.session_pdfs import generate_reports_after_session  # noqa: E402


def main() -> None:
    storage = get_storage()
    patients = storage.data.list_patients()
    ok = 0
    skip = 0
    err = 0
    for patient in patients:
        sessions = [
            s
            for s in storage.data.list_surveys_for_patient(patient.id)
            if s.status == "completed"
        ]
        if not sessions:
            skip += 1
            continue
        sessions.sort(key=lambda s: (s.completed_at or "", s.uuid))
        trigger = sessions[-1]
        result = generate_reports_after_session(storage, trigger.uuid)
        status = result.get("status")
        label = patient.patient_number or patient.external_ref or patient.id
        if status == "ok":
            ok += 1
            print(label, "OK", len(result.get("files") or []), "Dateien")
        else:
            err += 1
            print(label, status, result.get("reason"))
    print(f"Fertig: {ok} neu, {skip} ohne Befragung, {err} Fehler.")


if __name__ == "__main__":
    main()