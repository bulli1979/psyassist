from __future__ import annotations

from datetime import UTC, datetime

from tests.patient_helpers import patient_payload


def test_patient_create_provisions_only_mz1_until_admission(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(sex="f", care_setting="stationaer"),
    )
    assert created.status_code == 201
    body = created.json()
    assert len(body["waves"]) == 1
    assert body["waves"][0]["wave_number"] == 1
    assert body["is_admitted"] is False
    wave1 = body["waves"][0]
    assert len(wave1["access_code"]) == 10
    assert set(wave1["questionnaire_ids"]) == {"jipsi", "screening"}

    waves = client.get(f"/graph/patients/{body['id']}/waves", headers=auth_headers)
    assert waves.status_code == 200
    assert len(waves.json()) == 1

    # Aufnahmedatum setzen → MZ 2–6
    patched = client.patch(
        f"/graph/patients/{body['id']}",
        headers=auth_headers,
        json={"admitted_at": datetime(2026, 1, 15, tzinfo=UTC).isoformat()},
    )
    assert patched.status_code == 200
    assert patched.json()["is_admitted"] is True
    assert len(patched.json()["waves"]) == 6

    access = client.post("/survey/access", json={"code": wave1["access_code"]})
    assert access.status_code == 200
    payload = access.json()
    assert payload["window_open"] is True
    assert payload["wave_number"] == 1
    assert len(payload["questionnaires"]) == 2
    ids = {q["questionnaire_id"] for q in payload["questionnaires"]}
    assert ids == {"jipsi", "screening"}
    assert all(q["fillable"] for q in payload["questionnaires"])

    session_uuid = payload["questionnaires"][0]["session_uuid"]
    sess = client.get(f"/survey/sessions/{session_uuid}").json()
    assert sess["file"]
    assert "definition" not in sess
    client.post(
        f"/survey/sessions/{session_uuid}/answers",
        json={"answers": {"GLOBAL02": 1}, "progress_index": 0},
    )
    done = client.post(f"/survey/sessions/{session_uuid}/complete", json={})
    assert done.status_code == 200

    again = client.post("/survey/access", json={"code": wave1["access_code"].lower()})
    assert again.status_code == 200
    again_items = again.json()["questionnaires"]
    assert len(again_items) == 2
    assert sum(1 for item in again_items if item["fillable"]) == 1
    assert any(item["status"] == "completed" and item["fillable"] is False for item in again_items)


def test_ambulant_keeps_only_mz1_after_admission(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(sex="f", care_setting="ambulant"),
    )
    assert created.status_code == 201
    body = created.json()
    assert len(body["waves"]) == 1
    assert body["waves"][0]["description"] == "Ambulante Aufnahmebefragung."

    patched = client.patch(
        f"/graph/patients/{body['id']}",
        headers=auth_headers,
        json={"admitted_at": datetime(2026, 1, 15, tzinfo=UTC).isoformat()},
    )
    assert patched.status_code == 200
    assert [w["wave_number"] for w in patched.json()["waves"]] == [1]


def test_unknown_access_code(client):
    r = client.post("/survey/access", json={"code": "ZZZZZZZZZZ"})
    assert r.status_code == 404


def test_future_wave_not_released_until_valid_from(client, auth_headers):
    # Aufnahme „jetzt“ → MZ 3 (+14 Tage) liegt in der Zukunft und ist gesperrt
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            care_setting="stationaer",
            admitted_at=datetime.now(UTC).isoformat(),
        ),
    )
    assert created.status_code == 201
    body_create = created.json()
    assert len(body_create["waves"]) == 6

    waves = client.get(f"/graph/patients/{body_create['id']}/waves", headers=auth_headers).json()
    target = next(w for w in waves if w["wave_number"] == 3)
    assert target["window_state"] == "not_yet"
    assert target["needs_attention"] is False

    access = client.post("/survey/access", json={"code": target["access_code"]})
    assert access.status_code == 200
    body = access.json()
    assert body["window_open"] is False
    assert body["window_state"] == "not_yet"
    assert body["questionnaires"] == []
    assert "Noch nicht freigegeben" in (body.get("release_message") or "")

    session_uuid = target["session_uuids"][0]
    blocked = client.get(f"/survey/sessions/{session_uuid}")
    assert blocked.status_code == 403
    assert "noch nicht freigegeben" in blocked.json()["detail"].lower()

    answers = client.post(
        f"/survey/sessions/{session_uuid}/answers",
        json={"answers": {"x": 1}, "progress_index": 0},
    )
    assert answers.status_code == 403
