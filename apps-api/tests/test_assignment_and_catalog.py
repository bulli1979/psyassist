import pytest

from prom_api.clinic.assignment_params import allowed_assignment_param_ids, list_assignment_params
from prom_api.clinic.catalog_service import create_therapy, update_therapy
from prom_api.models import TherapyCreate, TherapyUpdate
from prom_api.storage import StorageBundle
from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)


def test_assignment_catalog_has_unique_ids():
    params = list_assignment_params()
    ids = [item["id"] for item in params]
    assert ids
    assert len(ids) == len(set(ids))
    assert ids[0] in allowed_assignment_param_ids()


def test_blank_therapy_name_is_rejected(tmp_path):
    storage = StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )
    with pytest.raises(ValueError, match="leer"):
        create_therapy(storage, TherapyCreate(name="   "))


def test_missing_therapy_update_raises(tmp_path):
    storage = StorageBundle(
        data=LocalDataStore(tmp_path / "db"),
        vector=LocalVectorStore(tmp_path / "v"),
        graph=LocalGraphStore(tmp_path / "g"),
        documents=LocalDocumentStore(tmp_path / "d"),
        meta={},
    )
    with pytest.raises(LookupError, match="nicht gefunden"):
        update_therapy(storage, "fehlt", TherapyUpdate(name="Neu"))
