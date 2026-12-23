"""Private, durable episode storage through a locked Supabase Edge Function.

No Supabase service-role key is sent to Render or the browser. The Edge
Function owns the admin key, creates private signed URLs, and validates
uploaded episode manifests.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


class StorageError(RuntimeError):
    pass


def _config() -> tuple[str, str, str, str]:
    base_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    internal_token = os.getenv("BRAINLATTICE_STORAGE_TOKEN", "").strip()
    bucket = os.getenv("SUPABASE_VIDEO_BUCKET", "brainlattice-episodes").strip()
    function_url = os.getenv(
        "SUPABASE_STORAGE_FUNCTION_URL",
        f"{base_url}/functions/v1/brainlattice-video-storage" if base_url else "",
    ).strip()
    if not base_url or not internal_token or not function_url:
        raise StorageError(
            "Private episode storage is not configured. Set SUPABASE_URL "
            "and BRAINLATTICE_STORAGE_TOKEN on the BrainLattice service."
        )
    if not base_url.startswith("https://") or not function_url.startswith("https://"):
        raise StorageError("Supabase URLs must use HTTPS.")
    if not bucket or "/" in bucket:
        raise StorageError("SUPABASE_VIDEO_BUCKET must be a non-empty bucket name.")
    return base_url, internal_token, bucket, function_url


def is_configured() -> bool:
    return all(
        os.getenv(key, "").strip()
        for key in ("SUPABASE_URL", "BRAINLATTICE_STORAGE_TOKEN")
    )


def status() -> dict:
    return {
        "provider": "supabase_private_storage",
        "configured": is_configured(),
        "bucket": os.getenv("SUPABASE_VIDEO_BUCKET", "brainlattice-episodes").strip(),
        "private_bucket_required": True,
        "service_role_key_on_render": False,
    }


def _call(action: str, **values):
    _, internal_token, _, function_url = _config()
    payload = json.dumps({"action": action, **values}, separators=(",", ":")).encode("utf-8")
    request = Request(
        function_url,
        data=payload,
        headers={
            "x-bl-internal-token": internal_token,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=90) as response:
            raw = response.read()
            result = json.loads(raw.decode("utf-8")) if raw else {}
    except HTTPError as exc:
        detail = exc.read(1200).decode("utf-8", "replace")
        raise StorageError(f"Private storage function returned HTTP {exc.code}: {detail[:700]}") from exc
    except (URLError, TimeoutError) as exc:
        raise StorageError(f"Private storage connection failed: {exc}") from exc
    if not isinstance(result, dict) or result.get("error"):
        message = result.get("error", "Invalid response from private storage function.") if isinstance(result, dict) else "Invalid storage response."
        raise StorageError(str(message)[:700])
    return result


def _upload_signed_file(video_path: Path, signed_url: str) -> None:
    base_url, _, _, _ = _config()
    signed = urlparse(signed_url)
    expected = urlparse(base_url)
    if signed.scheme != "https" or not signed.hostname or signed.hostname != expected.hostname:
        raise StorageError("Storage returned an unexpected signed upload host.")
    body = video_path.read_bytes()
    request = Request(
        signed_url,
        data=body,
        headers={
            "Content-Type": "video/mp4",
            "Content-Length": str(len(body)),
        },
        method="PUT",
    )
    try:
        with urlopen(request, timeout=600) as response:
            response.read(1000)
            if response.status not in (200, 201):
                raise StorageError(f"Signed upload returned HTTP {response.status}.")
    except HTTPError as exc:
        detail = exc.read(1000).decode("utf-8", "replace")
        raise StorageError(f"Signed MP4 upload failed with HTTP {exc.code}: {detail[:500]}") from exc
    except (URLError, TimeoutError) as exc:
        raise StorageError(f"Signed MP4 upload connection failed: {exc}") from exc


def store_episode(video_path: Path, metadata: dict) -> dict:
    """Upload a validated MP4, then publish its manifest in the private library."""
    video_path = Path(video_path)
    if not video_path.is_file():
        raise StorageError("Validated episode MP4 is missing.")
    size_bytes = video_path.stat().st_size
    max_bytes = int(os.getenv("SUPABASE_VIDEO_MAX_BYTES", str(50 * 1024 * 1024)))
    if size_bytes < 1_000_000:
        raise StorageError("Episode MP4 is unexpectedly small; refusing to store it.")
    if size_bytes > max_bytes:
        raise StorageError(f"Episode is {size_bytes} bytes; storage limit is {max_bytes} bytes.")
    episode_id = str(metadata.get("id", "")).strip()
    if not episode_id or not all(ch.isalnum() or ch in "-_" for ch in episode_id) or len(episode_id) > 80:
        raise StorageError("Invalid episode ID.")

    prepared = _call("prepare_upload", id=episode_id, size_bytes=size_bytes)
    signed_url = prepared.get("signed_upload_url")
    if not isinstance(signed_url, str) or not signed_url:
        raise StorageError("Private storage did not return a signed upload URL.")
    _upload_signed_file(video_path, signed_url)

    manifest = {
        **metadata,
        "id": episode_id,
        "duration": float(metadata.get("duration", 0)),
        "width": int(metadata.get("width", 0)),
        "height": int(metadata.get("height", 0)),
        "fps": int(metadata.get("fps", 24)),
        "video_codec": str(metadata.get("video_codec", "h264")),
        "audio_codec": str(metadata.get("audio_codec", "aac")),
        "subtitles": metadata.get("subtitles") is True,
        "validated": metadata.get("validated") is True,
    }
    committed = _call("commit", **manifest)
    stored = committed.get("episode")
    if not isinstance(stored, dict) or stored.get("id") != episode_id or stored.get("validated") is not True:
        raise StorageError("Private storage did not confirm the saved episode manifest.")
    return stored


def list_episodes() -> list[dict]:
    result = _call("list")
    episodes = result.get("episodes", [])
    if not isinstance(episodes, list):
        raise StorageError("Private episode library returned an invalid list.")
    return [item for item in episodes if isinstance(item, dict) and item.get("validated") is True]


def get_episode(episode_id: str) -> dict | None:
    result = _call("get", id=episode_id)
    if result.get("missing") is True:
        return None
    item = result.get("episode")
    return item if isinstance(item, dict) and item.get("validated") is True else None


def signed_url(object_key: str, *, download_name: str | None = None, expires_in: int = 900) -> str:
    parts = object_key.strip("/").split("/")
    if len(parts) != 3 or parts[0] != "episodes" or parts[2] != "video.mp4":
        raise StorageError("Invalid private episode object path.")
    episode_id = parts[1]
    result = _call("sign", id=episode_id, download=bool(download_name))
    url = result.get("signed_url")
    if not isinstance(url, str) or not url:
        raise StorageError("Private storage did not return a signed download URL.")
    base_url, _, _, _ = _config()
    if urlparse(url).scheme != "https" or urlparse(url).hostname != urlparse(base_url).hostname:
        raise StorageError("Storage returned an unexpected signed download host.")
    return url


def enqueue_script_job(job: dict) -> dict:
    """Persist a queued script job in the private episode bucket."""
    job_id = str(job.get("id", "")).strip()
    if not job_id or not all(ch.isalnum() or ch in "-_" for ch in job_id) or len(job_id) > 80:
        raise StorageError("Invalid script job ID.")
    result = _call("enqueue_job", job=job)
    saved = result.get("job")
    if not isinstance(saved, dict) or saved.get("id") != job_id or saved.get("status") != "queued":
        raise StorageError("Private queue did not confirm the new script job.")
    return saved


def claim_script_job() -> dict | None:
    """Claim the oldest queued job; one Colab worker should run at a time."""
    result = _call("claim_job")
    job = result.get("job")
    return job if isinstance(job, dict) else None


def get_script_job(job_id: str) -> dict | None:
    result = _call("get_job", id=job_id)
    job = result.get("job")
    return job if isinstance(job, dict) else None


def update_script_job(job_id: str, **values) -> dict:
    result = _call("update_job", id=job_id, **values)
    job = result.get("job")
    if not isinstance(job, dict) or job.get("id") != job_id:
        raise StorageError("Private queue did not confirm the script job update.")
    return job
