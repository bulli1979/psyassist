def _patient(client, auth_headers, number, first, last, group_id):
    return client.post(
        "/graph/patients",
        headers=auth_headers,
        json={
            "patient_number": number,
            "first_name": first,
            "last_name": last,
            "care_setting": "stationaer",
            "primary_diagnosis": "F32.1",
            "group_id": group_id,
        },
    ).json()


def test_socio_roster_skips_discharged_and_marks_roles(client, auth_headers):
    therapy = client.post("/admin/therapies", headers=auth_headers, json={"name": "Gruppe"}).json()
    therapist = client.post(
        "/admin/therapists", headers=auth_headers, json={"name": "Dr. Holm"}
    ).json()
    group = client.post(
        "/admin/groups",
        headers=auth_headers,
        json={"name": "Gruppe C", "care_setting": "stationaer", "therapy_ids": [therapy["id"]]},
    ).json()
    client.patch(
        f"/admin/groups/{group['id']}",
        headers=auth_headers,
        json={"therapist_ids": [therapist["id"]]},
    )
    active = _patient(client, auth_headers, "21", "Mia", "Kurz", group["id"])
    other = _patient(client, auth_headers, "22", "Leo", "Lang", group["id"])
    discharged = _patient(client, auth_headers, "23", "Ida", "Weg", group["id"])
    client.patch(
        f"/graph/patients/{discharged['id']}",
        headers=auth_headers,
        json={"discharged_at": "2026-11-01T10:00:00Z"},
    )
    outsider_group = client.post(
        "/admin/groups",
        headers=auth_headers,
        json={"name": "Andere", "care_setting": "stationaer"},
    ).json()
    _patient(client, auth_headers, "24", "Noah", "Fremd", outsider_group["id"])

    started = client.post(
        f"/admin/groups/{group['id']}/sozio-sessions",
        headers=auth_headers,
        json={
            "therapy_id": therapy["id"],
            "session_date": "2026-11-20",
            "group_hour_label": "2. Stunde",
        },
    )
    assert started.status_code == 201
    session = started.json()
    names = [row["name"] for row in session["rows"]]
    assert names == ["Leo Lang", "Mia Kurz", "Dr. Holm"]
    assert all(row["frage_1"] is None and row["alpha"] is False for row in session["rows"])

    by_name = {row["name"]: row for row in session["rows"]}

    def sheet(name, **overrides):
        base = {
            "person_id": by_name[name]["person_id"],
            "frage_1": 4,
            "frage_2": 5,
            "einfluss": 0,
            "wirklichkeit": 0,
            "gestoert": 0,
            "zusammen": 0,
            "kontakt": 0,
        }
        base.update(overrides)
        return base

    too_many = client.put(
        f"/admin/sozio-sessions/{session['id']}/sheets",
        headers=auth_headers,
        json={
            "rows": [
                sheet("Mia Kurz", einfluss=2),
                sheet("Leo Lang", einfluss=2),
                sheet("Dr. Holm"),
            ]
        },
    )
    assert too_many.status_code == 400

    scale = client.put(
        f"/admin/sozio-sessions/{session['id']}/sheets",
        headers=auth_headers,
        json={"rows": [sheet("Mia Kurz", frage_1=0), sheet("Leo Lang"), sheet("Dr. Holm")]},
    )
    assert scale.status_code == 400

    saved = client.put(
        f"/admin/sozio-sessions/{session['id']}/sheets",
        headers=auth_headers,
        json={
            "rows": [
                sheet("Mia Kurz", einfluss=2, wirklichkeit=1, gestoert=0),
                sheet("Leo Lang", einfluss=1, wirklichkeit=1, gestoert=2),
                sheet("Dr. Holm", einfluss=0, wirklichkeit=1, gestoert=0),
            ]
        },
    )
    assert saved.status_code == 200
    stored = {row["name"]: row for row in saved.json()["rows"]}
    assert stored["Mia Kurz"]["frage_1"] == 4
    assert stored["Mia Kurz"]["frage_2"] == 5
    assert stored["Mia Kurz"]["alpha"] is True
    assert stored["Leo Lang"]["alpha"] is False
    assert stored["Leo Lang"]["omega"] is True
    listed = client.get("/graph/patients?status=all", headers=auth_headers).json()
    leo = next(item for item in listed if item["id"] == other["id"])
    mia = next(item for item in listed if item["id"] == active["id"])
    assert leo["omega_count"] == 1
    assert leo["group_name"] == "Gruppe C"
    assert mia["omega_count"] == 0
    assert stored["Mia Kurz"]["beta"] is True
    assert stored["Leo Lang"]["beta"] is True
    assert stored["Dr. Holm"]["beta"] is True
    assert stored["Dr. Holm"]["omega"] is False
    assert other["id"] == by_name["Leo Lang"]["person_id"]
    assert active["id"] == by_name["Mia Kurz"]["person_id"]

    chosen = client.put(
        f"/admin/sozio-sessions/{session['id']}/sheets",
        headers=auth_headers,
        json={
            "rows": [
                sheet(
                    "Mia Kurz",
                    wahl_einfluss=by_name["Leo Lang"]["person_id"],
                    wahl_wirklichkeit=by_name["Dr. Holm"]["person_id"],
                ),
                sheet(
                    "Leo Lang",
                    wahl_einfluss=by_name["Mia Kurz"]["person_id"],
                    wahl_gestoert=by_name["Mia Kurz"]["person_id"],
                ),
                sheet("Dr. Holm", wahl_einfluss=by_name["Mia Kurz"]["person_id"]),
            ]
        },
    )
    assert chosen.status_code == 200
    picked = {row["name"]: row for row in chosen.json()["rows"]}
    assert picked["Mia Kurz"]["einfluss"] == 2
    assert picked["Mia Kurz"]["alpha"] is True
    assert picked["Leo Lang"]["einfluss"] == 1
    assert picked["Mia Kurz"]["wahl_einfluss"] == by_name["Leo Lang"]["person_id"]
    assert picked["Dr. Holm"]["wirklichkeit"] == 1

    self_vote = client.put(
        f"/admin/sozio-sessions/{session['id']}/sheets",
        headers=auth_headers,
        json={
            "rows": [
                sheet("Mia Kurz", wahl_einfluss=by_name["Mia Kurz"]["person_id"]),
                sheet("Leo Lang"),
                sheet("Dr. Holm"),
            ]
        },
    )
    assert self_vote.status_code == 400
