from __future__ import annotations

import pytest

from prom_api.catalog import clear_catalog_cache, load_catalog
from prom_api.questionnaires.loader import (
    clear_questionnaire_caches,
    list_questionnaires,
    load_questionnaire,
    resolve_questionnaire_definition,
)


@pytest.fixture(autouse=True)
def _clear_caches():
    clear_questionnaire_caches()
    clear_catalog_cache()
    yield
    clear_questionnaire_caches()
    clear_catalog_cache()


def test_registry_lists_jipsi_and_screening():
    items = list_questionnaires()
    ids = {i["id"] for i in items}
    assert {"jipsi", "screening"} <= ids
    assert any(i["is_default"] for i in items if i["id"] == "jipsi")


def test_jipsi_resolves_options_from_sets():
    resolved = resolve_questionnaire_definition("jipsi")
    assert resolved.id == "jipsi"
    assert len(resolved.items) == 46
    assert not any(item.id in {"Q01", "Q02"} for item in resolved.items)
    assert not any(item.id.startswith("Q13") for item in resolved.items)
    eddep = next(i for i in resolved.items if i.id == "EDDEP04")
    assert eddep.type == "likert"
    assert eddep.domain == "depression"
    assert len(eddep.options) == 5
    assert eddep.options[0].label


def test_pds_icd11_has_fourteen_items():
    resolved = resolve_questionnaire_definition("pds_icd11")
    assert len(resolved.items) == 14
    assert resolved.items[0].id == "PDS01"
    assert len(resolved.items[0].options) == 5
    assert resolved.items[10].id == "PDS11"
    assert len(resolved.items[10].options) == 4


def test_lpfs_bf_has_twelve_items():
    resolved = resolve_questionnaire_definition("lpfs_bf")
    assert len(resolved.items) == 12
    assert resolved.items[0].id == "LPFS01"
    assert [opt.value for opt in resolved.items[0].options] == [1, 2, 3, 4]


def test_opd_sf_has_twelve_items():
    resolved = resolve_questionnaire_definition("opd_sf")
    assert len(resolved.items) == 12
    first = resolved.items[0]
    assert first.id == "OPDSF01"
    assert [opt.label for opt in first.options] == [
        "trifft gar nicht zu",
        "trifft eher nicht zu",
        "trifft teils /teils zu",
        "trifft eher zu",
        "trifft völlig zu",
    ]


def test_screening_known_items():
    q = load_questionnaire("screening")
    ids = {i.id for i in q.items}
    assert {
        "ESS1",
        "ESS2",
        "ESS3",
        "TRAUMA1",
        "TRAUMA_VIOLENCE",
        "ALK1",
        "SV1",
        "MEDIEN1",
        "MEDIK_OPIATE",
        "Q13_1",
    } <= ids
    assert next(i for i in q.items if i.id == "MEDIEN3").type == "text"
    illness = next(
        i for i in resolve_questionnaire_definition("screening").items if i.id == "Q13_1"
    )
    assert {opt.label for opt in illness.options} == {"Ja", "Nein"}


def test_load_catalog_default_is_jipsi():
    catalog = load_catalog()
    assert catalog.version.startswith("jipsi-")
    assert not any(item.id in {"Q01", "Q02"} for item in catalog.items)


def test_load_catalog_screening():
    catalog = load_catalog("screening")
    assert catalog.version.startswith("screening-")
    assert any(i.id == "ESS1" for i in catalog.items)


def test_unknown_questionnaire():
    with pytest.raises(KeyError):
        load_catalog("does-not-exist")


def test_survey_api_questionnaires_and_definition(client):
    r = client.get("/survey/questionnaires")
    assert r.status_code == 200
    items = r.json()["items"]
    ids = {i["id"] for i in items}
    assert "jipsi" in ids and "screening" in ids
    jipsi_meta = next(i for i in items if i["id"] == "jipsi")
    assert jipsi_meta["file"] == "jipsi.v1.json"
    assert jipsi_meta["status"] == "active"

    types = client.get("/survey/question-types")
    assert types.status_code == 200
    type_ids = {t["id"] for t in types.json()["types"]}
    assert {"likert", "choice", "scale10", "number", "text", "code"} <= type_ids

    jipsi = client.get("/survey/definition")
    assert jipsi.status_code == 200
    assert jipsi.json()["id"] == "jipsi"
    assert jipsi.json()["file"] == "jipsi.v1.json"
    assert "items" not in jipsi.json()

    screening = client.get("/survey/definition", params={"questionnaire": "screening"})
    assert screening.status_code == 200
    assert screening.json()["id"] == "screening"
    assert screening.json()["file"] == "screening.v1.json"


def test_admin_patch_questionnaire_status(client, auth_headers):
    before = client.get("/admin/questionnaires?include_drafts=true", headers=auth_headers)
    assert before.status_code == 200
    assert any(i["id"] == "scl_k9" for i in before.json()["items"])

    patched = client.patch(
        "/admin/questionnaires/scl_k9",
        headers=auth_headers,
        json={"status": "active"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "active"
    assert patched.json()["file"] == "scl_k9.v1.json"

    active = client.get("/survey/questionnaires")
    assert "scl_k9" in {i["id"] for i in active.json()["items"]}
