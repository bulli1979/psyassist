from __future__ import annotations

import pytest

from tests.patient_helpers import patient_payload


def _patient_and_session(client, auth_headers):
    p = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(age=30, sex="d", primary_diagnosis="K51.9"),
    ).json()
    s = client.post(
        f"/graph/patients/{p['id']}/survey-sessions",
        headers=auth_headers,
        json={},
    ).json()
    return p, s


def test_definition_endpoint_returns_registry_metadata(client):
    r = client.get("/survey/definition")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == "jipsi"
    assert body["file"] == "jipsi.v1.json"
    assert "items" not in body


def test_survey_flow_save_and_complete_no_metrics_for_filler(client, auth_headers):
    _, s = _patient_and_session(client, auth_headers)
    uuid = s["uuid"]

    g = client.get(f"/survey/sessions/{uuid}")
    assert g.status_code == 200
    body = g.json()
    assert body["status"] == "draft"
    assert "definition" not in body
    assert body["questionnaire_id"] == "jipsi"
    assert body["file"] == "jipsi.v1.json"
    assert "patient_id" not in body
    assert "metrics" not in body
    item_id = "GLOBAL02"

    a = client.post(
        f"/survey/sessions/{uuid}/answers",
        json={"answers": {item_id: 3, "GLOBAL02": 4}, "progress_index": 1},
    )
    assert a.status_code == 200
    assert a.json()["progress_index"] == 1
    assert "metrics" not in a.json()
    assert "patient_id" not in a.json()
    assert "definition" not in a.json()

    done = client.post(f"/survey/sessions/{uuid}/complete", json={})
    assert done.status_code == 200
    assert done.json()["status"] == "completed"
    assert done.json().get("reports") == "queued"
    assert "metrics" not in done.json()
    assert "Vielen Dank" in done.json()["message"]

    blocked = client.post(
        f"/survey/sessions/{uuid}/answers",
        json={"answers": {item_id: 1}, "progress_index": 0},
    )
    assert blocked.status_code == 410

    again = client.post(f"/survey/sessions/{uuid}/complete", json={})
    assert again.status_code == 410

    get_done = client.get(f"/survey/sessions/{uuid}")
    assert get_done.status_code == 410


def test_screening_complete_returns_addiction_free_text(client, auth_headers):
    p = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(age=30, sex="d", primary_diagnosis="K51.9"),
    ).json()
    s = client.post(
        f"/graph/patients/{p['id']}/survey-sessions",
        headers=auth_headers,
        params={"questionnaire": "screening"},
    ).json()
    uuid = s["uuid"]
    client.post(
        f"/survey/sessions/{uuid}/answers",
        json={"answers": {"MEDIEN3": "Fortnite und Playstation zocken"}, "progress_index": 0},
    )
    done = client.post(f"/survey/sessions/{uuid}/complete", json={})
    assert done.status_code == 200
    body = done.json()
    assert "metrics" not in body
    block = body.get("addiction_free_text")
    assert block is not None
    match_ids = [m["id"] for m in block.get("matches") or []]
    assert "gaming" in match_ids


def test_addiction_match_preview_public(client):
    r = client.post("/survey/addiction-match", json={"text": "Casino und Spielautomaten"})
    assert r.status_code == 200
    ids = [m["id"] for m in r.json().get("matches") or []]
    assert "gambling" in ids


def test_survey_missing_session(client):
    r = client.get("/survey/sessions/00000000-0000-0000-0000-000000000001")
    assert r.status_code == 404


@pytest.mark.security
def test_survey_public_without_auth_no_phi_fields(client, auth_headers):
    _, s = _patient_and_session(client, auth_headers)
    r = client.get(f"/survey/sessions/{s['uuid']}")
    assert r.status_code == 200
    assert "patient_id" not in r.json()
    assert "metrics" not in r.json()
    assert "definition" not in r.json()
