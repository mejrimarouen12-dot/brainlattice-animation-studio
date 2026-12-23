from pathlib import Path
import json

from app import storage


def configure(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-anon-jwt")
    monkeypatch.setenv("BRAINLATTICE_STORAGE_TOKEN", "internal-secret-that-never-enters-browser")
    monkeypatch.setenv("SUPABASE_VIDEO_BUCKET", "brainlattice-episodes")


def test_storage_is_unconfigured_without_server_token(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    monkeypatch.delenv("BRAINLATTICE_STORAGE_TOKEN", raising=False)
    assert storage.is_configured() is False
    assert storage.status()["configured"] is False


def test_storage_status_never_returns_keys_or_tokens(monkeypatch):
    configure(monkeypatch)
    status = storage.status()
    assert status["configured"] is True
    assert status["service_role_key_on_render"] is False
    assert "public-anon-jwt" not in repr(status)
    assert "internal-secret" not in repr(status)


def test_episode_upload_is_confirmed_before_returning_complete(monkeypatch, tmp_path):
    configure(monkeypatch)
    video = tmp_path / "episode.mp4"
    video.write_bytes(b"v" * 1_100_000)

    calls = []

    def fake_call(action, **values):
        calls.append((action, values))
        if action == "prepare_upload":
            return {
                "ok": True,
                "key": "episodes/test-episode-001/video.mp4",
                "signed_upload_url": "https://example.supabase.co/storage/v1/object/upload/sign/...",
            }
        if action == "commit":
            return {
                "ok": True,
                "episode": {
                    **values,
                    "id": values["id"],
                    "video_key": "episodes/test-episode-001/video.mp4",
                    "size_bytes": 1_100_000,
                    "validated": True,
                    "storage": "supabase_private",
                },
            }
        raise AssertionError(f"Unexpected action {action}")

    uploaded = []
    monkeypatch.setattr(storage, "_call", fake_call)
    monkeypatch.setattr(storage, "_upload_signed_file", lambda path, url: uploaded.append((path, url)))

    manifest = storage.store_episode(
        video,
        {
            "id": "test-episode-001",
            "title": "Why Do Volcanoes Erupt?",
            "duration": 70.0,
            "width": 1080,
            "height": 1920,
            "fps": 24,
            "video_codec": "h264",
            "audio_codec": "aac",
            "subtitles": True,
            "validated": True,
        },
    )

    assert [item[0] for item in calls] == ["prepare_upload", "commit"]
    assert uploaded[0][0] == video
    assert manifest["id"] == "test-episode-001"
    assert manifest["storage"] == "supabase_private"
    assert manifest["validated"] is True


def test_episode_rejects_unsafe_id_before_storage_call(monkeypatch, tmp_path):
    configure(monkeypatch)
    video = tmp_path / "episode.mp4"
    video.write_bytes(b"v" * 1_100_000)
    monkeypatch.setattr(storage, "_call", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not call storage")))

    try:
        storage.store_episode(video, {"id": "../public"})
    except storage.StorageError as exc:
        assert "Invalid episode ID" in str(exc)
    else:
        raise AssertionError("Unsafe episode ID must be rejected")


def test_list_get_and_signed_url_use_the_private_broker(monkeypatch):
    configure(monkeypatch)
    actions = []

    def fake_call(action, **values):
        actions.append((action, values))
        if action == "list":
            return {"episodes": [{"id": "episode-0001", "validated": True}]}
        if action == "get":
            return {"episode": {"id": values["id"], "validated": True}}
        if action == "sign":
            return {"signed_url": "https://example.supabase.co/storage/v1/object/sign/private.mp4?token=temporary"}
        raise AssertionError(action)

    monkeypatch.setattr(storage, "_call", fake_call)

    assert storage.list_episodes()[0]["id"] == "episode-0001"
    assert storage.get_episode("episode-0001")["validated"] is True
    url = storage.signed_url("episodes/episode-0001/video.mp4", download_name="episode.mp4")
    assert url.startswith("https://example.supabase.co/")
    assert [action for action, _ in actions] == ["list", "get", "sign"]
    assert actions[-1][1]["download"] is True


def test_signed_upload_host_must_match_supabase_project(monkeypatch, tmp_path):
    configure(monkeypatch)
    file_path = tmp_path / "episode.mp4"
    file_path.write_bytes(b"file")
    try:
        storage._upload_signed_file(file_path, "https://attacker.example/upload")
    except storage.StorageError as exc:
        assert "unexpected signed upload host" in str(exc)
    else:
        raise AssertionError("Unexpected signed upload host must be rejected")
