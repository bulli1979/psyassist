from __future__ import annotations

from datetime import UTC, datetime, timedelta

from tests.patient_helpers import patient_payload


def test_create_list_get_patch_patient(client, auth_headers):
    r = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            patient_number="P-9",
            age=55,
            sex="m",
            primary_diagnosis="K50.0",
            medications=[{"name": "Aza", "dose": "50mg"}],
        ),
    )
    assert r.status_code == 201
    pid = r.json()["id"]
    assert r.json()["patient_number"] == "P-9"
    assert r.json()["is_admitted"] is False
    assert len(r.json()["waves"]) == 1

    listed = client.get("/graph/patients", headers=auth_headers)
    assert listed.status_code == 200
    row = next(p for p in listed.json() if p["id"] == pid)
    assert row["patient_number"] == "P-9"
    # MZ 1 legt jipsi + screening als Sessions an
    assert row["survey_count"] == 2
    assert row["completed_survey_count"] == 0
    assert row["in_treatment"] is True
    assert row["is_admitted"] is False
    assert row["admitted_at"] is None
    assert row["discharged_at"] is None

    got = client.get(f"/graph/patients/{pid}", headers=auth_headers)
    assert got.json()["patient_number"] == "P-9"

    patched = client.patch(
        f"/graph/patients/{pid}",
        headers=auth_headers,
        json={"age": 56, "medications": [{"name": "Aza", "dose": "75mg"}]},
    )
    assert patched.status_code == 200
    assert patched.json()["age"] == 56
    assert patched.json()["medications"][0]["dose"] == "75mg"


def test_patient_list_search_status_and_survey_counts(client, auth_headers):
    active = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="1", age=41, sex="f", primary_diagnosis="F40.1"),
    ).json()
    discharged = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            patient_number="2",
            age=50,
            sex="m",
            primary_diagnosis="F33.1",
            discharged_at="2026-01-15T10:00:00Z",
        ),
    ).json()
    client.post(f"/graph/patients/{active['id']}/survey-sessions", headers=auth_headers, json={})
    client.post(f"/graph/patients/{active['id']}/survey-sessions", headers=auth_headers, json={})

    active_rows = client.get("/graph/patients?status=active", headers=auth_headers).json()
    assert {row["patient_number"] for row in active_rows} == {"1"}
    # 2 aus MZ1 + 2 manuell angelegte Sessions
    assert active_rows[0]["survey_count"] == 4

    discharged_rows = client.get("/graph/patients?status=discharged", headers=auth_headers).json()
    assert {row["patient_number"] for row in discharged_rows} == {"2"}
    assert discharged_rows[0]["in_treatment"] is False

    found = client.get("/graph/patients?status=all&q=F40", headers=auth_headers).json()
    assert [row["id"] for row in found] == [active["id"]]
    assert discharged["id"] not in {row["id"] for row in found}


def test_discharge_anytime_stores_notes(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="9", age=44, sex="f", primary_diagnosis="F32.1"),
    )
    assert created.status_code == 201
    assert created.json()["admitted_at"] is None
    pid = created.json()["id"]

    discharged = client.patch(
        f"/graph/patients/{pid}",
        headers=auth_headers,
        json={
            "discharged_at": "2026-12-04T07:30:00Z",
            "discharge_notes": "  Verlauf stabil, weitere Behandlung ambulant.  ",
        },
    )
    assert discharged.status_code == 200
    assert discharged.json()["discharged_at"].startswith("2026-12-04")
    assert discharged.json()["discharge_notes"] == "Verlauf stabil, weitere Behandlung ambulant."

    listed = client.get("/graph/patients?status=discharged", headers=auth_headers).json()
    assert any(row["id"] == pid for row in listed)


def test_patient_not_found(client, auth_headers):
    r = client.get("/graph/patients/00000000-0000-0000-0000-000000000099", headers=auth_headers)
    assert r.status_code == 404


def test_survey_session_deeplink_and_similar(client, auth_headers):
    a = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="A", age=40, sex="f", primary_diagnosis="K50.0"),
    ).json()
    client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="B", age=41, sex="f", primary_diagnosis="K50.0"),
    )

    s = client.post(f"/graph/patients/{a['id']}/survey-sessions", headers=auth_headers, json={})
    assert s.status_code == 201
    body = s.json()
    assert body["uuid"]
    assert body["deeplink"].endswith(f"/s/{body['uuid']}")

    sessions = client.get(f"/graph/patients/{a['id']}/survey-sessions", headers=auth_headers)
    # MZ1-Sessions + neu erzeugte Session
    assert len(sessions.json()) == 3

    sim = client.get(f"/graph/similar?patient_id={a['id']}", headers=auth_headers)
    assert sim.status_code == 200


def test_birth_date_is_stored_apart_from_admission(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            birth_date="1981-03-15",
            admitted_at="2026-11-29T12:00:00+00:00",
            age=45,
            sex="f",
        ),
    )
    assert created.status_code == 201
    body = created.json()
    assert body["birth_date"] == "1981-03-15"
    assert body["admitted_at"].startswith("2026-11-29")
    assert body["birth_date"] != body["admitted_at"][:10]
    assert body["age"] == 45
    assert body["sex"] == "f"
    wave = body["waves"][0]
    assert "entry_url" not in wave
    assert wave["code_entry_url"] == "http://localhost:3003/"
    assert body["code_entry_url"] == "http://localhost:3003/"

    stored = client.get(f"/graph/patients/{body['id']}", headers=auth_headers)
    assert stored.json()["birth_date"] == "1981-03-15"
    assert stored.json()["admitted_at"].startswith("2026-11-29")

    waves = client.get(f"/graph/patients/{body['id']}/waves", headers=auth_headers)
    assert waves.status_code == 200
    listed = waves.json()[0]
    assert "entry_url" not in listed
    assert listed["code_entry_url"] == "http://localhost:3003/"


def test_admission_does_not_fill_birth_date(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(admitted_at="2026-11-29T12:00:00+00:00"),
    )
    assert created.status_code == 201
    assert created.json()["birth_date"] is None
    assert created.json()["admitted_at"].startswith("2026-11-29")


def test_age_follows_birth_date_without_admission(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(birth_date="2000-01-01", age=99),
    )
    assert created.status_code == 201
    body = created.json()
    today = datetime.now(UTC).date()
    years = today.year - 2000 - ((today.month, today.day) < (1, 1))
    assert body["admitted_at"] is None
    assert body["birth_date"] == "2000-01-01"
    assert body["age"] == years


def test_age_is_counted_on_the_admission_day(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            birth_date="2000-12-31",
            admitted_at="2020-01-01T12:00:00+00:00",
            age=99,
        ),
    )
    assert created.status_code == 201
    assert created.json()["age"] == 19


def test_several_diagnoses_stay_editable_and_medication_gets_an_end_date(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            primary_diagnosis="F32.1",
            diagnosis_entries=[
                {"kind": "primary", "text": "F32.1"},
                {"kind": "primary", "text": "F33.1"},
                {"kind": "secondary_organic", "text": "K50.0"},
                {"kind": "secondary_organic", "text": "E11.9"},
                {"kind": "secondary_psychic", "text": "F41.0"},
            ],
            medications=[{"name": "Aza", "dose": "50mg", "started_on": "2026-01-10"}],
        ),
    )
    assert created.status_code == 201
    body = created.json()
    assert [entry["text"] for entry in body["diagnosis_entries"] if entry["kind"] == "primary"] == [
        "F32.1",
        "F33.1",
    ]
    assert body["primary_diagnosis"] == "F32.1"
    assert body["secondary_diagnosis_organic"] == "K50.0"
    assert body["secondary_diagnosis_psychic"] == "F41.0"
    assert "F33.1" in body["diagnoses"]
    assert body["medications"][0]["started_on"] == "2026-01-10"
    assert body["medications"][0]["ended_on"] is None

    edited = client.patch(
        f"/graph/patients/{body['id']}",
        headers=auth_headers,
        json={
            "diagnosis_entries": [
                {"id": body["diagnosis_entries"][0]["id"], "kind": "primary", "text": "F32.1"},
                {"kind": "primary", "text": "F33.1"},
                {"kind": "secondary_psychic", "text": "F41.1"},
            ],
            "medications": [
                {
                    "id": body["medications"][0]["id"],
                    "name": "Aza",
                    "dose": "75mg",
                    "started_on": "2026-01-10",
                    "ended_on": "2026-03-01",
                }
            ],
        },
    )
    assert edited.status_code == 200
    edited_body = edited.json()
    assert edited_body["primary_diagnosis"] == "F32.1"
    assert edited_body["secondary_diagnosis_organic"] is None
    assert edited_body["secondary_diagnosis_psychic"] == "F41.1"
    assert [
        entry["text"] for entry in edited_body["diagnosis_entries"] if entry["kind"] == "primary"
    ] == [
        "F32.1",
        "F33.1",
    ]
    assert edited_body["medications"][0]["dose"] == "75mg"
    assert edited_body["medications"][0]["started_on"] == "2026-01-10"
    assert edited_body["medications"][0]["ended_on"] == "2026-03-01"
    assert edited_body["medications"][0]["id"] == body["medications"][0]["id"]

    rejected = client.patch(
        f"/graph/patients/{body['id']}",
        headers=auth_headers,
        json={
            "medications": [{"name": "Aza", "started_on": "2026-05-01", "ended_on": "2026-01-01"}]
        },
    )
    assert rejected.status_code == 400
    assert "Enddatum" in rejected.json()["detail"]


def test_ambulant_releases_initial_questionnaires_for_four_days(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="30", care_setting="ambulant", medications=[]),
    )
    assert created.status_code == 201
    body = created.json()
    assert body["care_setting"] == "ambulant"
    assert body["medications"] == []
    assert body["admitted_at"] is None
    assert len(body["waves"]) == 1
    wave = body["waves"][0]
    assert wave["wave_number"] == 1
    started = datetime.fromisoformat(wave["valid_from"])
    until = datetime.fromisoformat(wave["valid_until"])
    assert until - started == timedelta(days=4)
    listed = client.get("/graph/patients?status=all", headers=auth_headers).json()
    row = next(item for item in listed if item["id"] == body["id"])
    assert row["care_setting"] == "ambulant"
    assert row["survey_count"] == 2


def test_stationaer_releases_questionnaires_before_admission(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="31", care_setting="stationaer"),
    )
    assert created.status_code == 201
    waves = created.json()["waves"]
    assert len(waves) == 1
    assert waves[0]["wave_number"] == 1
    assert waves[0]["code_label"] == "B1-MZ1"
    assert "vor dem stationären" in waves[0]["description"]
    assert set(waves[0]["questionnaire_ids"]) == {"jipsi", "screening"}


def test_measurement_export_repeats_patient_without_name(client, auth_headers):
    from prom_api.deps import get_storage
    from prom_api.models import utcnow

    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            patient_number="77",
            first_name="Max",
            last_name="Muster",
            birth_date="1980-01-02",
            primary_diagnosis="F32.1",
        ),
    )
    assert created.status_code == 201
    patient_id = created.json()["id"]
    other = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="88", primary_diagnosis="K50.0", first_name="Eva"),
    )
    assert other.status_code == 201

    storage = get_storage()
    sessions = storage.data.list_surveys_for_patient(patient_id)
    assert len(sessions) >= 2
    for index, session in enumerate(sessions):
        session.status = "completed"
        session.completed_at = utcnow()
        session.metrics = {"scores": {"funktion_t": 40 + index}}
        storage.data.upsert_survey(session)

    exported = client.get("/graph/measurements?status=all&q=F32", headers=auth_headers)
    assert exported.status_code == 200
    text = exported.text
    assert "Max" not in text
    assert "Muster" not in text
    assert "1980-01-02" not in text
    assert "Eva" not in text
    rows = exported.json()["rows"]
    assert len(rows) == len(sessions)
    assert {row["patient_id"] for row in rows} == {patient_id}
    assert len({row["questionnaire_id"] for row in rows}) >= 2
    assert all(row["patient_number"] == "77" for row in rows)
    assert all("funktion_t" in row["scores"] for row in rows)


def test_birth_date_equal_to_admission_is_rejected(client, auth_headers):
    rejected = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            birth_date="2026-11-29",
            admitted_at="2026-11-29T12:00:00+00:00",
        ),
    )
    assert rejected.status_code == 400
    assert "Geburtsdatum" in rejected.json()["detail"]
