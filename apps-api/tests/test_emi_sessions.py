from __future__ import annotations


def test_emi_start_requires_therapy(client, auth_headers):
    therapy = client.post(
        "/admin/therapies",
        headers=auth_headers,
        json={"name": "Schmerztherapie"},
    ).json()
    group = client.post(
        "/admin/groups",
        headers=auth_headers,
        json={
            "name": "Gruppe A",
            "care_setting": "stationaer",
            "therapy_ids": [therapy["id"]],
            "assignment_params": ["angst"],
        },
    ).json()

    patient = client.post(
        "/graph/patients",
        headers=auth_headers,
        json={
            "patient_number": "77",
            "first_name": "Anna",
            "last_name": "Test",
            "care_setting": "stationaer",
            "primary_diagnosis": "F32.1",
            "group_id": group["id"],
        },
    )
    assert patient.status_code == 201

    ctx = client.get(f"/admin/groups/{group['id']}/emi", headers=auth_headers)
    assert ctx.status_code == 200
    body = ctx.json()
    assert len(body["members"]) == 1
    assert body["members"][0]["last_name"] == "Test"
    assert body["therapies"][0]["id"] == therapy["id"]
    assert "therapists" not in body

    missing = client.post(
        f"/admin/groups/{group['id']}/emi-sessions",
        headers=auth_headers,
        json={"therapy_id": "", "session_date": "2026-11-21"},
    )
    assert missing.status_code == 422

    created = client.post(
        f"/admin/groups/{group['id']}/emi-sessions",
        headers=auth_headers,
        json={
            "therapy_id": therapy["id"],
            "session_date": "2026-11-21",
            "group_hour_label": "3. Stunde",
        },
    )
    assert created.status_code == 201
    session = created.json()
    assert session["therapy_name"] == "Schmerztherapie"
    assert session.get("therapist_id") in (None, "")
    assert session["participant_count"] == 1
    assert session["completed_count"] == 0

    detail = client.get(f"/admin/emi-sessions/{session['id']}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["group_hour_label"] == "3. Stunde"


def test_emi_scores_are_stored_per_member_and_on_the_patient(client, auth_headers):
    therapy = client.post("/admin/therapies", headers=auth_headers, json={"name": "EMI"}).json()
    group = client.post(
        "/admin/groups",
        headers=auth_headers,
        json={"name": "Gruppe B", "care_setting": "stationaer", "therapy_ids": [therapy["id"]]},
    ).json()
    first = client.post(
        "/graph/patients",
        headers=auth_headers,
        json={
            "patient_number": "11",
            "first_name": "Mia",
            "last_name": "Kurz",
            "care_setting": "stationaer",
            "primary_diagnosis": "F32.1",
            "group_id": group["id"],
        },
    ).json()
    second = client.post(
        "/graph/patients",
        headers=auth_headers,
        json={
            "patient_number": "12",
            "first_name": "Leo",
            "last_name": "Lang",
            "care_setting": "stationaer",
            "primary_diagnosis": "F32.1",
            "group_id": group["id"],
        },
    ).json()
    earlier = client.post(
        f"/admin/groups/{group['id']}/emi-sessions",
        headers=auth_headers,
        json={"therapy_id": therapy["id"], "session_date": "2026-11-01"},
    ).json()
    later = client.post(
        f"/admin/groups/{group['id']}/emi-sessions",
        headers=auth_headers,
        json={"therapy_id": therapy["id"], "session_date": "2026-11-20"},
    ).json()

    saved_later = client.put(
        f"/admin/emi-sessions/{later['id']}/scores",
        headers=auth_headers,
        json={
            "scores": [
                {"patient_id": first["id"], "emi_score": 5},
                {"patient_id": second["id"], "emi_score": 4},
            ]
        },
    )
    assert saved_later.status_code == 200
    assert saved_later.json()["completed_count"] == 2
    assert (
        client.get(f"/graph/patients/{first['id']}", headers=auth_headers).json()["emi_score"] == 5
    )
    assert (
        client.get(f"/graph/patients/{second['id']}", headers=auth_headers).json()["emi_score"] == 4
    )

    saved_earlier = client.put(
        f"/admin/emi-sessions/{earlier['id']}/scores",
        headers=auth_headers,
        json={"scores": [{"patient_id": first["id"], "emi_score": 2}]},
    )
    assert saved_earlier.status_code == 200
    assert (
        client.get(f"/graph/patients/{first['id']}", headers=auth_headers).json()["emi_score"] == 5
    )

    rejected = client.put(
        f"/admin/emi-sessions/{later['id']}/scores",
        headers=auth_headers,
        json={"scores": [{"patient_id": first["id"], "emi_score": 9}]},
    )
    assert rejected.status_code == 422
