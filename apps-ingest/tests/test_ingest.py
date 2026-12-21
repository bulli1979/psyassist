from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from embeddings import HashEmbedder  # noqa: E402
from ingest import ingest_index, load_cfg  # noqa: E402


def test_load_cfg_from_file(tmp_path, monkeypatch):
    cfg = tmp_path / "ingest.yaml"
    cfg.write_text(
        "api_base_url: http://x\nwatch_dir: /w\nembedding:\n  provider: hash\n  model: x\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("INGEST_CONFIG", str(cfg))
    loaded = load_cfg()
    assert loaded["api_base_url"] == "http://x"
    assert loaded["embedding"]["provider"] == "hash"


def test_ingest_index_writes_vectors_and_meta(tmp_path, monkeypatch):
    monkeypatch.setenv("VECTOR_OUT", str(tmp_path / "vectors"))
    src = tmp_path / "index.json"
    src.write_text(
        json.dumps(
            {
                "items": [
                    {"id": "1", "text": "Schmerzbericht Patient A"},
                    {"id": "2", "summary": "Fatigue Hinweis"},
                    {"id": "3"},
                ]
            }
        ),
        encoding="utf-8",
    )
    emb = HashEmbedder(dim=16)
    n = ingest_index(src, {"embedding": {"provider": "hash", "model": "hash"}}, emb)
    assert n == 2
    index = json.loads((tmp_path / "vectors" / "index.json").read_text(encoding="utf-8"))
    assert index["meta"]["embedding_dim"] == 16
    assert len(index["points"]["1"]["vector"]) == 16
    assert index["points"]["1"]["payload"]["lang"] == "de"


def test_ingest_index_plain_list(tmp_path, monkeypatch):
    monkeypatch.setenv("VECTOR_OUT", str(tmp_path / "vectors"))
    src = tmp_path / "docs.json"
    src.write_text(json.dumps([{"patient_number": "P1", "text": "Hallo"}]), encoding="utf-8")
    assert ingest_index(src, {}, HashEmbedder(dim=8)) == 1
