"""Create narration, subtitles, sound bed and a validated vertical MP4.
Requires ffmpeg, ffprobe, edge-tts and frame_0001.png ... frame_1680.png.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

FPS = 24
DURATION = 70.0
WIDTH = 1080
HEIGHT = 1920
VOICE = "en-US-AvaNeural"
NARRATION = (
    "Pip thought the mountain was asleep. But deep beneath our feet, Earth's heat can melt solid rock. "
    "This melted rock is called magma. It can collect in a huge underground pocket called a magma chamber. "
    "Magma also contains dissolved gases. As magma moves upward, the pressure around it becomes lower. "
    "Gas bubbles begin to expand, just like bubbles in a fizzy drink. Those growing bubbles help push the magma "
    "through cracks in the rock. If the pressure becomes strong enough, the magma can break through the surface. "
    "Now we call it lava. An eruption may also send ash and hot gases into the sky, so people must stay at a safe distance. "
    "Scientists watch for tiny earthquakes, swelling ground, and changes in volcanic gases. These clues can help "
    "nearby communities prepare. Slowly, the lava cools and turns into solid rock. But here is the big question: "
    "why do some volcanoes explode, while others let lava flow gently? Pip has found the next mystery."
)


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def probe(path: Path) -> dict:
    result = run([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,sample_rate,channels,duration,nb_frames",
        "-of", "json", str(path)
    ])
    return json.loads(result.stdout)


def srt_time(seconds: float) -> str:
    milliseconds = int(round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, ms = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def parse_vtt_time(value: str) -> float:
    value = value.strip().replace(",", ".")
    parts = value.split(":")
    if len(parts) == 2:
        hours, minutes, seconds = 0, int(parts[0]), float(parts[1])
    elif len(parts) == 3:
        hours, minutes, seconds = int(parts[0]), int(parts[1]), float(parts[2])
    else:
        raise ValueError(f"Invalid WebVTT timestamp: {value}")
    return hours * 3600 + minutes * 60 + seconds


def parse_vtt_captions(path: Path) -> list[tuple[float, float, str]]:
    import re
    raw = path.read_text(encoding="utf-8-sig")
    cues = []
    blocks = re.split(r"\n\s*\n", raw.replace("\r\n", "\n").strip())
    for block in blocks:
        lines = [line.strip() for line in block.split("\n") if line.strip()]
        timing_index = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if timing_index is None:
            continue
        left, right = [part.strip().split()[0] for part in lines[timing_index].split("-->", 1)]
        start, end = parse_vtt_time(left), parse_vtt_time(right)
        text_lines = lines[timing_index + 1:]
        text = " ".join(text_lines)
        text = re.sub(r"</?v(?:\s+[^>]*)?>", "", text, flags=re.IGNORECASE)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        if end > start and text:
            cues.append((start, end, text))
    if not cues:
        raise RuntimeError("Edge TTS did not return usable word-timed WebVTT subtitles.")
    return cues


def captions_from_vtt(path: Path) -> list[tuple[float, float, str]]:
    words = []
    for start, end, text in parse_vtt_captions(path):
        for word in text.split():
            words.append((start, end, word))
    grouped = []
    current = []
    start = end = 0.0
    for word_start, word_end, word in words:
        candidate = " ".join([item[2] for item in current] + [word])
        pause = word_start - end if current else 0.0
        if current and (len(current) >= 6 or len(candidate) > 42 or pause > 0.65):
            grouped.append((start, end, " ".join(item[2] for item in current)))
            current = []
        if not current:
            start = word_start
        current.append((word_start, word_end, word))
        end = max(end, word_end)
    if current:
        grouped.append((start, end, " ".join(item[2] for item in current)))
    return [(max(0.0, a), min(DURATION, b), text) for a, b, text in grouped if b > a and a < DURATION]


def write_srt(path: Path, captions: list[tuple[float, float, str]]) -> None:
    rows = []
    for index, (start, end, caption) in enumerate(captions, 1):
        rows.append(f"{index}\n{srt_time(start)} --> {srt_time(end)}\n{caption}\n")
    path.write_text("\n".join(rows), encoding="utf-8")


def escape_subtitle_path(path: Path) -> str:
    value = str(path.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return value.replace(",", "\\,").replace("[", "\\[").replace("]", "\\]")


def make_audio(work: Path) -> tuple[Path, Path, Path]:
    voice = work / "narration.mp3"
    music = work / "ambient_bed.wav"
    accent = work / "discovery_chime.wav"
    subtitles = work / "captions.srt"
    webvtt = work / "narration.vtt"
    timing_json = work / "caption_timing.json"
    cached = (voice, music, accent, subtitles, webvtt, timing_json)
    if all(path.exists() and path.stat().st_size > 100 for path in cached):
        return voice, music, subtitles
    edge_tts = shutil.which("edge-tts")
    if not edge_tts:
        raise RuntimeError("edge-tts is missing. Install it with: pip install edge-tts")
    run([
        edge_tts, "--voice", VOICE, "--rate=-7%", "--text", NARRATION,
        "--write-media", str(voice), "--write-subtitles", str(webvtt)
    ])
    if not voice.exists() or voice.stat().st_size < 15_000:
        raise RuntimeError("Narration generation returned an unexpectedly small audio file")

    run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=196:sample_rate=48000:duration={DURATION}",
        "-f", "lavfi", "-i", f"sine=frequency=246.94:sample_rate=48000:duration={DURATION}",
        "-f", "lavfi", "-i", f"sine=frequency=293.66:sample_rate=48000:duration={DURATION}",
        "-f", "lavfi", "-i", f"sine=frequency=392:sample_rate=48000:duration={DURATION}",
        "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.012:sample_rate=48000:duration={DURATION}",
        "-filter_complex",
        "[0:a]volume=0.030,tremolo=f=0.12:d=0.18[a0];[1:a]volume=0.022,tremolo=f=0.10:d=0.16[a1];"
        "[2:a]volume=0.018,tremolo=f=0.08:d=0.14[a2];[3:a]volume=0.012[a3];"
        "[4:a]lowpass=f=1400,highpass=f=500,volume=0.10[a4];"
        "[a0][a1][a2][a3][a4]amix=inputs=5:duration=longest:normalize=0,"
        "afade=t=in:st=0:d=4,afade=t=out:st=65:d=5[m]",
        "-map", "[m]", "-t", str(DURATION), "-c:a", "pcm_s16le", str(music)
    ])

    run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "sine=frequency=659.25:sample_rate=48000:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=783.99:sample_rate=48000:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=987.77:sample_rate=48000:duration=2",
        "-filter_complex",
        "[0:a]volume=0.13,afade=t=in:st=0:d=0.3,afade=t=out:st=1.2:d=0.8[a0];"
        "[1:a]volume=0.09,afade=t=in:st=0.25:d=0.3,afade=t=out:st=1.2:d=0.8[a1];"
        "[2:a]volume=0.06,afade=t=in:st=0.5:d=0.3,afade=t=out:st=1.2:d=0.8[a2];"
        "[a0][a1][a2]amix=inputs=3:duration=longest,adelay=47000|47000,"
        "apad=pad_dur=70,atrim=duration=70,volume=0.28[out]",
        "-map", "[out]", "-t", str(DURATION), "-c:a", "pcm_s16le", str(accent)
    ])
    timed_captions = captions_from_vtt(webvtt)
    write_srt(subtitles, timed_captions)
    (work / "caption_timing.json").write_text(
        json.dumps([{"start": a, "end": b, "text": text} for a, b, text in timed_captions], indent=2),
        encoding="utf-8"
    )
    return voice, music, subtitles


def assemble(frames: Path, output: Path, work: Path) -> dict:
    expected = int(FPS * DURATION)
    frame_files = sorted(frames.glob("frame_*.png"))
    if len(frame_files) != expected:
        raise RuntimeError(f"Frame validation failed: expected {expected}, found {len(frame_files)}")
    pattern = frames / "frame_%04d.png"
    voice, music, subtitles = make_audio(work)
    voice_info = probe(voice)
    voice_seconds = float(voice_info["format"]["duration"])
    tempo = max(0.75, min(1.35, voice_seconds / DURATION))
    subtitle_filter = escape_subtitle_path(subtitles)
    vf = (
        f"subtitles='{subtitle_filter}':force_style="
        "'FontName=DejaVu Sans,FontSize=52,Bold=1,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H0010141E,BorderStyle=1,Outline=3,Shadow=2,Alignment=2,MarginV=230'"
    )
    common = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-framerate", str(FPS), "-start_number", "1", "-i", str(pattern),
        "-i", str(voice), "-i", str(music), "-i", str(work / "discovery_chime.wav"),
        "-vf", vf,
        "-filter_complex",
        f"[1:a]atempo={tempo:.5f},volume=1.0,apad=pad_dur=2,atrim=duration={DURATION}[voice];"
        "[2:a]volume=0.45[bed];[3:a]volume=0.42[impact];"
        "[voice][bed][impact]amix=inputs=3:duration=longest:normalize=0,alimiter=limit=0.94[a]",
        "-map", "0:v:0", "-map", "[a]", "-frames:v", str(expected), "-t", str(DURATION),
    ]
    audio_and_container = [
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)
    ]
    try:
        run(common + [
            "-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq",
            "-rc", "vbr", "-cq", "19", "-b:v", "0", "-maxrate", "4M", "-bufsize", "8M"
        ] + audio_and_container)
        video_encoder = "h264_nvenc"
    except subprocess.CalledProcessError:
        output.unlink(missing_ok=True)
        run(common + [
            "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-threads", "2",
            "-maxrate", "4M", "-bufsize", "8M"
        ] + audio_and_container)
        video_encoder = "libx264"


    result = probe(output)
    streams = result.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float(result.get("format", {}).get("duration", 0))
    size = int(result.get("format", {}).get("size", 0))
    frame_rate = (video or {}).get("avg_frame_rate", "0/1")
    try:
        fps_value = float(frame_rate.split("/")[0]) / float(frame_rate.split("/")[1])
    except (ValueError, ZeroDivisionError, IndexError):
        fps_value = 0.0
    audio_seconds = float((audio or {}).get("duration", 0) or 0)
    checks = {
        "duration_at_least_60s": duration >= 60,
        "vertical_1080x1920": bool(video and video.get("width") == WIDTH and video.get("height") == HEIGHT),
        "h264_video": bool(video and video.get("codec_name") == "h264"),
        "fps_24": abs(fps_value - FPS) < 0.02,
        "aac_audio": bool(audio and audio.get("codec_name") == "aac"),
        "audio_48khz_stereo": bool(audio and int(audio.get("sample_rate", 0)) == 48000 and int(audio.get("channels", 0)) == 2),
        "audio_track_covers_episode": audio_seconds >= 69.5,
        "captions_present": subtitles.exists() and subtitles.stat().st_size > 100,
        "caption_timing_present": (work / "caption_timing.json").exists(),
        "narration_present": voice.exists() and voice.stat().st_size > 15_000,
        "output_size_over_1mb": size > 1_000_000,
    }
    report = {
        "status": "PRODUCTION_COMPLETE" if all(checks.values()) else "FAILED_VALIDATION",
        "file": str(output),
        "duration_seconds": round(duration, 3),
        "resolution": f"{video.get('width')}x{video.get('height')}" if video else None,
        "video_codec": video.get("codec_name") if video else None,
        "audio_codec": audio.get("codec_name") if audio else None,
        "fps": round(fps_value, 3),
        "audio_duration_seconds": round(audio_seconds, 3),
        "subtitle_cues": len(json.loads((work / "caption_timing.json").read_text())) if (work / "caption_timing.json").exists() else 0,
        "video_encoder": video_encoder,
        "size_bytes": size,
        "checks": checks,
    }
    (work / "validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if not all(checks.values()):
        raise RuntimeError("Final MP4 failed validation: " + json.dumps(report, ensure_ascii=False))
    return report


def main() -> int:
    global NARRATION
    parser = argparse.ArgumentParser()
    parser.add_argument("--script-plan", default="", help="JSON plan generated from a user-provided narration script")
    parser.add_argument("--frames", default="/content/brainlattice_job/frames")
    parser.add_argument("--work", default="/content/brainlattice_job")
    parser.add_argument("--output", default="/content/brainlattice_job/BrainLattice_Pip_Volcano.mp4")
    parser.add_argument("--prepare-audio", action="store_true", help="Generate narration, speech-timed captions and sound assets only")
    args = parser.parse_args()
    if args.script_plan:
        plan_path = Path(args.script_plan)
        if not plan_path.is_file():
            raise FileNotFoundError(f"Script plan not found: {plan_path}")
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        if plan.get("schema_version") != 1 or plan.get("duration_seconds") != int(DURATION):
            raise RuntimeError("Unsupported script plan or duration; expected a version-1 70-second plan.")
        scenes = plan.get("scenes")
        if not isinstance(scenes, list) or len(scenes) != 7:
            raise RuntimeError("The script plan must contain exactly seven timed scenes.")
        narration = str(plan.get("narration", "")).strip()
        if len(narration.split()) < 115:
            raise RuntimeError("Script plan narration is too short for the 70-second episode.")
        if " ".join(" ".join(str(scene.get("narration", "")) for scene in scenes).split()) != " ".join(narration.split()):
            raise RuntimeError("Scene narration does not match the supplied script.")
        NARRATION = narration
        print(f"Using supplied script plan: {plan.get('title', 'Untitled')} ({plan.get('word_count')} words)")
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    if args.prepare_audio:
        voice, music, subtitles = make_audio(work)
        timing = json.loads((work / "caption_timing.json").read_text(encoding="utf-8"))
        print(json.dumps({
            "status": "AUDIO_READY",
            "voice": str(voice),
            "caption_cues": len(timing),
            "captions": str(subtitles),
        }, indent=2))
        return 0
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    missing = [item for item in ("ffmpeg", "ffprobe") if not shutil.which(item)]
    if missing:
        raise RuntimeError("Missing system tools: " + ", ".join(missing))
    report = assemble(Path(args.frames), output, work)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
