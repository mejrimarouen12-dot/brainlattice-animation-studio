#!/usr/bin/env python3
"""Build original two-character narration, an ambient score, and timed captions."""
from __future__ import annotations

import asyncio
import subprocess
import wave
from pathlib import Path

import edge_tts
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)
DURATION = 70
SAMPLE_RATE = 32000

LINES = [
    ("en-US-AnaNeural", "Hey, explorers! I'm Pip. Why can a quiet mountain suddenly roar? Let's uncover the secret inside a volcano.",
     "Hey, explorers! I'm Pip. Let's uncover a volcano's secret."),
    ("en-US-AvaNeural", "Deep below Earth's crust, intense heat melts rock into a glowing liquid called magma. It is not lava yet.",
     "Deep below Earth, heat melts rock into a glowing liquid called MAGMA."),
    ("en-US-AnaNeural", "Magma is often lighter than the solid rock around it, so it can rise through cracks and weak places in the crust.",
     "Magma can rise through cracks in Earth's rocky crust."),
    ("en-US-AvaNeural", "Some magma collects in a huge underground chamber. It also carries dissolved gases, hidden inside the molten rock.",
     "Magma can gather in a chamber, carrying dissolved gases."),
    ("en-US-AnaNeural", "As magma rises, pressure drops. Gas bubbles expand, pushing upward. More bubbles mean more pressure building inside.",
     "As pressure falls, gas bubbles expand and push upward."),
    ("en-US-AvaNeural", "When pressure wins, magma breaks through the volcano. At the surface it becomes lava, and hot ash can burst skyward.",
     "When magma reaches the surface, it is called LAVA. Ash and hot gases may erupt too."),
    ("en-US-AnaNeural", "Lava cools into solid rock. New layers can build the mountain. Follow BrainLattice for another amazing discovery!",
     "Lava cools into rock. Follow BrainLattice for another discovery!")
]

def run(args: list[str]) -> None:
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

async def make_voice() -> None:
    clips: list[Path] = []
    for index, (voice, text, _) in enumerate(LINES, 1):
        target = ASSETS / f"voice_{index:02}.mp3"
        communicator = edge_tts.Communicate(text, voice, rate="+4%", volume="+0%")
        await communicator.save(str(target))
        if not target.exists() or target.stat().st_size < 8_000:
            raise RuntimeError(f"Voice service returned an empty clip for scene {index}")
        clips.append(target)

    args = ["ffmpeg", "-y"]
    for clip in clips:
        args += ["-i", str(clip)]
    filters = []
    labels = []
    for i in range(len(clips)):
        filters.append(
            f"[{i}:a]aresample={SAMPLE_RATE},atempo=1.02,"
            f"apad=pad_dur=10,atrim=duration=10,asetpts=PTS-STARTPTS[a{i}]"
        )
        labels.append(f"[a{i}]")
    filters.append("".join(labels) + f"concat=n={len(clips)}:v=0:a=1[out]")
    args += [
        "-filter_complex", ";".join(filters),
        "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "160k",
        "-t", str(DURATION), str(ASSETS / "narration.mp3")
    ]
    run(args)

def make_score() -> None:
    n = DURATION * SAMPLE_RATE
    t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
    score = np.zeros(n, dtype=np.float32)
    chords = [
        (110.00, 164.81, 196.00, 261.63),
        (82.41, 123.47, 164.81, 220.00),
        (98.00, 146.83, 196.00, 246.94),
        (87.31, 130.81, 174.61, 220.00),
        (73.42, 110.00, 146.83, 196.00),
        (65.41, 98.00, 130.81, 196.00),
        (87.31, 130.81, 174.61, 261.63),
    ]
    for scene, notes in enumerate(chords):
        start = scene * 10
        mask = (t >= start) & (t < start + 10)
        local = t[mask] - start
        fade = np.minimum(1.0, local / 1.8) * np.minimum(1.0, (10.0 - local) / 1.6)
        swell = 0.78 + 0.22 * np.sin(2 * np.pi * 0.075 * local + scene * 0.4)
        bed = np.zeros_like(local)
        for j, frequency in enumerate(notes):
            bed += (0.52 / (j + 1)) * np.sin(2 * np.pi * frequency * local + j * 0.6)
        score[mask] += (bed / 2.3) * fade * swell * 0.17

    # Low, restrained rumble as pressure builds, then a short eruption impact.
    rng = np.random.default_rng(20261204)
    control_t = np.linspace(0, DURATION, int(DURATION * 180) + 1, dtype=np.float32)
    noise = rng.normal(0, 1, control_t.size).astype(np.float32)
    rumble = np.interp(t, control_t, noise).astype(np.float32)
    build = np.exp(-0.5 * ((t - 46.0) / 4.0) ** 2).astype(np.float32)
    blast = np.exp(-0.5 * ((t - 51.0) / 1.15) ** 2).astype(np.float32)
    score += rumble * build * 0.035
    score += rumble * blast * 0.075
    score += np.sin(2 * np.pi * (42.0 + 5.0 * np.sin(2 * np.pi * 0.2 * t)) * t) * build * 0.035

    # Soft transition swells at scene changes.
    for moment in (10, 20, 30, 40, 50, 60):
        rise = np.clip((t - (moment - 0.75)) / 0.75, 0, 1)
        fall = np.clip((moment + 0.8 - t) / 0.8, 0, 1)
        env = rise * fall
        sweep = 180 + 420 * np.clip((t - (moment - 0.75)) / 1.55, 0, 1)
        score += 0.018 * env * np.sin(2 * np.pi * sweep * t)

    score = np.tanh(score * 1.7).astype(np.float32)
    stereo = np.column_stack((score, np.roll(score, int(SAMPLE_RATE * 0.009))))
    pcm = np.clip(stereo * 32767, -32768, 32767).astype("<i2")
    with wave.open(str(ASSETS / "score.wav"), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm.tobytes())

def write_srt() -> None:
    rows = []
    for i, (_, _, caption) in enumerate(LINES, 1):
        start = (i - 1) * 10
        end = i * 10
        start_stamp = f"00:{start // 60:02}:{start % 60:02},000"
        end_stamp = f"00:{end // 60:02}:{end % 60:02},000"
        rows.append(f"{i}\n{start_stamp} --> {end_stamp}\n{caption}\n")
    (ASSETS / "captions.srt").write_text("\n".join(rows), encoding="utf-8")

async def main() -> None:
    await make_voice()
    make_score()
    write_srt()
    print("Audio assets created: two alternating voices, 70-second score, and captions.")

if __name__ == "__main__":
    asyncio.run(main())
