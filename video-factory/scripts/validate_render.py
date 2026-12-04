#!/usr/bin/env python3
"""Fail closed unless the exported MP4 is technically valid for TikTok."""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path

video = Path(sys.argv[1] if len(sys.argv) > 1 else "../dist/BrainLattice-Volcano.mp4")
captions = Path("assets/captions.srt")

def fail(message: str) -> None:
    raise SystemExit(f"VALIDATION FAILED: {message}")

if not video.exists():
    fail(f"video not found: {video}")
if video.stat().st_size < 2_000_000:
    fail(f"file unexpectedly small: {video.stat().st_size} bytes")
if not captions.exists() or captions.stat().st_size < 150:
    fail("caption file missing or unexpectedly small")

probe = subprocess.run(
    ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
    check=True, capture_output=True, text=True,
)
info = json.loads(probe.stdout)
streams = info.get("streams", [])
v = next((s for s in streams if s.get("codec_type") == "video"), None)
a = next((s for s in streams if s.get("codec_type") == "audio"), None)
if not v:
    fail("missing video stream")
if not a:
    fail("missing audio stream")
if (v.get("width"), v.get("height")) != (1080, 1920):
    fail(f"expected 1080x1920, got {v.get('width')}x{v.get('height')}")
if v.get("codec_name") != "h264":
    fail(f"expected H.264, got {v.get('codec_name')}")
fps = v.get("avg_frame_rate", "0/1")
try:
    num, den = map(int, fps.split("/"))
    fps_value = num / den
except (ValueError, ZeroDivisionError):
    fail(f"invalid frame rate: {fps}")
if abs(fps_value - 24.0) > 0.01:
    fail(f"expected 24fps, got {fps}")
duration = float(info.get("format", {}).get("duration", 0))
if duration < 69.5:
    fail(f"expected approximately 70 seconds, got {duration:.2f}s")
if a.get("codec_name") not in ("aac", "mp3"):
    fail(f"unsupported audio codec: {a.get('codec_name')}")

srt = captions.read_text(encoding="utf-8")
if srt.count("-->") != 7 or "00:01:10,000" not in srt:
    fail("expected seven caption cues covering the 70-second episode")

print(json.dumps({
    "status": "PRODUCTION_COMPLETE",
    "file": str(video),
    "size_bytes": video.stat().st_size,
    "duration_seconds": round(duration, 2),
    "resolution": "1080x1920",
    "fps": round(fps_value, 3),
    "video_codec": v.get("codec_name"),
    "audio_codec": a.get("codec_name"),
    "caption_cues": 7,
}, indent=2))
