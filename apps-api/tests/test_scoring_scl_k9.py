"""Tests für SCL-K-9 Scoring (Petrowski et al. 2019)."""

from __future__ import annotations

import pytest

from prom_api.scoring_scl_k9 import (
    age_band,
    gsi_mean,
    percentile_for,
    score_scl_k9,
    sum_score,
)


def test_sum_and_gsi():
    items = [0, 0, 0, 0, 0, 0, 0, 0, 0]
    assert sum_score(items) == 0
    assert gsi_mean(0) == 0.0
    items = [4] * 9
    assert sum_score(items) == 36
    assert gsi_mean(36) == 4.0


def test_age_band():
    assert age_band(14) == "14-24"
    assert age_band(48) == "45-54"
    assert age_band(80) == "75-94"


def test_percentile_male_known_row():
    # Table 5: male 45–54, sum 0 → 34.7
    assert percentile_for(0, "m", 50) == 34.7
    # sum 10 → 92.6
    assert percentile_for(10, "männlich", 50) == 92.6


def test_percentile_female_known_row():
    # Table 6: female 35–44, sum 0 → 30.2
    assert percentile_for(0, "w", 40) == 30.2
    # sum 20 → 98.6
    assert percentile_for(20, "female", 40) == 98.6


def test_score_bundle():
    out = score_scl_k9([1, 1, 1, 1, 1, 1, 1, 1, 1], sex="f", age=30)
    assert out["sum_score"] == 9
    assert out["gsi_mean"] == 1.0
    assert out["age_band"] == "25-34"
    assert out["percentile"] == 89.3


def test_rejects_bad_item():
    with pytest.raises(ValueError):
        sum_score([0, 0, 0, 0, 0, 0, 0, 0, 5])
