import json
from pathlib import Path

from app import storage


def test_storage_is_unconfigured_without_server_side_secret(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    assert storage.is_configured() is False
    assert storage.status()["configured"] is False


def test_storage_status_never_returns_secret(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "do-not-return-this")
    status = storage.status()
    assert status["configured"] is True
    assert "do-not-return-this" not in repr(status)


def test_episode_is_not_published_before_video_and_manifest_upload(monkeypatch, tmp_path):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "server-only-secret")
    monkeypatch.setenv("SUPABASE_VIDEO_BUCKET", "brainlattice-episodes")
    monkeypatch.setattr(storage, "ensure_private_bucket", lambda: None)

    video = tmp_path / "episode.mp4"
    video.write_bytes(b"v" * 1_100_000)
    uploaded = []
    current_index = []

    def fake_request(route, method="GET", **kwargs):
        if route.endswith("/episodes/index.json") and method == "GET":
            return list(current_index)
        if method == "POST":
            uploaded.append((route, kwargs.get("raw_body"), kwargs.get("content_type")))
            if route.endswith("/episodes/index.json"):
                current_index[:] = json.loads(kwargs["raw_body"].decode("utf-8"))
            return {}
        raise AssertionError(f"Unexpected storage request: {method} {route}")

    monkeypatch.setattr(storage, "_request", fake_request)
    manifest = storage.store_episode(
        video,
        {
            "id": "test-episode-001",
            "title": "Why Do Volcanoes Erupt?",
            "duration": 70.0,
            "width": 1080,
            "height": 1920,
        },
    )

    assert manifest["video_key"] == "episodes/test-episode-001/video.mp4"
    assert manifest["storage"] == "supabase_private"
    assert len(uploaded) == 3
    assert uploaded[0][2] == "video/mp4"
    assert uploaded[1][2] == "application/json"
    assert uploaded[2][2] == "application/json"
    assert current_index[0]["id"] == "test-episode-001"


def test_episode_rejects_invalid_id_before_upload(monkeypatch, tmp_path):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "server-only-secret")
    video = tmp_path / "episode.mp4"
    video.write_bytes(b"v" * 1_100_000)
    monkeypatch.setattr(storage, "_put_bytes", lambda *args: (_ for _ in ()).throw(AssertionError("must not upload")))

    try:
        storage.store_episode(video, {"id": "../public"})
    except storage.StorageError as exc:
        assert "Invalid episode ID" in str(exc)
    else:
        raise AssertionError("Unsafe episode ID must be rejected")


def test_signed_url_is_private_and_limited_lifetime(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "server-only-secret")
    calls = []

    def fake_request(route, method="GET", **kwargs):
        calls.append((route, method, kwargs.get("payload")))
        return {"signedURL": "/object/sign/brainlattice-episodes/episodes/a/video.mp4?token=abc"}

    monkeypatch.setattr(storage, "_request", fake_request)
    url = storage.signed_url(
        "episodes/a/video.mp4",
        download_name="BrainLattice-episode.mp4",
        expires_in=99999,
    )

    assert url.startswith("https://example.supabase.co/storage/v1/object/sign/")
    assert calls[0][2]["expiresIn"] == 3600
    assert calls[0][2]["download"] == "BrainLattice-episode.mp4"
