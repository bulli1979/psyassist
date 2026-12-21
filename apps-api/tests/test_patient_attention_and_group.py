from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from tests.patient_helpers import patient_payload


def test_list_marks_needs_attention_for_open_incomplete_wave(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="ATT-1"),
    )
    assert created.status_code == 201
    pid = created.json()["id"]

    listed = client.get("/graph/patients?status=all", headers=auth_headers).json()
    row = next(p for p in listed if p["id"] == pid)
    # MZ1 wird bei Anlage mit valid_from=jetzt geöffnet → offene Drafts → rot
    assert row["needs_attention"] is True
    assert 1 in row["attention_wave_numbers"]

    waves = client.get(f"/graph/patients/{pid}/waves", headers=auth_headers).json()
    mz1 = next(w for w in waves if w["wave_number"] == 1)
    assert mz1["needs_attention"] is True
    assert mz1["status"] == "attention"


def test_expired_wave_marks_drafts_missed_and_clears_attention(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="ATT-2"),
    ).json()
    pid = created["id"]
    waves = client.get(f"/graph/patients/{pid}/waves", headers=auth_headers).json()
    wave = waves[0]

    data_root = Path(os.environ["DATA_ROOT"]) / "db" / "waves"
    wave_file = data_root / f"{wave['id']}.json"
    payload = json.loads(wave_file.read_text(encoding="utf-8"))
    past = datetime.now(UTC) - timedelta(days=10)
    payload["valid_from"] = past.isoformat()
    payload["valid_until"] = (past + timedelta(days=4)).isoformat()
    wave_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    listed = client.get("/graph/patients?status=all", headers=auth_headers).json()
    row = next(p for p in listed if p["id"] == pid)
    assert row["needs_attention"] is False
    assert row["attention_wave_numbers"] == []

    sessions = client.get(f"/graph/patients/{pid}/survey-sessions", headers=auth_headers).json()
    assert all(s["status"] in ("missed", "completed") for s in sessions)
    assert any(s["status"] == "missed" for s in sessions)


def test_assign_patient_to_group(client, auth_headers):
    group = client.post(
        "/admin/groups",
        headers=auth_headers,
        json={
            "name": "Gruppe Fokus",
            "care_setting": "stationaer",
            "therapy_ids": [],
            "assignment_params": ["angst"],
        },
    ).json()

    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="GRP-1", group_id=group["id"]),
    )
    assert created.status_code == 201
    assert created.json()["group_id"] == group["id"]

    cleared = client.patch(
        f"/graph/patients/{created.json()['id']}",
        headers=auth_headers,
        json={"group_id": None},
    )
    assert cleared.status_code == 200
    assert cleared.json()["group_id"] is None

    assigned = client.patch(
        f"/graph/patients/{created.json()['id']}",
        headers=auth_headers,
        json={"group_id": group["id"]},
    )
    assert assigned.status_code == 200
    assert assigned.json()["group_id"] == group["id"]


def test_assign_unknown_group_rejected(client, auth_headers):
    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(patient_number="GRP-2"),
    ).json()
    bad = client.patch(
        f"/graph/patients/{created['id']}",
        headers=auth_headers,
        json={"group_id": "00000000-0000-0000-0000-000000000099"},
    )
    assert bad.status_code == 400
