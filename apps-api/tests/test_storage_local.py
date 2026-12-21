from __future__ import annotations

import pytest

from prom_api.models import Medication, Patient, SurveySession
from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)
from prom_api.storage.paths import assert_safe_segment, resolve_under


def test_patient_roundtrip(tmp_path):
    store = LocalDataStore(tmp_path / "db")
    p = Patient(
        external_ref="X1",
        age=40,
        sex="m",
        diagnoses=["K50"],
        medications=[Medication(name="A", dose="1")],
    )
    store.upsert_patient(p)
    got = store.get_patient(p.id)
    assert got is not None
    assert got.external_ref == "X1"
    assert len(store.list_patients()) == 1


def test_survey_draft_and_list(tmp_path):
    store = LocalDataStore(tmp_path / "db")
    p = Patient(age=20, sex="f")
    store.upsert_patient(p)
    s = SurveySession(patient_id=p.id, answers={"A": 1})
    store.upsert_survey(s)
    assert store.get_survey(s.uuid).answers["A"] == 1
    assert len(store.list_surveys_for_patient(p.id)) == 1


def test_vector_search_ranking(tmp_path):
    vs = LocalVectorStore(tmp_path / "v")
    vs.upsert("a", [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], {"text": "a"})
    vs.upsert("b", [0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], {"text": "b"})
    hits = vs.search([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], top_k=1)
    assert hits[0]["id"] == "a"


def test_graph_similar(tmp_path):
    g = LocalGraphStore(tmp_path / "g")
    a = Patient(age=40, sex="f", diagnoses=["K50.0", "K51"])
    b = Patient(age=42, sex="f", diagnoses=["K50.0"])
    c = Patient(age=20, sex="m", diagnoses=["J45"])
    for p in (a, b, c):
        g.upsert_patient_node(p)
    res = g.similar(diagnoses=["K50.0"], age=40, sex="f", exclude_id=a.id, limit=5)
    assert any(r["id"] == b.id for r in res)
    assert all(r["id"] != c.id or r.get("score", 0) > 0 for r in res)


def test_document_nested_key(tmp_path):
    docs = LocalDocumentStore(tmp_path / "d")
    docs.put("reports/r1.pdf", b"%PDF", "application/pdf")
    assert docs.exists("reports/r1.pdf")
    assert docs.get("reports/r1.pdf") == b"%PDF"


@pytest.mark.security
@pytest.mark.parametrize(
    "bad",
    ["../etc/passwd", "..\\windows", "a/b", "a\\b", "", "with space", "../../x"],
)
def test_reject_unsafe_segments(bad):
    with pytest.raises(ValueError):
        assert_safe_segment(bad)


@pytest.mark.security
def test_path_traversal_patient_get(tmp_path):
    store = LocalDataStore(tmp_path / "db")
    with pytest.raises(ValueError):
        store.get_patient("../secret")


@pytest.mark.security
def test_path_traversal_document(tmp_path):
    docs = LocalDocumentStore(tmp_path / "d")
    with pytest.raises(ValueError):
        docs.put("../outside.txt", b"x")
    with pytest.raises(ValueError):
        docs.get("ok/../../outside")


def test_resolve_under_stays_in_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    p = resolve_under(root, "a.json")
    assert p.parent == root.resolve()
