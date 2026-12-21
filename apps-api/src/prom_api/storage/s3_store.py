from __future__ import annotations

import os
from typing import Any


class S3DocumentStore:
    """Minimal S3-compatible put/get via HTTP (MinIO-friendly). Prefer boto3 in prod."""

    def __init__(self, bucket: str, endpoint: str | None = None, prefix: str = "prom") -> None:
        self.bucket = bucket
        self.endpoint = (endpoint or "").rstrip("/")
        self.prefix = prefix.strip("/")
        self.access_key = os.getenv("S3_ACCESS_KEY", "minioadmin")
        self.secret_key = os.getenv("S3_SECRET_KEY", "minioadmin")

    def _key(self, key: str) -> str:
        return f"{self.prefix}/{key}" if self.prefix else key

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        try:
            import boto3  # type: ignore
        except ImportError as e:
            raise RuntimeError(
                "storage.documents.strategy=s3 erfordert boto3. "
                "pip install boto3 oder strategy=local nutzen."
            ) from e
        client_kwargs: dict[str, Any] = {
            "aws_access_key_id": self.access_key,
            "aws_secret_access_key": self.secret_key,
        }
        if self.endpoint:
            client_kwargs["endpoint_url"] = self.endpoint
        client = boto3.client("s3", **client_kwargs)
        full = self._key(key)
        client.put_object(Bucket=self.bucket, Key=full, Body=data, ContentType=content_type)
        return full

    def get(self, key: str) -> bytes | None:
        try:
            import boto3  # type: ignore
        except ImportError:
            return None
        client_kwargs: dict[str, Any] = {
            "aws_access_key_id": self.access_key,
            "aws_secret_access_key": self.secret_key,
        }
        if self.endpoint:
            client_kwargs["endpoint_url"] = self.endpoint
        client = boto3.client("s3", **client_kwargs)
        full = self._key(key)
        try:
            obj = client.get_object(Bucket=self.bucket, Key=full)
            return obj["Body"].read()
        except Exception:
            return None

    def exists(self, key: str) -> bool:
        return self.get(key) is not None
