"""
SovereignStorage: On-Premise Object Bucket Storage (Firebase Cloud Storage Clone).
Stores files, P&ID images, NDT radiographs, and reports locally with SHA-256 digital seals.
"""

import hashlib
import json
import mimetypes
import os
import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from sovereign_workbench.common.logger import get_logger

logger = get_logger("sovereign_storage")


class BlobMetadata(BaseModel):
    name: str
    bucket: str
    size_bytes: int
    content_type: str = "application/octet-stream"
    sha256_hash: str
    created_time: float = Field(default_factory=time.time)
    custom_metadata: Dict[str, Any] = Field(default_factory=dict)


class Bucket:
    """Represents an isolated object storage bucket."""

    def __init__(self, name: str, root_dir: str):
        self.name = name
        self.bucket_dir = os.path.join(root_dir, name)
        os.makedirs(self.bucket_dir, exist_ok=True)

    def upload_bytes(
        self,
        blob_name: str,
        data: bytes,
        content_type: Optional[str] = None,
        custom_metadata: Optional[Dict[str, Any]] = None,
    ) -> BlobMetadata:
        """Uploads raw bytes to the bucket and creates an SHA-256 sidecar."""
        # Sanitize filename
        safe_name = os.path.basename(blob_name)
        target_path = os.path.join(self.bucket_dir, safe_name)
        
        # Calculate SHA-256
        sha256_hex = hashlib.sha256(data).hexdigest()
        
        # Determine content type
        if not content_type:
            mime, _ = mimetypes.guess_type(blob_name)
            content_type = mime or "application/octet-stream"

        # Write binary file
        with open(target_path, "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass

        meta = BlobMetadata(
            name=safe_name,
            bucket=self.name,
            size_bytes=len(data),
            content_type=content_type,
            sha256_hash=sha256_hex,
            created_time=time.time(),
            custom_metadata=custom_metadata or {},
        )

        # Write sidecar JSON
        meta_path = f"{target_path}.meta.json"
        with open(meta_path, "w", encoding="utf-8") as f:
            f.write(meta.model_dump_json(indent=2))
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass

        logger.info(f"Uploaded blob '{safe_name}' to bucket '{self.name}' ({len(data)} bytes, SHA-256: {sha256_hex[:8]}).")
        return meta

    def download_bytes(self, blob_name: str) -> bytes:
        """Downloads the binary bytes of an object."""
        safe_name = os.path.basename(blob_name)
        target_path = os.path.join(self.bucket_dir, safe_name)
        if not os.path.exists(target_path):
            raise FileNotFoundError(f"Blob '{safe_name}' not found in bucket '{self.name}'.")
        with open(target_path, "rb") as f:
            return f.read()

    def get_blob_metadata(self, blob_name: str) -> Optional[BlobMetadata]:
        safe_name = os.path.basename(blob_name)
        meta_path = os.path.join(self.bucket_dir, f"{safe_name}.meta.json")
        if os.path.exists(meta_path):
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    return BlobMetadata.model_validate_json(f.read())
            except Exception:
                pass
        
        target_path = os.path.join(self.bucket_dir, safe_name)
        if os.path.exists(target_path):
            return BlobMetadata(
                name=safe_name,
                bucket=self.name,
                size_bytes=os.path.getsize(target_path),
                sha256_hash="",
                created_time=os.path.getctime(target_path),
            )
        return None

    def list_blobs(self) -> List[BlobMetadata]:
        """Lists all files registered in this bucket."""
        blobs: List[BlobMetadata] = []
        if not os.path.exists(self.bucket_dir):
            return []

        for fname in os.listdir(self.bucket_dir):
            if fname.endswith(".meta.json"):
                continue
            meta = self.get_blob_metadata(fname)
            if meta:
                blobs.append(meta)

        return sorted(blobs, key=lambda b: b.created_time, reverse=True)

    def delete_blob(self, blob_name: str) -> bool:
        safe_name = os.path.basename(blob_name)
        target_path = os.path.join(self.bucket_dir, safe_name)
        meta_path = f"{target_path}.meta.json"

        deleted = False
        if os.path.exists(target_path):
            try:
                os.remove(target_path)
                deleted = True
            except FileNotFoundError:
                deleted = True
        if os.path.exists(meta_path):
            try:
                os.remove(meta_path)
            except FileNotFoundError:
                pass

        return deleted


class SovereignStorage:
    """
    Central On-Premise Object Storage Manager for MRPL SovereignBase.
    """

    def __init__(self, storage_root: Optional[str] = "data/buckets"):
        self.storage_root = storage_root or "data/buckets"
        os.makedirs(self.storage_root, exist_ok=True)
        self._seed_default_buckets()

    def bucket(self, name: str) -> Bucket:
        safe_name = name.replace("/", "_").replace("..", "").strip()
        return Bucket(safe_name, self.storage_root)

    def list_buckets(self) -> List[str]:
        if not os.path.exists(self.storage_root):
            return []
        return sorted([
            d for d in os.listdir(self.storage_root)
            if os.path.isdir(os.path.join(self.storage_root, d))
        ])

    def _seed_default_buckets(self) -> None:
        """Seeds standard refinery bucket structure."""
        b_scans = self.bucket("inspection_scans")
        b_cad = self.bucket("pid_drawings")
        b_reports = self.bucket("deliverable_reports")

        # Seed initial sample if empty
        if not b_reports.list_blobs():
            b_reports.upload_bytes(
                blob_name="CDU_Turnaround_Compliance_Summary_2026.txt",
                data=b"MRPL REFINERY TURNAROUND COMPLIANCE NOTE - 2026\nUnit: CDU-02\nInspector: eng_shreyansh\nStatus: VERIFIED",
                content_type="text/plain",
                custom_metadata={"unit": "CDU-02", "author": "eng_shreyansh"},
            )


# Global singleton instance
_global_sovereign_storage: Optional[SovereignStorage] = None


def get_sovereign_storage() -> SovereignStorage:
    global _global_sovereign_storage
    if _global_sovereign_storage is None:
        _global_sovereign_storage = SovereignStorage()
    return _global_sovereign_storage
