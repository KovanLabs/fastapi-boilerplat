import hashlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq


@dataclass(frozen=True)
class ParquetCacheConfig:
    enabled: bool
    cache_dir: Path
    ttl_seconds: int


def _safe_cache_path(cache_dir: Path, namespace: str, key_payload: dict[str, Any]) -> Path:
    raw = json.dumps({"ns": namespace, "key": key_payload}, sort_keys=True, default=str).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return cache_dir / namespace / f"{digest}.parquet"


def _is_fresh(path: Path, ttl_seconds: int) -> bool:
    try:
        mtime = path.stat().st_mtime
    except FileNotFoundError:
        return False
    return (time.time() - mtime) <= ttl_seconds


def get_table(cfg: ParquetCacheConfig, namespace: str, key_payload: dict[str, Any]) -> pa.Table | None:
    if not cfg.enabled:
        return None

    path = _safe_cache_path(cfg.cache_dir, namespace, key_payload)
    if not _is_fresh(path, cfg.ttl_seconds):
        return None

    try:
        return pq.read_table(path)
    except Exception:
        return None


def set_table(cfg: ParquetCacheConfig, namespace: str, key_payload: dict[str, Any], table: pa.Table) -> None:
    if not cfg.enabled:
        return

    path = _safe_cache_path(cfg.cache_dir, namespace, key_payload)
    path.parent.mkdir(parents=True, exist_ok=True)

    tmp_path = path.with_suffix(f".tmp.{os.getpid()}.parquet")
    pq.write_table(table, tmp_path)
    tmp_path.replace(path)

