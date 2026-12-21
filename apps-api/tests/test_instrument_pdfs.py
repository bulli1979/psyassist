from prom_api.models import SurveySession
from prom_api.reports.instrument_pdfs import (
    write_ace_d_pdf,
    write_lpfs_bf_pdf,
    write_opd_sf_pdf,
    write_pds_icd11_pdf,
)


def test_ace_d_pdf_counts_yes_answers(tmp_path):
    path = tmp_path / "ace.pdf"
    session = SurveySession(
        patient_id="p1",
        questionnaire_id="ace_d",
        answers={"ACE1": 1, "ACE2": 0},
    )
    scored = write_ace_d_pdf(path, session, patient_label="12", mz="1")
    assert scored["sum_score"] == 1
    assert path.read_bytes().startswith(b"%PDF")


def test_opd_sf_pdf_sums_answered_items(tmp_path):
    path = tmp_path / "opd.pdf"
    session = SurveySession(
        patient_id="p1",
        questionnaire_id="opd_sf",
        answers={"OPDSF01": 2, "OPDSF02": 4},
    )
    scored = write_opd_sf_pdf(path, session, patient_label="12", mz="1")
    assert scored["n"] >= 1
    assert path.read_bytes().startswith(b"%PDF")


def test_pds_icd11_pdf_maps_five_point_items(tmp_path):
    path = tmp_path / "pds.pdf"
    session = SurveySession(
        patient_id="p1",
        questionnaire_id="pds_icd11",
        answers={"PDS01": 2, "PDS11": 1},
    )
    scored = write_pds_icd11_pdf(path, session, patient_label="12", mz="2")
    assert scored["sum_score"] == 1
    assert path.read_bytes().startswith(b"%PDF")


def test_lpfs_bf_pdf_sums_subscales(tmp_path):
    path = tmp_path / "lpfs.pdf"
    session = SurveySession(
        patient_id="p1",
        questionnaire_id="lpfs_bf",
        answers={"LPFS01": 2, "LPFS07": 3},
    )
    scored = write_lpfs_bf_pdf(path, session, patient_label="12", mz="2")
    assert scored["sum_score"] == 5
    assert scored["self_sum"] == 2
    assert scored["interpersonal_sum"] == 3
    assert path.read_bytes().startswith(b"%PDF")
