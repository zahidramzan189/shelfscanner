"""Object storage adapter: local filesystem (dev) or any S3-compatible service (prod)."""
from __future__ import annotations

import os
import re
import uuid
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings

_KEY_RE = re.compile(r"^[a-z_]+/(?:[0-9a-f\-]{36}/)?[0-9a-f\-]{36}(?:_thumb)?\.(?:jpg|png|webp|npz)$")


def new_key(prefix: str, ext: str, owner: uuid.UUID | None = None) -> str:
    """Server-generated keys only — user-supplied filenames never reach the filesystem."""
    if prefix not in {"covers", "scans", "avatars", "features"}:
        raise ValueError("invalid storage prefix")
    mid = f"{owner}/" if owner else ""
    return f"{prefix}/{mid}{uuid.uuid4()}.{ext}"


def thumb_key_for(key: str) -> str:
    base, ext = key.rsplit(".", 1)
    return f"{base}_thumb.{ext}"


def is_valid_key(key: str) -> bool:
    return bool(_KEY_RE.match(key))


class LocalStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        if not is_valid_key(key):
            raise ValueError("invalid storage key")
        p = (self.root / key).resolve()
        if self.root not in p.parents:
            raise ValueError("path traversal")
        return p

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, p)

    def get(self, key: str) -> bytes | None:
        p = self._path(key)
        return p.read_bytes() if p.exists() else None

    def delete(self, key: str) -> None:
        p = self._path(key)
        if p.exists():
            p.unlink()

    def health(self) -> dict:
        return {"backend": "local", "ok": os.access(self.root, os.W_OK)}


class S3Storage:  # pragma: no cover - needs a live bucket
    def __init__(self, bucket: str, endpoint_url: str | None, region: str | None) -> None:
        import boto3
        self.bucket = bucket
        self.s3 = boto3.client("s3", endpoint_url=endpoint_url, region_name=region)

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        if not is_valid_key(key):
            raise ValueError("invalid storage key")
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)

    def get(self, key: str) -> bytes | None:
        try:
            return self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except self.s3.exceptions.NoSuchKey:
            return None

    def delete(self, key: str) -> None:
        self.s3.delete_object(Bucket=self.bucket, Key=key)

    def health(self) -> dict:
        try:
            self.s3.head_bucket(Bucket=self.bucket)
            return {"backend": "s3", "ok": True}
        except Exception as exc:
            return {"backend": "s3", "ok": False, "error": type(exc).__name__}


@lru_cache(maxsize=1)
def get_storage():
    s = get_settings()
    if s.storage_backend == "s3":
        return S3Storage(s.s3_bucket or "", s.s3_endpoint_url, s.s3_region)
    return LocalStorage(s.storage_local_dir)
