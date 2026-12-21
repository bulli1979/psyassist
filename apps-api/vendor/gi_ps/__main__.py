"""Entry: ``python -m gi_ps`` aus ``document-cration/`` (PYTHONPATH=.)."""

from __future__ import annotations

import sys
from pathlib import Path


def _bootstrap() -> None:
    """Bytecode-Module und optionale .py-Overrides wie die API laden."""
    root = Path(__file__).resolve().parent
    api_src = root.parents[1] / "apps-api" / "src"
    if api_src.is_dir():
        sys.path.insert(0, str(api_src))
    from prom_api.ingest.gi_ps_pdf import (  # noqa: WPS433
        _ensure_package,
        _load,
        load_gi_ps,
    )

    load_gi_ps()
    _load("config", root)
    _ensure_package("gi_ps.export", root / "export")
    _load("export.patient_record", root)
    _load("export.index_file", root)
    _ensure_package("gi_ps.rag", root / "rag")
    for name in (
        "rag.document",
        "rag.builder",
        "rag.jsonl",
        "rag.ports",
        "rag.qdrant",
        "sources.base",
        "sources.excel_source",
        "sources.api_source",
        "application.settings",
        "application.pipeline",
        "cli",
    ):
        _load(name, root)


def main() -> None:
    _bootstrap()
    from gi_ps.cli import main as cli_main

    cli_main()


if __name__ == "__main__":
    main()
