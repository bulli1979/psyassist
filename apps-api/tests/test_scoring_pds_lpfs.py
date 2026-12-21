from prom_api.scoring import compute_metrics_for_questionnaire, pds_icd11_item_score


def test_pds_icd11_item_score_mapping():
    assert pds_icd11_item_score(1, 2) == 0
    assert pds_icd11_item_score(1, 0) == 2
    assert pds_icd11_item_score(12, 3) == 3


def test_pds_icd11_sum_all_neutral():
    answers = {f"PDS{i:02d}": 2 for i in range(1, 11)}
    answers.update({f"PDS{i:02d}": 0 for i in range(11, 15)})
    out = compute_metrics_for_questionnaire("pds_icd11", answers)
    assert out["scores"]["pds_sum"] == 0


def test_lpfs_bf_subscale_sums():
    answers = {f"LPFS{i:02d}": 2 for i in range(1, 13)}
    out = compute_metrics_for_questionnaire("lpfs_bf", answers)
    assert out["scores"]["lpfs_sum"] == 24
    assert out["scores"]["lpfs_self"] == 12
    assert out["scores"]["lpfs_interpersonal"] == 12