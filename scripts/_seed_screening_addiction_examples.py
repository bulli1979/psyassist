"""Aktive Aufnahme-Patienten: Screening zurücksetzen und mit MEDIEN3-Beispielen neu abschliessen."""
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
from prom_api.surveys.addiction_match import match_free_text  # noqa: E402

# Patienten in Aufnahme (discharged_at leer) — Nummer → Freitext MEDIEN3
SCENARIOS: list[tuple[str, str, str]] = [
    ("2013", "Hauptsächlich Fortnite an der Playstation und online zocken", "gaming"),
    ("2014", "Gehe öfters ins Casino und spiele an Spielautomaten", "gambling"),
    ("2015", "TikTok und Instagram, ständig am Smartphone scrollen", "social_media"),
    ("2012", "Viel Online Shopping bei Amazon und Shein", "shopping"),
    ("2011", "Joggen und Laufen, zweimal pro Woche Sport im Verein", "none"),
    ("2016", "Pokerabende mit Freunden und Sportwetten online", "gambling"),
]


def fake_screening_answers(rng: random.Random, medien3: str, *, _expected: str) -> dict:
    definition = resolve_questionnaire_definition("screening")
    out: dict = {}
    for item in definition.items:
        opts = list(item.options or [])
        if opts:
            out[item.id] = opts[rng.randrange(len(opts))].value
        elif item.type in {"number", "integer", "scale10"}:
            lo = int(item.min if item.min is not None else 0)
            hi = int(item.max if item.max is not None else 4)
            out[item.id] = rng.randint(lo, max(lo, hi))
        elif item.type == "text":
            out[item.id] = ""
        else:
            out[item.id] = 0
    out["MEDIEN3"] = medien3
    out["Sucht1"] = 1 if _expected != "none" else 0
    out["MEDIEN1"] = 3
    out["MEDIEN2"] = 3
    return out


def latest_screening_session(storage, patient_id: str):
    waves = sorted(
        storage.data.list_waves_for_patient(patient_id),
        key=lambda w: w.wave_number,
        reverse=True,
    )
    for wave in waves:
        for uid in wave.session_uuids:
            session = storage.data.get_survey(uid)
            if session and session.questionnaire_id == "screening":
                return session, wave.wave_number
    return None, None


def reset_and_complete_screening(
    storage, patient, medien3: str, expected: str, rng: random.Random
) -> dict:
    session, mz = latest_screening_session(storage, patient.id)
    if session is None:
        return {"patient_number": patient.patient_number, "error": "kein Screening"}

    answers = fake_screening_answers(rng, medien3, _expected=expected)
    session.answers = answers
    session.progress_index = len(answers)
    session.status = "completed"
    session.completed_at = utcnow()
    session.definition_version = resolve_questionnaire_definition("screening").version
    session.metrics = compute_metrics_for_questionnaire(
        "screening",
        answers,
        sex=patient.sex,
        age=patient.age,
    )
    storage.data.upsert_survey(session)
    try:
        generate_reports_after_session(storage, session.uuid)
    except Exception as exc:  # noqa: BLE001
        print("PDF_WARN", patient.patient_number, exc)

    match = session.metrics.get("addiction_free_text") or match_free_text(medien3)
    found = [m["id"] for m in match.get("matches") or []]
    return {
        "patient_number": patient.patient_number,
        "name": f"{patient.first_name} {patient.last_name}",
        "mz": mz,
        "medien3": medien3,
        "match_ids": found,
        "low_risk_only": match.get("low_risk_only"),
    }


def main() -> None:
    storage = get_storage()
    patients = [p for p in storage.data.list_patients() if p.discharged_at is None]
    by_number = {p.patient_number: p for p in patients}

    print("Aktive Patienten:", len(patients))
    results = []
    for number, text, expected in SCENARIOS:
        patient = by_number.get(number)
        if patient is None:
            print("SKIP", number, "nicht in Aufnahme gefunden")
            continue
        rng = random.Random(hash(number) % 10_000)
        row = reset_and_complete_screening(storage, patient, text, expected, rng)
        results.append(row)
        print(
            row.get("patient_number"),
            row.get("name"),
            "MZ",
            row.get("mz"),
            "→",
            row.get("match_ids") or "[]",
            "low_risk_only=",
            row.get("low_risk_only"),
        )

    if not results:
        print("Keine Beispiele geschrieben — zuerst _seed_six_stationaer.py ausführen?")
        return

    print("Fertig.", len(results), "Screenings neu erzeugt.")


if __name__ == "__main__":
    main()