"""Private, durable episode storage backed by Supabase Storage.

The service-role key is read only on the server. Video objects live in a
private bucket and are served through short-lived signed URLs.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class StorageError(RuntimeError):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def _config() -> tuple[str, str, str]:
    base_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    bucket = os.getenv("SUPABASE_VIDEO_BUCKET", "brainlattice-episodes").strip()
    if not base_url or not service_key:
        raise StorageError(
            "Private episode storage is not configured. Set SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY on the BrainLattice service."
        )
    if not base_url.startswith("https://"):
        raise StorageError("SUPABASE_URL must use HTTPS.")
    if not bucket or "/" in bucket:
        raise StorageError("SUPABASE_VIDEO_BUCKET must be a non-empty bucket name.")
    return base_url, service_key, bucket


def is_configured() -> bool:
    return bool(
        os.getenv("SUPABASE_URL", "").strip()
        and os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    )


def status() -> dict:
    return {
        "provider": "supabase_storage",
        "configured": is_configured(),
        "bucket": os.getenv("SUPABASE_VIDEO_BUCKET", "brainlattice-episodes").strip(),
        "private_bucket_required": True,
    }


def _encoded_path(path: str) -> str:
    return "/".join(quote(part, safe="") for part in path.strip("/").split("/"))


def _request(
    route: str,
    method: str = "GET",
    *,
    payload: dict | list | None = None,
    raw_body: bytes | None = None,
    content_type: str = "application/json",
    timeout: int = 120,
):
    base_url, service_key, _ = _config()
    data = raw_body
    headers = {
        "Authorization": f"Bearer {service_key}",
        "apikey": service_key,
        "Content-Type": content_type,
    }
    if payload is not None:
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = Request(
        f"{base_url}/storage/v1/{route.lstrip('/')}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read()
            if not body:
                return {}
            response_type = response.headers.get("Content-Type", "")
            if "application/json" in response_type:
                return json.loads(body.decode("utf-8"))
            return body
    except HTTPError as exc:
        detail = exc.read(1200).decode("utf-8", "replace")
        raise StorageError(
            f"Supabase Storage returned HTTP {exc.code}: {detail[:700]}",
            status=exc.code,
        ) from exc
    except URLError as exc:
        raise StorageError(f"Supabase Storage connection failed: {exc.reason}") from exc
    except TimeoutError as exc:
        raise StorageError("Supabase Storage request timed out.") from exc


def _bucket_path() -> str:
    _, _, bucket = _config()
    return quote(bucket, safe="")


def ensure_private_bucket() -> None:
    base_url, _, bucket = _config()
    encoded_bucket = quote(bucket, safe="")
    try:
        current = _request(f"bucket/{encoded_bucket}")
    except StorageError as exc:
        if exc.status != 404:
            raise
        max_bytes = int(os.getenv("SUPABASE_VIDEO_MAX_BYTES", str(50 * 1024 * 1024)))
        try:
            _request(
                "bucket",
                "POST",
                payload={
                    "name": bucket,
                    "public": False,
                    "file_size_limit": max_bytes,
                    "allowed_mime_types": ["video/mp4", "application/json"],
                },
            )
        except StorageError as create_error:
            if create_error.status not in (400, 409):
                raise
            # A concurrent first upload may have created the bucket.
            current = _request(f"bucket/{encoded_bucket}")
        else:
            current = {"public": False}
    if current.get("public") is True:
        raise StorageError(
            f"Bucket '{bucket}' is public. Episode storage must remain private."
        )


def _put_bytes(object_key: str, body: bytes, mime_type: str) -> None:
    ensure_private_bucket()
    _request(
        f"object/{_bucket_path()}/{_encoded_path(object_key)}",
        "POST",
        raw_body=body,
        content_type=mime_type,
        timeout=600,
    )


def _get_json(object_key: str, default=None):
    try:
        raw = _request(
            f"object/authenticated/{_bucket_path()}/{_encoded_path(object_key)}",
            timeout=60,
        )
    except StorageError as exc:
        if exc.status in (400, 404):
            return default
        raise
    if isinstance(raw, bytes):
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise StorageError(f"Stored JSON is invalid: {object_key}") from exc
    return raw


def _put_json(object_key: str, value) -> None:
    body = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    _put_bytes(object_key, body, "application/json")


def store_episode(video_path: Path, metadata: dict) -> dict:
    """Upload a validated MP4 and its manifest before exposing it in the library."""
    video_path = Path(video_path)
    if not video_path.is_file():
        raise StorageError("Validated episode MP4 is missing.")
    size_bytes = video_path.stat().st_size
    max_bytes = int(os.getenv("SUPABASE_VIDEO_MAX_BYTES", str(50 * 1024 * 1024)))
    if size_bytes < 1_000_000:
        raise StorageError("Episode MP4 is unexpectedly small; refusing to store it.")
    if size_bytes > max_bytes:
        raise StorageError(
            f"Episode is {size_bytes} bytes; storage limit is {max_bytes} bytes."
        )
    episode_id = str(metadata.get("id", "")).strip()
    if not episode_id or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for ch in episode_id):
        raise StorageError("Invalid episode ID.")
    object_key = f"episodes/{episode_id}/video.mp4"
    _put_bytes(object_key, video_path.read_bytes(), "video/mp4")

    manifest = {
        **metadata,
        "id": episode_id,
        "video_key": object_key,
        "size_bytes": size_bytes,
        "created_at": metadata.get("created_at")
        or datetime.now(timezone.utc).isoformat(),
        "storage": "supabase_private",
    }
    manifest_key = f"episodes/{episode_id}/manifest.json"
    _put_json(manifest_key, manifest)

    # Keep a compact index so the site can rebuild its library after a Render restart.
    index = _get_json("episodes/index.json", default=[])
    if not isinstance(index, list):
        raise StorageError("Episode library index is malformed; refusing to overwrite it.")
    index = [item for item in index if item.get("id") != episode_id]
    index.append(manifest)
    index.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    _put_json("episodes/index.json", index[:250])
    return manifest


def list_episodes() -> list[dict]:
    result = _get_json("episodes/index.json", default=[])
    if not isinstance(result, list):
        raise StorageError("Episode library index is malformed.")
    return sorted(
        [item for item in result if isinstance(item, dict) and item.get("id") and item.get("video_key")],
        key=lambda item: item.get("created_at", ""),
        reverse=True,
    )


def get_episode(episode_id: str) -> dict | None:
    return next((item for item in list_episodes() if item.get("id") == episode_id), None)


def signed_url(object_key: str, *, download_name: str | None = None, expires_in: int = 900) -> str:
    base_url, _, _ = _config()
    payload = {"expiresIn": max(60, min(int(expires_in), 3600))}
    if download_name:
        payload["download"] = download_name
    result = _request(
        f"object/sign/{_bucket_path()}/{_encoded_path(object_key)}",
        "POST",
        payload=payload,
        timeout=30,
    )
    value = result.get("signedURL") or result.get("signedUrl")
    if not isinstance(value, str) or not value:
        raise StorageError("Supabase Storage did not return a signed URL.")
    if value.startswith("https://"):
        return value
    if value.startswith("/storage/v1/"):
        return base_url + value
    if value.startswith("/"):
        return base_url + "/storage/v1" + value
    return base_url + "/storage/v1/" + value.lstrip("/")
