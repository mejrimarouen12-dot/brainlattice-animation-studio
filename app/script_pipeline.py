"""Deterministic script planner for the free Pip 3D renderer.

This is deliberately a transparent, offline planner rather than a claim of
unbounded AI scene generation. It preserves the supplied narration verbatim
apart from whitespace normalization and maps each beat to a reusable 3D set.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

DURATION_SECONDS = 70
SCENE_COUNT = 7
MIN_WORDS = 115
MAX_WORDS = 200
FPS = 24
WIDTH = 1080
HEIGHT = 1920

ENVIRONMENTS: dict[str, dict[str, Any]] = {
    "space": {
        "terms": {"space", "astronaut", "planet", "galaxy", "moon", "star", "rocket", "orbit", "solar", "gravity", "mars", "jupiter", "satellite"},
        "assets": ["planet", "orbit_rings", "rocket", "stars"],
        "action": "Pip points toward a rotating planet while a small rocket sweeps across the scene.",
    },
    "ocean": {
        "terms": {"ocean", "sea", "underwater", "undersea", "marine", "seabed", "tide", "coral", "fish", "whale", "shark", "dolphin", "reef", "wave", "deep", "submarine"},
        "assets": ["underwater_rocks", "fish", "coral", "rising_bubbles"],
        "action": "Pip explores an underwater world as fish swim past coral and bubbles rise.",
    },
    "forest": {
        "terms": {"forest", "tree", "trees", "plant", "plants", "leaf", "leaves", "flower", "flowers", "photosynthesis", "roots", "wood", "jungle"},
        "assets": ["layered_trees", "mushrooms", "flowers", "floating_leaves"],
        "action": "Pip walks through a layered forest while leaves and small woodland details move.",
    },
    "weather": {
        "terms": {"weather", "cloud", "clouds", "rain", "storm", "thunder", "lightning", "wind", "snow", "tornado", "hurricane", "temperature"},
        "assets": ["volumetric_clouds", "rain", "lightning", "sun"],
        "action": "Pip reacts as clouds drift, rain falls and a safe stylized lightning flash appears.",
    },
    "volcano": {
        "terms": {"volcano", "volcanoes", "magma", "lava", "eruption", "erupt", "crater", "ash", "melted"},
        "assets": ["basalt_mountain", "magma_flow", "gas_bubbles", "ash_cloud"],
        "action": "Pip observes glowing magma, expanding gas bubbles and a distant volcanic plume.",
    },
    "animal": {
        "terms": {"animal", "animals", "habitat", "mammal", "mammals", "bird", "birds", "insect", "insects", "bee", "bees", "butterfly", "butterflies", "dinosaur", "dinosaur"},
        "assets": ["friendly_creature", "habitat_plants", "tracks", "butterflies"],
        "action": "Pip discovers a friendly 3D creature and follows its movement through its habitat.",
    },
    "science": {
        "terms": {"atom", "atoms", "molecule", "molecules", "electricity", "magnet", "magnetic", "energy", "matter", "cell", "cells", "force", "experiment", "chemical", "gravity", "light", "sound"},
        "assets": ["molecule", "atomic_orbits", "glowing_core", "floating_particles"],
        "action": "Pip demonstrates the idea beside a rotating 3D science model with moving parts.",
    },
}

def normalize_script(script: str) -> str:
    if not isinstance(script, str):
        raise ValueError("Script must be plain text.")
    text = re.sub(r"\s+", " ", script).strip()
    if len(text) > 12000:
        raise ValueError("Script is too long. Keep it under 12,000 characters.")
    if not text:
        raise ValueError("Write your narration script first.")
    return text

def count_words(script: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", script))

def _split_balanced_words(script: str, count: int) -> list[str]:
    words = script.split()
    if len(words) < count:
        raise ValueError(f"Script needs at least {count} words to create {count} distinct scenes.")
    chunks: list[str] = []
    cursor = 0
    for index in range(count):
        remaining_words = len(words) - cursor
        remaining_chunks = count - index
        take = round(remaining_words / remaining_chunks)
        if index == count - 1:
            take = remaining_words
        chunk = " ".join(words[cursor:cursor + take]).strip()
        if chunk:
            chunks.append(chunk)
        cursor += take
    if len(chunks) != count or any(not chunk for chunk in chunks):
        raise ValueError("Could not divide the script into seven balanced scenes.")
    return chunks

def _environment_for(text: str) -> str:
    tokens = set(re.findall(r"[a-z]+", text.lower()))
    scores = {
        name: len(tokens.intersection(data["terms"]))
        for name, data in ENVIRONMENTS.items()
    }
    best = max(scores, key=scores.get)
    return best if scores[best] else "science"

def make_script_plan(title: str, script: str) -> dict[str, Any]:
    narration = normalize_script(script)
    words = count_words(narration)
    if words < MIN_WORDS or words > MAX_WORDS:
        raise ValueError(
            f"Script length is {words} words. For this 70-second format, use "
            f"{MIN_WORDS}–{MAX_WORDS} words."
        )
    safe_title = re.sub(r"\s+", " ", str(title or "")).strip()[:140]
    if not safe_title:
        safe_title = " ".join(narration.split()[:8]).rstrip(".,!?") or "Pip's Next Discovery"

    chunks = _split_balanced_words(narration, SCENE_COUNT)
    scenes = []
    scene_seconds = DURATION_SECONDS / SCENE_COUNT
    for index, beat in enumerate(chunks):
        start = round(index * scene_seconds, 3)
        end = round((index + 1) * scene_seconds, 3)
        environment = _environment_for(beat)
        template = ENVIRONMENTS[environment]
        scenes.append({
            "index": index + 1,
            "start": start,
            "end": end,
            "duration": round(end - start, 3),
            "narration": beat,
            "environment": environment,
            "assets": list(template["assets"]),
            "character_action": template["action"],
        })

    return {
        "schema_version": 1,
        "title": safe_title,
        "narration": narration,
        "word_count": words,
        "duration_seconds": DURATION_SECONDS,
        "fps": FPS,
        "width": WIDTH,
        "height": HEIGHT,
        "character": "Pip: orange fox, expressive eyes, brown aviator goggles, teal backpack",
        "scene_count": SCENE_COUNT,
        "scenes": scenes,
        "planner": "deterministic_keyword_templates_v1",
        "quality_note": (
            "Reusable procedural 3D environment templates are selected from each "
            "script beat. This is not unrestricted text-to-video generation."
        ),
    }

def main() -> int:
    parser = argparse.ArgumentParser(description="Build a 7-scene Pip 3D script plan.")
    parser.add_argument("--script", required=True, help="Text file containing the narration.")
    parser.add_argument("--title", default="")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    script_path = Path(args.script)
    output_path = Path(args.output)
    if not script_path.is_file():
        raise FileNotFoundError(f"Script file not found: {script_path}")
    plan = make_script_plan(args.title, script_path.read_text(encoding="utf-8"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "status": "SCRIPT_PLAN_READY",
        "title": plan["title"],
        "word_count": plan["word_count"],
        "scenes": plan["scene_count"],
        "duration_seconds": plan["duration_seconds"],
        "environments": [scene["environment"] for scene in plan["scenes"]],
        "output": str(output_path),
    }, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
