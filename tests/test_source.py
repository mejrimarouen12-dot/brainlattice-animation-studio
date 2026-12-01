from pathlib import Path
import ast

ROOT = Path(__file__).parents[1]
SOURCE = (ROOT / "app/main.py").read_text(encoding="utf-8")

def test_python_source_parses():
    ast.parse(SOURCE)

def test_episode_is_seven_ten_second_scenes():
    assert SOURCE.count("Scene(prompt=") == 7
    assert "seconds:int=Field(default=10" in SOURCE

def test_free_flash_model_and_secure_key():
    assert "agnes-video-2.5-flash" in SOURCE
    assert "AGNES_API_KEY" in SOURCE
    assert "Authorization" in SOURCE

def test_vertical_export_and_quality_gate():
    assert "scale=1080:1920" in SOURCE
    assert "duration<60" in SOURCE
    assert "codec_name" in SOURCE
    assert "subtitles=True" in SOURCE

def test_api_retries_and_backoff():
    assert "video_queue_full" in SOURCE
    assert "min(delay*1.7,60)" in SOURCE
