from __future__ import annotations

from pathlib import Path

from prom_api.deps import get_storage
from prom_api.embeddings import build_embedder, reset_embedder
from prom_api.ingest.cases import import_response_cases
from prom_api.ingest.csv_import import (
    csv_bytes_to_documents,
    csv_file_to_documents,
    rows_from_csv_text,
)
from prom_api.ingest.responses import responses_to_documents
from prom_api.ingest.runner import merge_ingest_settings, redact_ingest_settings, run_local_files
from prom_api.storage.paths import assert_safe_segment


def test_responses_to_documents():
    docs = responses_to_documents(
        [{"id": "9", "Q1": "ja", "submitdate": "2026-01-01"}],
        survey_id="789",
    )
    assert docs[0]["id"] == "import-789-9"
    assert "Q1=ja" in docs[0]["text"]
    assert docs[0]["source"] == "import"
    assert "metrics" in docs[0]


def test_responses_to_documents_computes_promis_metrics():
    """CSV-/Excel-Rohdaten enthalten keine T-Scores — Ingest berechnet sie."""
    resp = {
        "id": "90",
        "PAF11T0": 5,
        "PAF21T0": 5,
        "PAF23T0": 5,
        "PAF53T0": 5,
        "PAININ9T0": 2,
        "PAININ22T0": 1,
        "PAININ31T0": 3,
        "SSS1T0": 1,
        "SSS2T0": 1,
        "SSS3T0": 2,
        "SSS4T0": 1,
        "SSS5T0": 1,
        "SSS6T0": 2,
        "SSS7T0": 1,
        "SSS8T0": 1,
    }
    docs = responses_to_documents([resp], survey_id="cohort")
    m = docs[0]["metrics"]
    assert m["scores"]["funktion_t"] == 56.9
    assert m["scores"]["schmerz_raw"] == 7
    assert m["scores"]["sss8_sum"] == 10
    assert "funktion_t: 56.9" in docs[0]["text"]


def test_csv_rows_map_german_headers_and_likert():
    csv_text = (
        "id;Können Sie Hausarbeiten erledigen, z.B. staubsaugen oder Gartenarbeit?;"
        "Bauchschmerzen oder Verdauungsprobleme\n"
        "1;Ohne jede Schwierigkeiten;Wenig\n"
        "2;5;0\n"
    )
    rows = rows_from_csv_text(csv_text)
    assert rows[0]["PAF11T0"] == 5
    assert rows[0]["SSS1T0"] == 1
    assert rows[1]["PAF11T0"] == 5
    assert rows[1]["SSS1T0"] == 0


def test_merged_csv_filename_keeps_each_timepoint():
    raw = ("Sortierung;ID;Messzeitpunkt;Alter (Jahre)\n" "1;10;1;41\n" "2;10;2;\n").encode("cp1252")
    docs = csv_bytes_to_documents(
        "2026-08-07_PROM_Datensatz_ZUSAMMENGEFÜGT_anonym.CSV",
        raw,
    )
    assert [d["id"] for d in docs] == [
        "csv-2026-08-07_PROM_Datensatz_ZUSAMMENGEFUEGT_anonym-1",
        "csv-2026-08-07_PROM_Datensatz_ZUSAMMENGEFUEGT_anonym-2",
    ]
    for doc in docs:
        assert_safe_segment(doc["id"], field="point_id")
    assert "patient_id=10" in docs[0]["text"]
    assert "Messzeitpunkt=2" in docs[1]["text"]


def test_upload_caps_at_ninety_patients_and_keeps_their_surveys(client, auth_headers):
    header = "Sortierung;ID;Letzte Seite;Messzeitpunkt\n"
    waves = "".join(f"{i};1;;{i}\n" for i in range(1, 4))
    others = "".join(f"{i + 10};{i};;1\n" for i in range(2, 92))
    res = client.post(
        "/ingest/upload",
        headers=auth_headers,
        files={"file": ("cohort.csv", (header + waves + others).encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["limit"] == 90
    assert payload["truncated"] is True
    assert payload["patients"] == 90
    assert payload["surveys"] == 92
    assert payload["upserted"] == 92
    from prom_api.deps import get_storage

    storage = get_storage()
    assert len(storage.data.list_surveys_for_patient("pt-csv-1")) == 3
    assert storage.data.get_patient("pt-csv-90") is not None
    assert storage.data.get_patient("pt-csv-91") is None
    for name in (
        "befragung-mz-1.pdf",
        "gesundheitsstatus-mz-1.pdf",
        "screening-mz-1.pdf",
    ):
        stored = storage.documents.get(f"pt-csv-1/{name}")
        assert stored is not None and stored.startswith(b"%PDF")
        assert b"ReportLab" in stored
    summary = storage.documents.get("pt-csv-1/zusammenfassung.pdf")
    assert summary is not None and summary.startswith(b"%PDF")
    assert (
        storage.data.get_patient("pt-csv-1")
        .profile["zusammenfassung"]
        .endswith("zusammenfassung.pdf")
    )
    reports = storage.data.get_patient("pt-csv-1").profile["reports"]
    assert [item["messzeitpunkt"] for item in reports] == ["1", "2", "3"]


def test_import_groups_waves_onto_one_patient(tmp_path: Path):
    from prom_api.storage import StorageBundle
    from prom_api.storage.local import (
        LocalDataStore,
        LocalDocumentStore,
        LocalGraphStore,
        LocalVectorStore,
    )

    storage = StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )
    rows = [
        {
            "id": 1,
            "patient_id": 10,
            "Messzeitpunkt": 2,
            "Q01T0": 41,
            "Q02T0": 0,
            "Hauptdiagnose": "F40.1",
            "PAF11T0": 3,
        },
        {"id": 2, "patient_id": 10, "Messzeitpunkt": 3, "Hauptdiagnose": "F40.1", "PAF11T0": 4},
        {
            "id": 3,
            "patient_id": 11,
            "Messzeitpunkt": 1,
            "Q02T0": 1,
            "Hauptdiagnose": "F32.1",
            "PAF11T0": 5,
        },
    ]
    stats = import_response_cases(storage, rows, source="csv", batch="cohort")
    assert stats["patients"] == 2
    assert stats["surveys"] == 3
    patient = storage.data.get_patient("pt-csv-10")
    assert patient is not None
    assert patient.external_ref == "10"
    assert patient.age == 41
    assert patient.sex == "m"
    assert patient.diagnoses == ["F40.1"]
    sessions = storage.data.list_surveys_for_patient("pt-csv-10")
    assert len(sessions) == 2
    assert {s.answers["Messzeitpunkt"] for s in sessions} == {2, 3}
    assert all(s.status == "completed" for s in sessions)
    again = import_response_cases(storage, rows, source="csv", batch="cohort")
    assert again["patients"] == 2
    assert len(storage.data.list_patients()) == 2
    assert len(storage.data.list_surveys_for_patient("pt-csv-10")) == 2


def test_token_groups_responses(tmp_path: Path):
    from prom_api.storage import StorageBundle
    from prom_api.storage.local import (
        LocalDataStore,
        LocalDocumentStore,
        LocalGraphStore,
        LocalVectorStore,
    )

    storage = StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )
    rows = [
        {"id": "r1", "token": "abc", "Q01T0": 30, "Q02T0": "weiblich", "PAF11T0": 5},
        {"id": "r2", "token": "abc", "PAF11T0": 4},
    ]
    stats = import_response_cases(storage, rows, source="csv", batch="cohort")
    assert stats["patients"] == 1
    assert stats["surveys"] == 2
    patient = storage.data.get_patient("pt-csv-abc")
    assert patient is not None
    assert patient.sex == "f"
    assert patient.age == 30
    assert len(storage.data.list_surveys_for_patient(patient.id)) == 2


def test_csv_file_to_documents_computes_metrics(tmp_path: Path):
    path = tmp_path / "prom.csv"
    path.write_text(
        "id,PAF11T0,PAF21T0,PAF23T0,PAF53T0,PAININ9T0,PAININ22T0,PAININ31T0,"
        "SSS1T0,SSS2T0,SSS3T0,SSS4T0,SSS5T0,SSS6T0,SSS7T0,SSS8T0\n"
        "90,5,5,5,5,2,1,3,1,1,2,1,1,2,1,1\n",
        encoding="utf-8",
    )
    docs = csv_file_to_documents(path, survey_id="789839")
    assert docs[0]["id"] == "csv-prom-90"
    assert docs[0]["source"] == "local_files"
    assert docs[0]["metrics"]["scores"]["funktion_t"] == 56.9
    assert "funktion_t: 56.9" in docs[0]["text"]


def test_run_local_files_csv(tmp_path: Path, client, auth_headers):
    watch = tmp_path / "ingest-in"
    watch.mkdir()
    (watch / "sample.csv").write_text(
        "id;PAF11T0;PAF21T0;PAF23T0;PAF53T0\n1;5;5;5;5\n",
        encoding="utf-8",
    )
    client.patch(
        "/settings",
        headers=auth_headers,
        json={
            "ingest": {
                "embedding": {"provider": "hash", "model": "hash", "dim": 32},
                "sources": {
                    "local_files": {"enabled": True, "watch_dir": str(watch)},
                },
            }
        },
    )
    reset_embedder()
    result = run_local_files(
        get_storage(),
        build_embedder({"provider": "hash", "model": "hash", "dim": 32}),
        {
            "sources": {
                "local_files": {"enabled": True, "watch_dir": str(watch), "survey_id": "csv"},
            }
        },
    )
    assert result["status"] == "ok"
    assert result["csv_files"] == 1
    assert result["upserted"] >= 1


def test_ingest_upload_csv(client, auth_headers):
    client.patch(
        "/settings",
        headers=auth_headers,
        json={"ingest": {"embedding": {"provider": "hash", "model": "hash", "dim": 32}}},
    )
    reset_embedder()
    csv_body = (
        b"id;PAF11T0;PAF21T0;PAF23T0;PAF53T0;"
        b"PAININ9T0;PAININ22T0;PAININ31T0;"
        b"SSS1T0;SSS2T0;SSS3T0;SSS4T0;SSS5T0;SSS6T0;SSS7T0;SSS8T0\n"
        b"90;5;5;5;5;2;1;3;1;1;2;1;1;2;1;1\n"
    )
    res = client.post(
        "/ingest/upload",
        headers=auth_headers,
        files={"file": ("prom.csv", csv_body, "text/csv")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "ok"
    assert body["file"] == "prom.csv"
    assert body["upserted"] >= 1


def test_ingest_upload_rejects_other_types(client, auth_headers):
    res = client.post(
        "/ingest/upload",
        headers=auth_headers,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert res.status_code == 400


def test_merge_drops_legacy_limesurvey():
    cfg = merge_ingest_settings(
        {
            "sources": {
                "limesurvey": {"enabled": True, "password": "secret"},
                "local_db": {"enabled": True},
            }
        }
    )
    assert "limesurvey" not in cfg["sources"]
    assert cfg["sources"]["local_db"]["enabled"] is True
    red = redact_ingest_settings(cfg)
    assert "limesurvey" not in red["sources"]


def test_ingest_rejects_limesurvey_source(client, auth_headers):
    run = client.post(
        "/ingest/run",
        headers=auth_headers,
        json={"sources": ["limesurvey"]},
    )
    assert run.status_code == 200
    body = run.json()
    ls = next(r for r in body["results"] if r["source"] == "limesurvey")
    assert ls["status"] == "error"
    assert "entfernt" in ls["reason"].lower() or "local_db" in ls["reason"]


def test_ingest_local_db_and_settings(client, auth_headers):
    # Patient + completed survey
    from tests.patient_helpers import patient_payload

    p = client.post(
        "/graph/patients",
        headers=auth_headers,
        json=patient_payload(age=40, sex="f", primary_diagnosis="K50.0", patient_number="T1"),
    ).json()
    s = client.post(
        f"/graph/patients/{p['id']}/survey-sessions",
        headers=auth_headers,
        json={},
    ).json()
    uuid = s["uuid"]
    g = client.get(f"/survey/sessions/{uuid}")
    assert g.json()["file"] == "jipsi.v1.json"
    client.post(
        f"/survey/sessions/{uuid}/answers",
        json={"answers": {"GLOBAL02": 4}, "progress_index": 1},
    )
    client.post(f"/survey/sessions/{uuid}/complete", json={})

    # Ingest settings
    patch = client.patch(
        "/settings",
        headers=auth_headers,
        json={
            "ingest": {
                "embedding": {"provider": "hash", "model": "hash", "dim": 32},
                "sources": {
                    "local_db": {"enabled": True},
                },
            }
        },
    )
    assert patch.status_code == 200
    assert patch.json()["ingest"]["embedding"]["model"] in {"hash", "Qwen/Qwen3-Embedding-4B"}
    assert "limesurvey" not in patch.json()["ingest"]["sources"]

    run = client.post(
        "/ingest/run",
        headers=auth_headers,
        json={"sources": ["local_db"]},
    )
    assert run.status_code == 200
    body = run.json()
    assert body["embedding_model"]
    local = next(r for r in body["results"] if r["source"] == "local_db")
    assert local["status"] == "ok"
    assert local["upserted"] >= 1

    # Chat sollte Treffer finden (gleiches Hash-Embedding)
    chat = client.post("/chat", headers=auth_headers, json={"message": "GLOBAL02 Fatigue PROM"})
    assert chat.status_code == 200
