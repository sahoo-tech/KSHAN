"""Object storage abstraction supporting local development adapter and S3-compatible storage."""
from __future__ import annotations

import os
import re
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import ValidationError

_SAFE_EXT = re.compile(r"^\.[a-zA-Z0-9]{1,10}$")


def sanitize_extension(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    return ext if _SAFE_EXT.match(ext) else ".bin"


class StorageAdapter(ABC):
    name: str

    @abstractmethod
    async def save_bytes(self, *, prefix: str, filename: str, data: bytes) -> str:
        """Persist bytes and return an opaque storage key."""

    @abstractmethod
    async def read_bytes(self, storage_key: str) -> bytes:
        """Read bytes back from storage key."""


class LocalStorageAdapter(StorageAdapter):
    name = "local_fs"

    def __init__(self, base_path: str) -> None:
        self.base_path = Path(base_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    async def save_bytes(self, *, prefix: str, filename: str, data: bytes) -> str:
        safe_prefix = re.sub(r"[^a-zA-Z0-9/_-]", "_", prefix).strip("/")
        ext = sanitize_extension(filename)
        key = f"{safe_prefix}/{uuid.uuid4().hex}{ext}"
        target = (self.base_path / key).resolve()
        if not str(target).startswith(str(self.base_path)):
            raise ValidationError("Invalid storage path.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    async def read_bytes(self, storage_key: str) -> bytes:
        target = (self.base_path / storage_key).resolve()
        if not str(target).startswith(str(self.base_path)) or not target.exists():
            raise FileNotFoundError(f"Object not found: {storage_key}")
        return target.read_bytes()


class S3StorageAdapter(StorageAdapter):
    name = "s3"

    def __init__(self) -> None:
        import boto3

        s = get_settings()
        self.bucket = s.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=s.s3_endpoint_url or None,
            aws_access_key_id=s.s3_access_key_id,
            aws_secret_access_key=s.s3_secret_access_key,
            region_name=s.s3_region,
        )

    async def save_bytes(self, *, prefix: str, filename: str, data: bytes) -> str:
        safe_prefix = re.sub(r"[^a-zA-Z0-9/_-]", "_", prefix).strip("/")
        key = f"{safe_prefix}/{uuid.uuid4().hex}{sanitize_extension(filename)}"
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)
        return key

    async def read_bytes(self, storage_key: str) -> bytes:
        resp = self.client.get_object(Bucket=self.bucket, Key=storage_key)
        return resp["Body"].read()


def get_storage_adapter() -> StorageAdapter:
    s = get_settings()
    if s.storage_backend == "s3" and s.s3_access_key_id and s.s3_secret_access_key:
        return S3StorageAdapter()
    return LocalStorageAdapter(s.local_storage_path)
