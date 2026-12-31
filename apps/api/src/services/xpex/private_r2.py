"""Dedicated private M01 media storage, independent of LearnHouse's global backend."""
from __future__ import annotations

import asyncio
import hashlib
import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from starlette.background import BackgroundTask

BUCKET = "xpex-academy-media"
BACKEND = "xpex-r2-v1"
MAX_BYTES = 30 * 1024 * 1024
ROLE_FILES = {"aula": ("aula.mp4", "video/mp4"), "apostila": ("caderno.pdf", "application/pdf")}
_SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,120}")


@dataclass(frozen=True)
class PrivateObject:
    key: str
    mime: str
    size: int
    sha256: str


def dedicated_r2_enabled() -> bool:
    return os.getenv("XPEX_M01_R2_ENABLED") == "true"


def get_private_r2_client():
    """Use dedicated credentials only; never fall back to a global AWS credential chain."""
    endpoint = os.getenv("XPEX_M01_R2_ENDPOINT", "")
    url = urlsplit(endpoint)
    key_id = os.getenv("XPEX_M01_R2_ACCESS_KEY_ID")
    secret = os.getenv("XPEX_M01_R2_SECRET_ACCESS_KEY")
    if (
        not dedicated_r2_enabled() or not key_id or not secret
        or url.scheme != "https"
        or not re.fullmatch(r"[a-f0-9]{32}\.r2\.cloudflarestorage\.com", url.hostname or "")
        or url.username or url.password or url.port not in (None, 443)
        or url.path not in ("", "/") or url.query or url.fragment
    ):
        raise ValueError("Dedicated private R2 configuration is incomplete or invalid")
    return boto3.client(
        "s3", endpoint_url=endpoint, region_name="auto", aws_access_key_id=key_id,
        aws_secret_access_key=secret,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                      connect_timeout=5, read_timeout=30, retries={"max_attempts": 1}),
    )


def object_ref(org_uuid: str, course_uuid: str, activity_uuid: str, role: str, size: int, sha256: str) -> PrivateObject:
    if not all(isinstance(v, str) and _SAFE_ID.fullmatch(v) for v in (org_uuid, course_uuid, activity_uuid)):
        raise ValueError("Invalid media identity")
    if role not in ROLE_FILES or type(size) is not int or not 0 < size <= MAX_BYTES or not re.fullmatch(r"[0-9a-f]{64}", sha256 or ""):
        raise ValueError("Invalid media manifest")
    name, mime = ROLE_FILES[role]
    return PrivateObject(f"xpex-private-m01/v1/{org_uuid}/{course_uuid}/{activity_uuid}/{name}", mime, size, sha256)


def readback_and_store(ref: PrivateObject, data: bytes) -> None:
    if len(data) != ref.size or hashlib.sha256(data).hexdigest() != ref.sha256:
        raise ValueError("Private media changed before upload")
    s3 = get_private_r2_client()
    try:
        s3.put_object(Bucket=BUCKET, Key=ref.key, Body=data, ContentType=ref.mime,
                      Metadata={"sha256": ref.sha256}, IfNoneMatch="*")
        resp = s3.get_object(Bucket=BUCKET, Key=ref.key)
        body = resp["Body"]
        try:
            result = body.read(ref.size + 1)
        finally:
            body.close()
        if len(result) != ref.size or hashlib.sha256(result).hexdigest() != ref.sha256:
            raise ValueError("Private R2 readback mismatch")
    finally:
        s3.close()


def _range(header: str | None, size: int) -> tuple[int, int] | None:
    if header is None:
        return (0, size - 1)
    # A single byte range only, with bounded input.
    match = re.fullmatch(r"bytes=(\d{0,16})-(\d{0,16})", header.strip())
    if not match or not any(match.groups()):
        return None
    a, b = match.groups()
    if not a:
        n = int(b)
        return (max(0, size - n), size - 1) if n > 0 else None
    start = int(a)
    end = min(int(b), size - 1) if b else size - 1
    return (start, end) if start <= end and start < size else None


async def serve_private_r2(request: Request, ref: PrivateObject, *, head: bool = False):
    """The caller must first authorize the exact course/activity/user."""
    try:
        s3 = get_private_r2_client()
    except (ValueError, BotoCoreError):
        raise HTTPException(status_code=503, detail="Private media storage unavailable") from None
    headers = {"Cache-Control": "private, no-store", "Accept-Ranges": "bytes",
               "X-Content-Type-Options": "nosniff", "Content-Type": ref.mime}
    def open_response():
        body = None
        transferred = False
        try:
            meta = s3.head_object(Bucket=BUCKET, Key=ref.key)
            if meta.get("ContentLength") != ref.size or meta.get("Metadata", {}).get("sha256") != ref.sha256 or not meta.get("ETag"):
                raise HTTPException(status_code=502, detail="Private media integrity mismatch")
            if head:
                return Response(status_code=200, headers={**headers, "Content-Length": str(ref.size)})
            raw_range = request.headers.get("range")
            span = _range(raw_range, ref.size)
            if span is None:
                return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{ref.size}"})
            start, end = span
            length = end - start + 1
            kwargs = {"Bucket": BUCKET, "Key": ref.key, "IfMatch": meta["ETag"]}
            status = 200
            expected_range = f"bytes {start}-{end}/{ref.size}"
            if raw_range is not None:
                kwargs["Range"] = f"bytes={start}-{end}"
                headers["Content-Range"] = expected_range
                status = 206
            resp = s3.get_object(**kwargs)
            body = resp["Body"]
            if (
                resp.get("ContentLength") != length
                or resp.get("ResponseMetadata", {}).get("HTTPStatusCode") != status
                or (status == 206 and resp.get("ContentRange") != expected_range)
            ):
                raise HTTPException(status_code=502, detail="Private media range mismatch")
            closed = False
            def close():
                nonlocal closed
                if not closed:
                    closed = True
                    try:
                        body.close()
                    finally:
                        s3.close()
            def chunks():
                remaining = length
                try:
                    while remaining > 0:
                        data = body.read(min(256 * 1024, remaining))
                        if not data:
                            raise RuntimeError("Private media stream was truncated")
                        remaining -= len(data)
                        yield data
                finally:
                    close()
            response = StreamingResponse(chunks(), status_code=status,
                                         headers={**headers, "Content-Length": str(length)},
                                         media_type=ref.mime, background=BackgroundTask(close))
            transferred = True
            return response
        except (ClientError, BotoCoreError):
            raise HTTPException(status_code=502, detail="Private media storage unavailable") from None
        finally:
            if not transferred:
                try:
                    if body is not None:
                        body.close()
                finally:
                    s3.close()

    task = asyncio.create_task(asyncio.to_thread(open_response))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        # The blocking SDK request can outlive the cancelled ASGI request.
        # Keep its result owned until the thread has closed or transferred it.
        try:
            abandoned = await asyncio.shield(task)
            if abandoned.background is not None:
                await abandoned.background()
        except (HTTPException, BotoCoreError):
            pass
        raise
