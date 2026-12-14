from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "render_engine" / "assemble_episode.py"
spec = importlib.util.spec_from_file_location("assemble_episode_smoke", MODULE_PATH)
assembler = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(assembler)


def _run(command: list[str]) -> None:
    result = subprocess.run(
        command,
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=180,
    )
    if result.returncode:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(command)}\n"
            f"{result.stderr[-4000:]}"
        )


def test_ffmpeg_assembles_a_valid_70_second_vertical_mp4(tmp_path: Path, monkeypatch):
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg/ffprobe are unavailable in this environment")

    frames = tmp_path / "frames"
    frames.mkdir()
    source_frame = tmp_path / "solid_test_frame.png"
    _run([
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x17243a:s=1080x1920:r=1",
        "-frames:v", "1", str(source_frame),
    ])
    assert source_frame.exists() and source_frame.stat().st_size > 1000

    # Hard links keep the 1,680-frame sequence small while exercising the
    # exact image-sequence path used by the production assembler.
    for frame_number in range(1, assembler.FPS * int(assembler.DURATION) + 1):
        os.link(source_frame, frames / f"frame_{frame_number:04d}.png")

    work = tmp_path / "work"
    work.mkdir()
    output = tmp_path / "BrainLattice_assembly_smoke.mp4"

    def fake_make_audio(destination: Path):
        voice = destination / "test_narration.mp3"
        bed = destination / "test_ambient.wav"
        rumble = destination / "eruption_rumble.wav"
        subtitles = destination / "captions.srt"

        _run([
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=8",
            "-c:a", "libmp3lame", "-b:a", "64k", str(voice),
        ])
        _run([
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=82:sample_rate=48000:duration=70",
            "-c:a", "pcm_s16le", str(bed),
        ])
        _run([
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=48:sample_rate=48000:duration=70",
            "-c:a", "pcm_s16le", str(rumble),
        ])
        timed_captions = [
            (0.0, 3.5, "Pip explores the volcano."),
            (3.5, 7.0, "Magma rises through the mountain."),
        ]
        assembler.write_srt(subtitles, timed_captions)
        (destination / "caption_timing.json").write_text(
            '[{"start":0.0,"end":3.5,"text":"Pip explores the volcano."},'
            '{"start":3.5,"end":7.0,"text":"Magma rises through the mountain."}]',
            encoding="utf-8",
        )
        return voice, bed, subtitles

    monkeypatch.setattr(assembler, "make_audio", fake_make_audio)
    report = assembler.assemble(frames, output, work)

    assert report["status"] == "PRODUCTION_COMPLETE"
    assert report["duration_seconds"] >= 60
    assert report["resolution"] == "1080x1920"
    assert report["video_codec"] == "h264"
    assert report["audio_codec"] == "aac"
    assert report["fps"] == 24
    assert report["audio_duration_seconds"] >= 69.5
    assert report["subtitle_cues"] == 2
    assert report["checks"] and all(report["checks"].values())
    assert output.exists() and output.stat().st_size > 1_000_000
