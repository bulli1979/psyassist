from __future__ import annotations

from datetime import timedelta

import pytest

from prom_api.models import MeasurementWave, Patient, SurveySession, utcnow
from prom_api.reports.item_map import map_answers_to_gi_ps, screening_to_gi_ps
from prom_api.reports.session_pdfs import generate_reports_after_session
from prom_api.storage import StorageBundle
from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)


def _pdf_pages(payload: bytes) -> int:
    text = payload.decode("latin1", errors="ignore")
    return text.count("/Type /Page") - text.count("/Type /Pages")


def _bundle(tmp_path) -> StorageBundle:
    return StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )


def test_map_promis_and_screening_keys():
    mapped = map_answers_to_gi_ps(
        {
            "PAF11": 5,
            "PAF21": 4,
            "SSS1": 1,
            "GLOBAL07": 3,
            "ESS1": 1,
            "TRAUMA1": 0,
        }
    )
    assert mapped["c0064"] == 5
    assert mapped["c0065"] == 4
    assert mapped["c0080"] == 1
    assert mapped["c0079"] == 3
    assert mapped[screening_to_gi_ps()["ESS1"]] == 1
    assert mapped[screening_to_gi_ps()["TRAUMA1"]] == 0
    codes = screening_to_gi_ps()
    assert codes["SV1"] == "c0122"
    assert codes["DROGEN1"] == "c0131"
    assert codes["MEDIEN1"] == "c0135"
    assert codes["MEDIK_OPIATE"] == "c0138"


@pytest.mark.skipif(
    __import__("sys").version_info < (3, 13),
    reason="gi_ps-Berichte brauchen Python 3.13",
)
def test_generate_reports_after_jipsi_and_screening(tmp_path):
    storage = _bundle(tmp_path)
    patient = Patient(
        patient_number="42",
        care_setting="stationaer",
        primary_diagnosis="F32.1",
        age=40,
        sex="f",
    )
    storage.data.upsert_patient(patient)
    now = utcnow()
    wave = MeasurementWave(
        patient_id=patient.id,
        wave_number=1,
        label="vor Aufnahme",
        access_code="ABCDEFGHJK",
        questionnaire_ids=["jipsi", "screening"],
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=3),
    )
    storage.data.upsert_wave(wave)

    jipsi = SurveySession(
        patient_id=patient.id,
        wave_id=wave.id,
        questionnaire_id="jipsi",
        status="completed",
        answers={
            "PAF11": 5,
            "PAF21": 5,
            "PAF23": 4,
            "PAF53": 4,
            "Sleep109": 2,
            "Sleep116": 2,
            "Sleep20": 3,
            "Sleep44": 2,
            "HI07": 3,
            "AN3": 3,
            "FATEXP41": 2,
            "FATEXP40": 2,
            "PAININ9": 1,
            "PAININ22": 2,
            "PAININ31": 1,
            "SSS1": 1,
            "SSS2": 0,
            "SSS3": 1,
            "SSS4": 0,
            "SSS5": 1,
            "SSS6": 0,
            "SSS7": 0,
            "SSS8": 1,
            "EDANX01": 2,
            "EDANX40": 2,
            "EDANX41": 1,
            "EDANX53": 2,
            "EDDEP04": 2,
            "EDDEP06": 1,
            "EDDEP29": 2,
            "EDDEP41": 1,
            "SRPPER11": 3,
            "SRPPER18": 3,
            "SRPPER23": 2,
            "SRPPER46": 3,
            "GLOBAL07": 4,
        },
        completed_at=now,
    )
    screening = SurveySession(
        patient_id=patient.id,
        wave_id=wave.id,
        questionnaire_id="screening",
        status="completed",
        answers={"ESS1": 0, "ESS2": 0, "ESS3": 1, "TRAUMA1": 0, "ALK1": 0},
        completed_at=now,
    )
    storage.data.upsert_survey(jipsi)
    storage.data.upsert_survey(screening)
    wave.session_uuids = [jipsi.uuid, screening.uuid]
    storage.data.upsert_wave(wave)

    result = generate_reports_after_session(storage, jipsi.uuid)
    assert result["status"] == "ok"
    assert "befragung-mz-B1-MZ1.pdf" in result["files"]
    assert "screening-mz-B1-MZ1.pdf" in result["files"]
    assert "zusammenfassung.pdf" in result["files"]

    refreshed = storage.data.get_patient(patient.id)
    assert refreshed is not None
    assert refreshed.profile.get("zusammenfassung")
    reports = refreshed.profile.get("reports") or []
    assert len(reports) >= 1
    slot = reports[0]
    assert slot.get("befragung")
    assert slot.get("screening")
    assert storage.documents.exists(slot["befragung"])
    assert storage.documents.exists(refreshed.profile["zusammenfassung"])
    status_pdf = storage.documents.get(slot["gesundheitsstatus"])
    assert status_pdf is not None
    assert _pdf_pages(status_pdf) == 1


def _pdf_text_by_page(payload: bytes) -> list[str]:
    import io

    from pypdf import PdfReader

    return [(page.extract_text() or "") for page in PdfReader(io.BytesIO(payload)).pages]


@pytest.mark.skipif(
    __import__("sys").version_info < (3, 13),
    reason="gi_ps-Berichte brauchen Python 3.13",
)
def test_screening_pdf_marks_media_highlight_as_ai_assessment(tmp_path):
    storage = _bundle(tmp_path)
    patient = Patient(
        patient_number="1008",
        care_setting="stationaer",
        primary_diagnosis="F32.1",
        age=37,
        sex="f",
    )
    storage.data.upsert_patient(patient)
    now = utcnow()
    wave = MeasurementWave(
        patient_id=patient.id,
        wave_number=1,
        label="vor Aufnahme",
        access_code="ABCDEFGHJK",
        questionnaire_ids=["screening"],
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=3),
    )
    storage.data.upsert_wave(wave)
    screening = SurveySession(
        patient_id=patient.id,
        wave_id=wave.id,
        questionnaire_id="screening",
        status="completed",
        answers={"MEDIEN3": "Fortnite und Playstation zocken", "ALK1": 0},
        metrics={
            "addiction_free_text": {
                "item_id": "MEDIEN3",
                "raw_text": "Fortnite und Playstation zocken",
                "matches": [{"id": "gaming", "label_de": "Computerspiele / Gaming"}],
            }
        },
        completed_at=now,
    )
    storage.data.upsert_survey(screening)
    wave.session_uuids = [screening.uuid]
    storage.data.upsert_wave(wave)

    result = generate_reports_after_session(storage, screening.uuid)
    assert result["status"] == "ok"
    refreshed = storage.data.get_patient(patient.id)
    assert refreshed is not None
    slot = (refreshed.profile.get("reports") or [])[0]
    pages = _pdf_text_by_page(storage.documents.get(slot["screening"]))

    first_page = " ".join(pages[0].split())
    question = first_page.index("Womit verbringen Sie die meiste Zeit?")
    answer = first_page.index("Fortnite und Playstation zocken", question)
    notice = first_page.index(
        "Hinweis: Die Hervorhebung dieser Antwort wurde durch KI erstellt "
        "und muss durch Fachpersonal überprüft werden."
    )
    assert question < answer < notice

    whole = " ".join("\n".join(pages).split())
    assert (
        "Hinweis: Diese Einschätzung wurde durch KI (automatisierte Auswertung) erstellt "
        "und muss durch Fachpersonal überprüft werden."
    ) in whole


@pytest.mark.skipif(
    __import__("sys").version_info < (3, 13),
    reason="gi_ps-Berichte brauchen Python 3.13",
)
def test_screening_pdf_without_media_answer_has_no_highlight_notice(tmp_path):
    storage = _bundle(tmp_path)
    patient = Patient(patient_number="1009", care_setting="stationaer", age=30, sex="m")
    storage.data.upsert_patient(patient)
    now = utcnow()
    wave = MeasurementWave(
        patient_id=patient.id,
        wave_number=1,
        access_code="ABCDEFGHJL",
        questionnaire_ids=["screening"],
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=3),
    )
    storage.data.upsert_wave(wave)
    screening = SurveySession(
        patient_id=patient.id,
        wave_id=wave.id,
        questionnaire_id="screening",
        status="completed",
        answers={"ALK1": 0},
        completed_at=now,
    )
    storage.data.upsert_survey(screening)
    wave.session_uuids = [screening.uuid]
    storage.data.upsert_wave(wave)

    generate_reports_after_session(storage, screening.uuid)
    refreshed = storage.data.get_patient(patient.id)
    assert refreshed is not None
    slot = (refreshed.profile.get("reports") or [])[0]
    text = "\n".join(_pdf_text_by_page(storage.documents.get(slot["screening"])))
    assert "Hervorhebung dieser Antwort wurde durch KI" not in text
