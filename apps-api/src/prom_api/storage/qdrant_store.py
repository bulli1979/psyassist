from __future__ import annotations

from typing import Any

import httpx


class QdrantVectorStore:
    def __init__(self, url: str, collection: str = "gi_ps_prom") -> None:
        self.url = url.rstrip("/")
        self.collection = collection
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        with httpx.Client(timeout=10.0) as client:
            r = client.get(f"{self.url}/collections/{self.collection}")
            if r.status_code == 200:
                return
            client.put(
                f"{self.url}/collections/{self.collection}",
                json={"vectors": {"size": 8, "distance": "Cosine"}},
            )

    def upsert(self, point_id: str, vector: list[float], payload: dict[str, Any]) -> None:
        with httpx.Client(timeout=30.0) as client:
            client.put(
                f"{self.url}/collections/{self.collection}/points",
                json={"points": [{"id": point_id, "vector": vector, "payload": payload}]},
            )

    def search(
        self,
        vector: list[float],
        top_k: int = 6,
        patient_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        body: dict[str, Any] = {"vector": vector, "limit": top_k, "with_payload": True}
        if patient_ids:
            body["filter"] = {
                "should": [
                    {"key": "patient_id", "match": {"value": patient_id}}
                    for patient_id in sorted(patient_ids)
                ]
            }
        with httpx.Client(timeout=30.0) as client:
            r = client.post(
                f"{self.url}/collections/{self.collection}/points/search",
                json=body,
            )
            r.raise_for_status()
            return [
                {
                    "id": hit.get("id"),
                    "score": hit.get("score"),
                    "payload": hit.get("payload") or {},
                }
                for hit in r.json().get("result", [])
            ]
