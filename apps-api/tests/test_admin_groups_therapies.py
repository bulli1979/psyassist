from __future__ import annotations


def test_therapy_and_group_crud(client, auth_headers):
    params = client.get("/admin/assignment-params", headers=auth_headers)
    assert params.status_code == 200
    param_ids = {p["id"] for p in params.json()["items"]}
    assert "angst" in param_ids
    assert "funktion" in param_ids

    t1 = client.post(
        "/admin/therapies",
        headers=auth_headers,
        json={"name": "Schmerztherapie"},
    )
    assert t1.status_code == 201
    therapy_id = t1.json()["id"]

    t2 = client.post(
        "/admin/therapies",
        headers=auth_headers,
        json={"name": "Angstgruppe"},
    )
    assert t2.status_code == 201

    g = client.post(
        "/admin/groups",
        headers=auth_headers,
        json={
            "name": "Gruppe Schmerzfokus",
            "care_setting": "stationaer",
            "therapy_ids": [therapy_id, t2.json()["id"]],
            "assignment_params": ["funktion", "schmerz", "angst"],
        },
    )
    assert g.status_code == 201
    group = g.json()
    assert group["care_setting"] == "stationaer"
    assert len(group["therapy_ids"]) == 2

    listed = client.get("/admin/groups", headers=auth_headers)
    assert listed.status_code == 200
    assert any(item["id"] == group["id"] for item in listed.json()["items"])

    patched = client.patch(
        f"/admin/groups/{group['id']}",
        headers=auth_headers,
        json={"therapy_ids": [therapy_id], "assignment_params": ["schmerz"]},
    )
    assert patched.status_code == 200
    assert patched.json()["therapy_ids"] == [therapy_id]

    # Therapie löschen entfernt Referenz aus Gruppe
    deleted = client.delete(f"/admin/therapies/{t2.json()['id']}", headers=auth_headers)
    assert deleted.status_code == 204
    refreshed = client.get("/admin/groups", headers=auth_headers).json()["items"]
    target = next(item for item in refreshed if item["id"] == group["id"])
    assert t2.json()["id"] not in target["therapy_ids"]


def test_group_rejects_unknown_therapy(client, auth_headers):
    r = client.post(
        "/admin/groups",
        headers=auth_headers,
        json={
            "name": "Ungültig",
            "care_setting": "tagesklinik_tk",
            "therapy_ids": ["00000000-0000-0000-0000-000000000099"],
            "assignment_params": ["angst"],
        },
    )
    assert r.status_code == 400
