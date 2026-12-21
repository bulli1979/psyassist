from __future__ import annotations

from prom_api.scoring import (
    burden_z_from_t,
    compute_metrics,
    normalize_answer_key,
    raw_sum_to_t,
    severity_band,
    sss8_band,
)


def test_normalize_limesurvey_keys():
    assert normalize_answer_key("PAF11T0") == "PAF11"
    assert normalize_answer_key("SRPPER11CAPST0") == "SRPPER11"
    assert normalize_answer_key("SSS8_3") == "SSS3"
    assert normalize_answer_key("EDDEP04") == "EDDEP04"


def test_raw_sum_to_t_matches_limesurvey_tables():
    assert raw_sum_to_t("funktion", 4) == 22.9
    assert raw_sum_to_t("funktion", 20) == 56.9
    assert raw_sum_to_t("schlaf", 9) == 48.4
    assert raw_sum_to_t("erschoepfung", 14) == 60.7
    assert raw_sum_to_t("schmerz", 7) == 53.9
    assert raw_sum_to_t("angst", 12) == 63.4
    assert raw_sum_to_t("depression", 10) == 58.9
    assert raw_sum_to_t("sozial", 11) == 42.3
    assert raw_sum_to_t("funktion", 3) is None


def test_burden_z_and_bands_match_index_example():
    # Patient 90 / Aufnahme aus document-cration/ausgabe/index.json
    assert burden_z_from_t(56.9, better=True) == -0.69
    assert burden_z_from_t(48.4, better=False) == -0.16
    assert burden_z_from_t(60.7, better=False) == 1.07
    assert severity_band(-0.69) == "unauffällig"
    assert severity_band(1.07) == "leicht auffällig"
    assert sss8_band(2) == "keine"
    assert sss8_band(10) == "medium"
    assert sss8_band(16) == "sehr schwer"


def _full_module2_answers() -> dict:
    """Vollständige Modul-2-Antworten (Rohsummen wie Index-Patient 90 Aufnahme)."""
    return {
        # funktion raw 20
        "PAF11T0": 5,
        "PAF21T0": 5,
        "PAF23T0": 5,
        "PAF53T0": 5,
        # schlaf raw 9
        "Sleep109T0": 2,
        "Sleep116T0": 2,
        "Sleep20T0": 3,
        "Sleep44T0": 2,
        # erschoepfung raw 14
        "HI07T0": 4,
        "AN3T0": 3,
        "FATEXP41T0": 4,
        "FATEXP40T0": 3,
        # schmerz: 2+1+1+3 = 7 with PAININ22 doubled → 2+1+1+3 = 7
        "PAININ9T0": 2,
        "PAININ22T0": 1,
        "PAININ31T0": 3,
        # angst raw 12
        "EDANX01T0": 3,
        "EDANX40T0": 3,
        "EDANX41T0": 3,
        "EDANX53T0": 3,
        # depression raw 10
        "EDDEP04T0": 3,
        "EDDEP06T0": 2,
        "EDDEP29T0": 3,
        "EDDEP41T0": 2,
        # sozial raw 11
        "SRPPER11CAPST0": 3,
        "SRPPER18CAPST0": 3,
        "SRPPER23CAPST0": 3,
        "SRPPER46CAPST0": 2,
        # sss raw 10
        "SSS1T0": 1,
        "SSS2T0": 1,
        "SSS3T0": 2,
        "SSS4T0": 1,
        "SSS5T0": 1,
        "SSS6T0": 2,
        "SSS7T0": 1,
        "SSS8T0": 1,
        "GLOBAL07T0": 2,
    }


def test_compute_metrics_empty():
    m = compute_metrics({})
    assert m["answered_count"] == 0
    assert m["scores"] == {}
    assert m["scoring"] == "limesurvey_promis_t"


def test_compute_metrics_clinic_path():
    m = compute_metrics(_full_module2_answers())
    scores = m["scores"]
    assert scores["funktion_raw"] == 20
    assert scores["funktion_t"] == 56.9
    assert scores["funktion_z"] == -0.69
    assert scores["schlaf_raw"] == 9
    assert scores["schlaf_z"] == -0.16
    assert scores["erschoepfung_z"] == 1.07
    assert scores["schmerz_raw"] == 7  # PAININ22 doppelt
    assert scores["schmerz_t"] == 53.9
    assert scores["angst_z"] == 1.34
    assert scores["depression_z"] == 0.89
    assert scores["sozial_z"] == 0.77
    assert scores["sss8_sum"] == 10
    assert scores["sss8_band"] == "medium"
    assert scores["schmerzstaerke"] == 2.0
    assert scores["schmerzstaerke_z"] == -0.24
    assert "gesamtwert_z" in scores


def test_compute_metrics_sss8_alias_and_invalid():
    m = compute_metrics({"SSS8_1": 1, "SSS8_2": 3, "GLOBAL02": "nope", "PAININ9": None})
    assert m["scores"]["sss8_sum"] == 4
    assert m["scores"]["sss8_band"] == "leicht"
    assert "depression_proxy_t" not in m["scores"]
    assert m["answered_count"] == 3


def test_pain_requires_all_items():
    m = compute_metrics({"PAININ9": 2, "PAININ22": 1})  # PAININ31 fehlt
    assert "schmerz_t" not in m["scores"]
    assert "schmerz_raw" not in m["scores"]
