from prom_api.clinic.diagnoses import collect_diagnoses, diagnosis_known


def test_empty_diagnosis_counts_as_known():
    assert diagnosis_known(None) is True
    assert diagnosis_known("  ") is True


def test_catalog_matches_code_or_full_label():
    assert diagnosis_known("F32.1") is True
    assert diagnosis_known("F32.1 Mittelgradige depressive Episode") is True
    assert diagnosis_known("kein-echter-code") is False


def test_collect_diagnoses_skips_blanks_and_duplicates():
    result = collect_diagnoses(
        primary=" F32.1 ",
        organic="K50.0",
        psychic="f32.1",
        extra=["", "K50.0"],
    )
    assert result == ["F32.1", "K50.0"]
