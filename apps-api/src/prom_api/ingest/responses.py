"""Rohantworten → RAG-Dokumente inkl. berechneter Kennzahlen."""

from __future__ import annotations

from typing import Any

from prom_api.scoring import compute_metrics, metrics_to_text_lines


def responses_to_documents(
    responses: list[dict[str, Any]],
    *,
    survey_id: str,
    source: str = "import",
    id_prefix: str | None = None,
) -> list[dict[str, Any]]:
    prefix = id_prefix or source
    docs: list[dict[str, Any]] = []
    for i, resp in enumerate(responses):
        rid = str(resp.get("id") or resp.get("response_id") or resp.get("token") or i)
        parts: list[str] = []
        for key, val in resp.items():
            if str(key).startswith("_") or val is None or val == "":
                continue
            if key.lower() in {"id", "submitdate", "startdate", "datestamp", "token"}:
                parts.append(f"{key}: {val}")
            else:
                parts.append(f"{key}={val}")
        metrics = compute_metrics(resp)
        parts.extend(metrics_to_text_lines(metrics))
        text = "\n".join(parts).strip()
        if not text:
            continue
        docs.append(
            {
                "id": f"{prefix}-{survey_id}-{rid}",
                "text": text,
                "source": source,
                "survey_id": str(survey_id),
                "response_id": rid,
                "lang": "de",
                "metrics": metrics,
            }
        )
    return docs
