from prom_api.storage.factory import build_storage
from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)


def test_local_strategies_build_file_stores(tmp_path):
    bundle = build_storage(
        {
            "root": str(tmp_path),
            "data": {"strategy": "local"},
            "vector": {"strategy": "local"},
            "graph": {"strategy": "local"},
            "documents": {"strategy": "local"},
        }
    )
    assert isinstance(bundle.data, LocalDataStore)
    assert isinstance(bundle.vector, LocalVectorStore)
    assert isinstance(bundle.graph, LocalGraphStore)
    assert isinstance(bundle.documents, LocalDocumentStore)
    assert bundle.meta == {
        "data": "local",
        "vector": "local",
        "graph": "local",
        "documents": "local",
    }
    assert (tmp_path / "db").is_dir()
