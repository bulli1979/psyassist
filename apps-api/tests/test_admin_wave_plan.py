from __future__ import annotations


def test_get_wave_plan_seeds_into_store(client, auth_headers):
    r = client.get("/admin/wave-plan", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "seed"
    assert body["assignable_status"] == "active"
    assert len(body["plan"]["waves"]) == 6
    assert {q["id"] for q in body["questionnaires"]} == {
        "jipsi",
        "screening",
        "ebi",
        "opd_kf",
        "opd_kf36",
        "opd_sf",
        "entlassung",
        "ace_d",
        "scl_k9",
        "anamnesebogen",
        "pds_icd11",
        "lpfs_bf",
    }
    assert "emi" not in {q["id"] for q in body["questionnaires"]}
    assert "sozio" not in {q["id"] for q in body["questionnaires"]}
    assert all(q["status"] == "active" for q in body["questionnaires"])
    assert body["plan"]["waves"][0]["questionnaire_ids"] == ["jipsi", "screening"]
    assert set(body["bundle"]) == {"stationaer", "tagesklinik_tk", "ambulant"}
    assert [w["wave_number"] for w in body["bundle"]["ambulant"]["waves"]] == [1]
    assert len(body["bundle"]["tagesklinik_tk"]["waves"]) == 6

    ambulant = client.get(
        "/admin/wave-plan", headers=auth_headers, params={"care_setting": "ambulant"}
    )
    assert ambulant.status_code == 200
    assert ambulant.json()["care_setting"] == "ambulant"
    assert [w["wave_number"] for w in ambulant.json()["plan"]["waves"]] == [1]

    again = client.get("/admin/wave-plan", headers=auth_headers)
    assert again.status_code == 200
    assert again.json()["source"] == "override"


def test_put_wave_plan_and_affects_new_patient(client, auth_headers):
    payload = {
        "open_days": 4,
        "waves": [
            {"wave_number": 1, "questionnaire_ids": ["jipsi"]},
            {"wave_number": 2, "questionnaire_ids": ["screening"]},
            {"wave_number": 3, "questionnaire_ids": ["jipsi", "screening"]},
            {"wave_number": 4, "questionnaire_ids": []},
            {"wave_number": 5, "questionnaire_ids": ["jipsi"]},
            {"wave_number": 6, "questionnaire_ids": ["screening"]},
        ],
    }
    put = client.put("/admin/wave-plan", headers=auth_headers, json=payload)
    assert put.status_code == 200
    assert put.json()["source"] == "override"
    assert put.json()["plan"]["waves"][0]["questionnaire_ids"] == ["jipsi"]
    assert put.json()["plan"]["waves"][3]["questionnaire_ids"] == []

    from datetime import UTC, datetime

    from tests.patient_helpers import patient_payload

    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(
            age=33,
            sex="m",
            care_setting="stationaer",
            primary_diagnosis="F41.0",
            admitted_at=datetime(2026, 2, 1, tzinfo=UTC).isoformat(),
        ),
    )
    assert created.status_code == 201
    waves = {w["wave_number"]: w for w in created.json()["waves"]}
    assert waves[1]["questionnaire_ids"] == ["jipsi"]
    assert waves[2]["questionnaire_ids"] == ["screening"]
    assert waves[4]["questionnaire_ids"] == []


def test_put_wave_plan_rejects_unknown_questionnaire(client, auth_headers):
    r = client.put(
        "/admin/wave-plan",
        headers=auth_headers,
        json={
            "waves": [
                {"wave_number": n, "questionnaire_ids": ["does-not-exist"] if n == 1 else ["jipsi"]}
                for n in range(1, 7)
            ]
        },
    )
    assert r.status_code == 400


def test_put_wave_plan_rejects_emi_and_sozio(client, auth_headers):
    r = client.put(
        "/admin/wave-plan",
        headers=auth_headers,
        json={
            "waves": [
                {
                    "wave_number": n,
                    "questionnaire_ids": ["emi", "sozio"] if n == 1 else ["jipsi"],
                }
                for n in range(1, 7)
            ]
        },
    )
    assert r.status_code == 400
    assert "Messzeitpunkt" in r.json()["detail"]


def test_put_wave_plan_rejects_draft_questionnaire(client, auth_headers):
    """Drafts sind nicht zuweisbar."""
    patched = client.patch(
        "/admin/questionnaires/opd_sf",
        headers=auth_headers,
        json={"status": "draft"},
    )
    assert patched.status_code == 200
    r = client.put(
        "/admin/wave-plan",
        headers=auth_headers,
        json={
            "waves": [
                {
                    "wave_number": n,
                    "questionnaire_ids": ["opd_sf"] if n == 1 else ["jipsi"],
                }
                for n in range(1, 7)
            ]
        },
    )
    assert r.status_code == 400
    assert "opd_sf" in r.json()["detail"]
