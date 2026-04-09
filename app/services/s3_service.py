import logging
from dataclasses import dataclass
from typing import Any, BinaryIO

import boto3
from botocore.client import BaseClient

from app.core.config import get_settings
from app.core.instrumentation import time_function

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass(slots=True)
class S3Config:
    enabled: bool
    region_name: str
    endpoint_url: str | None
    access_key_id: str | None
    secret_access_key: str | None
    bucket_name: str


def _build_config() -> S3Config:
    return S3Config(
        enabled=settings.s3_enabled,
        region_name=settings.s3_region_name,
        endpoint_url=settings.s3_endpoint_url or None,
        access_key_id=settings.s3_access_key_id or None,
        secret_access_key=settings.s3_secret_access_key or None,
        bucket_name=settings.s3_bucket_name,
    )


def _get_client(cfg: S3Config) -> BaseClient:
    if not cfg.enabled:
        raise RuntimeError("S3 is disabled. Set S3_ENABLED=true to use this service.")
    if not cfg.bucket_name:
        raise RuntimeError("S3 bucket name is not configured (S3_BUCKET_NAME).")

    session = boto3.session.Session()
    # If running on EKS with IRSA, leave access keys empty and boto3 will use
    # the pod's IAM role via web identity automatically.
    client_kwargs: dict[str, Any] = {
        "region_name": cfg.region_name,
        "endpoint_url": cfg.endpoint_url,
    }
    if cfg.access_key_id and cfg.secret_access_key:
        client_kwargs["aws_access_key_id"] = cfg.access_key_id
        client_kwargs["aws_secret_access_key"] = cfg.secret_access_key

    return session.client(
        "s3",
        **client_kwargs,
    )


@time_function("s3.upload_object")
def upload_object(key: str, data: bytes | BinaryIO, content_type: str | None = None) -> dict[str, Any]:
    """Upload a new object to S3.

    `data` can be raw bytes or an open binary file-like object.
    """

    cfg = _build_config()
    client = _get_client(cfg)

    extra_args: dict[str, Any] = {}
    if content_type:
        extra_args["ContentType"] = content_type

    body = data if isinstance(data, (bytes, bytearray)) else data

    logger.info("s3.upload.start", extra={"bucket": cfg.bucket_name, "key": key})
    client.upload_fileobj(
        Fileobj=body,  # type: ignore[arg-type]
        Bucket=cfg.bucket_name,
        Key=key,
        ExtraArgs=extra_args or None,
    )
    logger.info("s3.upload.done", extra={"bucket": cfg.bucket_name, "key": key})
    return {"bucket": cfg.bucket_name, "key": key}


@time_function("s3.get_object")
def get_object(key: str) -> bytes:
    """Download an object from S3 and return its bytes."""

    cfg = _build_config()
    client = _get_client(cfg)
    logger.info("s3.get.start", extra={"bucket": cfg.bucket_name, "key": key})
    response = client.get_object(Bucket=cfg.bucket_name, Key=key)
    data: bytes = response["Body"].read()
    logger.info("s3.get.done", extra={"bucket": cfg.bucket_name, "key": key, "size_bytes": len(data)})
    return data


@time_function("s3.delete_object")
def delete_object(key: str) -> None:
    """Delete an object from S3."""

    cfg = _build_config()
    client = _get_client(cfg)
    logger.info("s3.delete.start", extra={"bucket": cfg.bucket_name, "key": key})
    client.delete_object(Bucket=cfg.bucket_name, Key=key)
    logger.info("s3.delete.done", extra={"bucket": cfg.bucket_name, "key": key})

