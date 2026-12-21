import io
import zipfile
from xml.etree import ElementTree

from prom_api.clinic.survey_export import anonymous_ids, build_survey_workbook
from prom_api.deps import get_storage
from prom_api.models import Patient, SurveySession

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _sheets(payload: bytes) -> dict[str, list[list[str]]]:
    archive = zipfile.ZipFile(io.BytesIO(payload))
    workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
    names = [sheet.attrib["name"] for sheet in workbook.findall("m:sheets/m:sheet", NS)]
    result: dict[str, list[list[str]]] = {}
    for index, name in enumerate(names, start=1):
        root = ElementTree.fromstring(archive.read(f"xl/worksheets/sheet{index}.xml"))
        rows = []
        for row in root.findall("m:sheetData/m:row", NS):
            values = []
            for cell in row.findall("m:c", NS):
                text = cell.find("m:is/m:t", NS)
                number = cell.find("m:v", NS)
                if text is not None:
                    values.append(text.text or "")
                elif number is not None:
                    values.append(number.text or "")
                else:
                    values.append("")
            rows.append(values)
        result[name] = rows
    return result


def test_workbook_has_sheet_per_wave_and_stable_anonymous_ids(client):
    storage = get_storage()
    first = Patient(id="pa", patient_number="1001", first_name="Anna", last_name="Keller", age=30, sex="f")
    second = Patient(id="pb", patient_number="10002", first_name="Ben", last_name="Berg", age=41, sex="m")
    storage.data.upsert_patient(first)
    storage.data.upsert_patient(second)

    from prom_api.models import MeasurementWave, utcnow
    from datetime import timedelta

    now = utcnow()
    for patient, wave_number, answer in ((first, 1, 2), (first, 2, 3), (second, 1, 1)):
        wave = MeasurementWave(
            patient_id=patient.id,
            wave_number=wave_number,
            access_code=f"CODE{patient.id}{wave_number}",
            valid_from=now,
            valid_until=now + timedelta(days=4),
        )
        session = SurveySession(
            patient_id=patient.id,
            questionnaire_id="scl_k9",
            wave_id=wave.id,
            status="completed",
            completed_at=now,
            respondent_age=patient.age,
            answers={f"SCL{i}": answer for i in range(1, 10)},
            metrics={"scores": {"scl_sum": answer * 9, "scl_percentile": 90.0}},
        )
        wave.session_uuids = [session.uuid]
        storage.data.upsert_wave(wave)
        storage.data.upsert_survey(session)

    payload = build_survey_workbook(storage, [first, second])
    sheets = _sheets(payload)
    assert "MZ1" in sheets
    assert "MZ2" in sheets

    mapping = anonymous_ids(storage)
    assert set(mapping.values()) == {1, 2}
    assert anonymous_ids(storage) == mapping

    mz1 = sheets["MZ1"]
    assert mz1[1][:3] == ["Anonyme Patientennummer", "Behandlung", "Alter zum Messzeitpunkt"]
    assert any("SCL-K-9 · SCL1" in cell for cell in mz1[1])
    assert any("Auswertung: scl_sum" in cell for cell in mz1[1])

    ids_mz1 = {row[0] for row in mz1[2:] if row}
    ids_mz2 = {row[0] for row in sheets["MZ2"][2:] if row}
    assert ids_mz1 == {str(mapping["pa"]), str(mapping["pb"])}
    assert str(mapping["pa"]) in ids_mz2

    joined = "\n".join(" ".join(row) for rows in sheets.values() for row in rows)
    assert "Anna" not in joined
    assert "Keller" not in joined
    assert "10002" not in joined

    sum_col = next(i for i, cell in enumerate(mz1[1]) if "Auswertung: scl_sum" in cell)
    anna_row = next(row for row in mz1[2:] if row[0] == str(mapping["pa"]))
    assert anna_row[2] == "30"
    assert anna_row[sum_col] == "18"


def test_measurements_xlsx_endpoint_requires_auth_and_returns_workbook(client, auth_headers):
    denied = client.get("/graph/measurements.xlsx")
    assert denied.status_code == 401

    created = client.post(
        "/graph/patients",
        headers=auth_headers,
        json={
            "patient_number": "1001",
            "first_name": "Anna",
            "last_name": "Keller",
            "care_setting": "ambulant",
            "primary_diagnosis": "F32.1",
            "age": 30,
            "sex": "f",
            "diagnoses": [],
            "medications": [],
        },
    )
    assert created.status_code == 201

    response = client.get(
        "/graph/measurements.xlsx",
        headers=auth_headers,
        params={"status": "all"},
    )
    assert response.status_code == 200
    assert "spreadsheetml.sheet" in response.headers["content-type"]
    assert response.headers["content-disposition"].endswith('.xlsx"')
    assert response.content.startswith(b"PK")
    sheets = _sheets(response.content)
    assert "Hinweise" in sheets
    joined = "\n".join(" ".join(row) for rows in sheets.values() for row in rows)
    assert "Anna" not in joined
    assert "Keller" not in joined


def test_export_includes_pds_and_lpfs_scores():
    from prom_api.clinic.survey_export import build_survey_workbook as build

    storage = get_storage()
    patient = Patient(id="pc", patient_number="1003", first_name="Clara", last_name="Dorn", age=28, sex="f")
    storage.data.upsert_patient(patient)
    from datetime import timedelta

    from prom_api.models import MeasurementWave, utcnow

    now = utcnow()
    wave = MeasurementWave(
        patient_id=patient.id,
        wave_number=1,
        access_code="CODEPC1",
        valid_from=now,
        valid_until=now + timedelta(days=4),
    )
    sessions = [
        SurveySession(
            patient_id=patient.id,
            questionnaire_id="pds_icd11",
            wave_id=wave.id,
            status="completed",
            completed_at=now,
            respondent_age=28,
            answers={"PDS01": 2},
            metrics={"scores": {"pds_sum": 4}},
        ),
        SurveySession(
            patient_id=patient.id,
            questionnaire_id="lpfs_bf",
            wave_id=wave.id,
            status="completed",
            completed_at=now,
            respondent_age=28,
            answers={"LPFS01": 3},
            metrics={"scores": {"lpfs_sum": 30, "lpfs_self": 15, "lpfs_interpersonal": 15}},
        ),
    ]
    wave.session_uuids = [session.uuid for session in sessions]
    storage.data.upsert_wave(wave)
    for session in sessions:
        storage.data.upsert_survey(session)

    sheets = _sheets(build(storage, [patient]))
    header = sheets["MZ1"][1]
    assert any("Auswertung: pds_sum" in cell for cell in header)
    assert any("Auswertung: lpfs_sum" in cell for cell in header)
    assert any("Auswertung: lpfs_self" in cell for cell in header)
    assert any("Auswertung: lpfs_interpersonal" in cell for cell in header)
    row = sheets["MZ1"][2]
    assert row[header.index(next(cell for cell in header if "Auswertung: pds_sum" in cell))] == "4"
    assert row[header.index(next(cell for cell in header if "Auswertung: lpfs_sum" in cell))] == "30"
