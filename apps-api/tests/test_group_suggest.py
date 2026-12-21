from __future__ import annotations

from datetime import UTC, datetime, timedelta

from prom_api.clinic.group_suggest import (
    DEFAULT_SIGNIFICANT_Z,
    suggest_group_for_patient,
)
from prom_api.deps import get_storage
from prom_api.models import CareGroup, MeasurementWave, Patient, SurveySession, utcnow
from tests.patient_helpers import patient_payload


def _wave(patient_id: str, number: int, wave_id: str) -> MeasurementWave:
    now = utcnow()
    return MeasurementWave(
        id=wave_id,
        patient_id=patient_id,
        wave_number=number,
        label=f"Welle {number}",
        access_code=f"CODE{number}ABCD",
        questionnaire_ids=["jipsi"],
        session_uuids=[],
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=3),
    )


def test_suggest_picks_group_with_matching_high_z():
    patient = Patient(
        id="p1",
        care_setting="stationaer",
        primary_diagnosis="F41.0",
    )
    groups = [
        CareGroup(
            id="g-schmerz",
            name="Gruppe Schmerzfokus",
            care_setting="stationaer",
            assignment_params=["schmerz", "funktion"],
        ),
        CareGroup(
            id="g-angst",
            name="Gruppe Angst",
            care_setting="stationaer",
            assignment_params=["angst"],
        ),
        CareGroup(
            id="g-tk",
            name="TK Allgemein",
            care_setting="tagesklinik_tk",
            assignment_params=["angst", "schmerz"],
        ),
    ]
    wave1 = _wave("p1", 1, "w1")
    session = SurveySession(
        uuid="s1",
        patient_id="p1",
        status="completed",
        wave_id="w1",
        questionnaire_id="jipsi",
        metrics={
            "domains": {
                "schmerz": {"z": 2.1, "band": "sehr auffällig"},
                "funktion": {"z": -2.0, "band": "sehr auffällig"},
                "angst": {"z": 0.4, "band": "unauffällig"},
            },
            "scores": {"schmerz_z": 2.1, "funktion_z": -2.0, "angst_z": 0.4},
        },
        completed_at=datetime(2026, 2, 1, tzinfo=UTC),
    )
    result = suggest_group_for_patient(patient, groups, [wave1], [session])
    assert result["available"] is True
    assert result["suggested_group_id"] == "g-schmerz"
    assert result["suggested_group_name"] == "Gruppe Schmerzfokus"
    assert result["score"] >= DEFAULT_SIGNIFICANT_Z
    assert {h["param_id"] for h in result["highlights"]} >= {"schmerz", "funktion"}
    assert "Gruppe Schmerzfokus" in result["reason_text"]
    assert "g-tk" not in {c["group_id"] for c in result["candidates"]}


def test_suggest_unavailable_without_completed_metrics():
    patient = Patient(id="p2", care_setting="stationaer")
    groups = [
        CareGroup(
            id="g1",
            name="G1",
            care_setting="stationaer",
            assignment_params=["angst"],
        )
    ]
    result = suggest_group_for_patient(patient, groups, [], [])
    assert result["available"] is False
    assert result["suggested_group_id"] is None
    assert "Welle 1 oder 2" in (result["message"] or "")


def test_api_group_suggestion(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            age=40,
            sex="f",
            primary_diagnosis="F32.1",
            care_setting="ambulant",
        ),
    )
    assert created.status_code == 201
    patient_id = created.json()["id"]
    moved = client.patch(
        f"/graph/patients/{patient_id}",
        headers=auth_headers,
        json={"care_setting": "stationaer"},
    )
    assert moved.status_code == 200

    group = client.post(
        "/admin/groups",
        headers=auth_headers,
        json={
            "name": "Gruppe Depressivität",
            "care_setting": "stationaer",
            "therapy_ids": [],
            "assignment_params": ["depressivitaet", "angst"],
        },
    )
    assert group.status_code == 201
    group_id = group.json()["id"]

    waves = client.get(f"/graph/patients/{patient_id}/waves", headers=auth_headers)
    assert waves.status_code == 200
    wave1 = next(w for w in waves.json() if w["wave_number"] == 1)

    bundle = get_storage()
    session = SurveySession(
        patient_id=patient_id,
        status="completed",
        wave_id=wave1["id"],
        questionnaire_id="jipsi",
        metrics={
            "domains": {
                "depression": {"z": 2.2, "band": "sehr auffällig"},
                "angst": {"z": 1.7, "band": "auffällig"},
            }
        },
        completed_at=utcnow(),
    )
    bundle.data.upsert_survey(session)
    wave_obj = bundle.data.get_wave(wave1["id"])
    assert wave_obj is not None
    wave_obj.session_uuids = list(dict.fromkeys([*wave_obj.session_uuids, session.uuid]))
    bundle.data.upsert_wave(wave_obj)

    sug = client.get(
        f"/graph/patients/{patient_id}/group-suggestion",
        headers=auth_headers,
    )
    assert sug.status_code == 200
    body = sug.json()
    assert body["available"] is True
    assert body["suggested_group_id"] == group_id
    assert "Depressivität" in body["reason_text"] or "Angst" in body["reason_text"]
