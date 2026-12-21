from __future__ import annotations

from prom_api.deps import get_storage
from prom_api.embeddings import get_embedder
from prom_api.models import Patient, SurveySession


def test_named_patient_is_not_replaced_by_a_closer_vector(client, auth_headers):
    storage = get_storage()
    storage.data.upsert_patient(
        Patient(
            id="pt-csv-1",
            external_ref="1",
            profile={
                "zusammenfassung": "pt-csv-1/zusammenfassung.pdf",
                "reports": [
                    {
                        "messzeitpunkt": "2",
                        "befragung": "pt-csv-1/befragung-mz-2.pdf",
                        "gesundheitsstatus": "pt-csv-1/gesundheitsstatus-mz-2.pdf",
                        "screening": "pt-csv-1/screening-mz-2.pdf",
                    }
                ],
            },
        )
    )
    storage.data.upsert_patient(Patient(id="pt-csv-14", external_ref="14"))
    storage.data.upsert_survey(
        SurveySession(
            uuid="sv-1",
            patient_id="pt-csv-1",
            status="completed",
            answers={"Messzeitpunkt": 2, "Hauptdiagnose": "F40.1"},
        )
    )
    storage.data.upsert_survey(
        SurveySession(
            uuid="sv-14",
            patient_id="pt-csv-14",
            status="completed",
            answers={"Messzeitpunkt": 1, "Hauptdiagnose": "F33.1"},
        )
    )
    embedder = get_embedder()
    question = "wie steht es um Patient 1"
    storage.vector.upsert(
        "doc-14",
        embedder.embed_query(question),
        {
            "text": "MARKER14 Patient 14 F33.1 Depression",
            "patient_id": "pt-csv-14",
            "session_uuid": "sv-14",
        },
    )
    storage.vector.upsert(
        "doc-1",
        embedder.embed_query("Schlaf und Funktion ohne Bezug zur Frage"),
        {
            "text": "MARKER1 Patient 1 F40.1 Funktion",
            "patient_id": "pt-csv-1",
            "session_uuid": "sv-1",
        },
    )

    response = client.post("/chat", headers=auth_headers, json={"message": question})
    assert response.status_code == 200, response.text
    body = response.json()
    assert "MARKER1" in body["reply"]
    assert "MARKER14" not in body["reply"]
    assert "Zusammenfassung Patient 1" in body["reply"]
    titles = [item["title"] for item in body["citations"]]
    assert titles[0] == "Patient 1 · Zusammenfassung"
    assert body["citations"][0]["href"] == "/graph/patients/pt-csv-1/documents/zusammenfassung.pdf"
    assert "Patient 1 · Messzeitpunkt 2 · Befragung" in titles
