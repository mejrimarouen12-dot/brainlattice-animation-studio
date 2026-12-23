"""Generic seven-beat procedural 3D episode builder.

Loads the existing Pip rig and creates a different animated 3D set for each
beat selected by app/script_pipeline.py. No still-image pans, paid APIs, or
external video-generation services are used.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender_episode as rig

import bpy

FPS = 24
DURATION = 70
TOTAL_FRAMES = FPS * DURATION
WIDTH = int(os.environ.get("BL_WIDTH", "1080"))
HEIGHT = int(os.environ.get("BL_HEIGHT", "1920"))
OUT = Path(os.environ.get("BL_OUTPUT_DIR", "/content/brainlattice_job"))
PLAN_PATH = Path(os.environ.get("BL_SCRIPT_PLAN", str(OUT / "script_plan.json")))
TOPIC = os.environ.get("BL_TOPIC", "Pip's next discovery")
BLEND_PATH = OUT / "pip_script_episode.blend"


def attach(obj, parent):
    world = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_world = world
    return obj


def make_group(name):
    group = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(group)
    group.empty_display_type = "SPHERE"
    group.empty_display_size = 0.12
    return group


def orb(name, location, scale, mat, parent, segments=32, rings=20):
    return attach(rig.sphere(name, location, scale, mat, segments=segments, rings=rings), parent)


def spike(name, location, bottom, top, depth, mat, parent, vertices=32):
    return attach(rig.cone(name, location, bottom, top, depth, mat, vertices), parent)


def line(name, points, radius, mat, parent, cyclic=False):
    return attach(rig.curve_object(name, points, radius, mat, cyclic), parent)


def animate_scale(group, start, end):
    base = tuple(float(value) for value in group.scale)
    hidden = tuple(value * 0.001 for value in base)
    if start <= 1:
        rig.key(group, 1, scale=base)
    else:
        rig.key(group, 1, scale=hidden)
        rig.key(group, start - 1, scale=hidden)
        rig.key(group, start, scale=base)
    rig.key(group, end, scale=base)
    if end < TOTAL_FRAMES:
        rig.key(group, end + 1, scale=hidden)
    rig.set_smooth_keys(group)

def remap_beat_animation(obj, start, end):
    """Map the reusable builder's local 241–480 animation keys onto this beat."""
    if not obj.animation_data or not obj.animation_data.action:
        return
    span = max(1, end - start)
    source_span = 480.0 - 241.0
    action = obj.animation_data.action
    for curve in action.fcurves:
        for point in curve.keyframe_points:
            for vector in (point.co, point.handle_left, point.handle_right):
                vector.x = start + (vector.x - 241.0) * span / source_span
        curve.update()
    rig.set_smooth_keys(obj)


def palette():
    return {
        "orange": rig.material("Pip | warm fox orange", (0.80, 0.19, 0.045), .78),
        "cream": rig.material("Pip | warm cream", (.96, .78, .56), .82),
        "dark": rig.material("Pip | deep brown", (.055, .035, .03), .5),
        "teal": rig.material("Pip | explorer teal", (.025, .32, .34), .42, .12),
        "copper": rig.material("Pip | brushed copper", (.55, .25, .075), .27, .72),
        "glass": rig.material("Pip | blue tinted goggles", (.055, .22, .30), .16, .25),
        "white": rig.material("Pip | eye ivory", (1, .93, .78), .25),
        "black": rig.material("Pip | pupil", (.006, .009, .014), .15),
        "inner": rig.material("Pip | ear russet", (.34, .075, .045), .75),
        "blue": rig.material("Deep ocean blue", (.018, .20, .43), .3, .08),
        "cyan": rig.material("Sea glass turquoise", (.025, .62, .67), .25, .05),
        "green": rig.material("Forest emerald", (.035, .32, .12), .76),
        "leaf": rig.material("Fresh leaf green", (.20, .58, .12), .62),
        "brown": rig.material("Tree bark", (.20, .085, .035), .9),
        "yellow": rig.material("Sunlight gold", (1.0, .48, .055), .35, 0, (1.0, .25, .015), .6),
        "cloud": rig.material("Cloud silver", (.52, .64, .74), .95),
        "purple": rig.material("Cosmic violet", (.18, .10, .48), .32, .2),
        "rock": rig.material("Basalt charcoal", (.07, .095, .13), .95),
        "lava": rig.material("Molten orange", (.95, .10, .008), .25, 0, (.95, .035, .002), .95),
        "pink": rig.material("Coral pink", (.86, .13, .25), .4),
        "whiteGlow": rig.material("Star glow", (.8, .88, 1), .25, 0, (.42, .65, 1), 1.6),
    }


def build_space(group, m):
    planet = orb("Space | rotating blue planet", (1.25, 5.2, 5.4), (2.15, .62, 2.15), m["blue"], group)
    orb("Space | planet cloud band", (1.25, 4.78, 5.45), (1.55, .16, .72), m["cyan"], group)
    ring_points = [(1.25 + math.cos(a) * 2.85, 5.0, 5.4 + math.sin(a) * .72) for a in [i * 2 * math.pi / 64 for i in range(64)]]
    line("Space | icy orbit ring", ring_points, .075, m["whiteGlow"], group, True)
    rocket = spike("Space | explorer rocket nose", (3.3, 3.4, 3.9), .46, .025, 1.25, m["cream"], group, 40)
    rocket.rotation_euler[1] = -.65
    orb("Space | rocket body", (3.3, 3.4, 3.55), (.35, .42, .68), m["whiteGlow"], group)
    for i in range(18):
        x = -2.5 + (i * 1.17) % 7.0
        z = 1.3 + ((i * 1.73) % 6.1)
        orb("Space | bright distant star", (x, 6.7, z), (.055, .055, .055), m["whiteGlow"], group, 12, 8)
    rig.key(planet, 241, rotation=(0, 0, 0))
    rig.key(planet, 480, rotation=(0, 0, math.radians(28)))
    rig.key(rocket, 241, location=(3.3, 3.4, 3.9))
    rig.key(rocket, 480, location=(2.5, 3.4, 5.1))


def build_ocean(group, m):
    for i in range(5):
        x = -1.0 + i * .95
        orb("Ocean | rolling blue water swell", (x, 3.4, 1.05 + (i % 2) * .16), (1.0, .5, .58), m["blue"] if i % 2 else m["cyan"], group)
    for i in range(4):
        x = -1.1 + i * 1.45
        body = orb("Ocean | swimming fish body", (x, 3.0, 3.1 + (i % 2) * 1.2), (.48, .24, .24), m["yellow"] if i % 2 else m["pink"], group)
        tail = spike("Ocean | fish tail", (x - .52, 3.0, 3.1 + (i % 2) * 1.2), .27, .03, .55, m["yellow"], group, 3)
        tail.rotation_euler[1] = math.pi / 2
        rig.key(body, 241, location=(x, 3.0, 3.1 + (i % 2) * 1.2))
        rig.key(body, 480, location=(x + .65, 3.0, 3.4 + (i % 2) * .8))
        rig.key(tail, 241, rotation=(0, 0, -.25))
        rig.key(tail, 480, rotation=(0, 0, .25))
    for i in range(5):
        x = -1.7 + i * .72
        coral = spike("Ocean | branching coral", (x, 4.4, 1.35), .26, .02, 1.65 + (i % 2) * .8, m["pink"] if i % 2 else m["cyan"], group, 7)
        coral.rotation_euler[1] = (i - 2) * .12
    for i in range(9):
        bubble = orb("Ocean | rising bubble", (-1.3 + (i % 3) * 1.1, 2.5, 2.3 + i * .34), (.10, .10, .10), m["whiteGlow"], group, 16, 10)
        rig.key(bubble, 241, location=bubble.location.copy())
        rig.key(bubble, 480, location=(bubble.location.x + .12, bubble.location.y, bubble.location.z + 1.7))


def build_forest(group, m):
    for i in range(6):
        x = -2.0 + i * 1.25
        z = 2.3 + (i % 2) * .55
        spike("Forest | tall tree trunk", (x, 4.2, z), .36, .12, 3.5, m["brown"], group, 10)
        orb("Forest | rounded canopy", (x, 4.05, z + 2.05), (1.0, .62, 1.05), m["green"] if i % 2 else m["leaf"], group)
        orb("Forest | sunlit canopy", (x + .27, 3.78, z + 2.25), (.54, .36, .56), m["leaf"], group)
    for i in range(5):
        x = -1.8 + i * .95
        mushroom = orb("Forest | bright mushroom cap", (x, 2.9, 1.0), (.28, .25, .15), m["pink"], group)
        orb("Forest | mushroom stem", (x, 2.94, .77), (.10, .10, .27), m["cream"], group)
    for i in range(12):
        leaf = orb("Forest | floating leaf", (-2 + (i * .61) % 5.2, 2.8, 2.8 + (i % 4) * .75), (.12, .045, .24), m["leaf"], group, 16, 10)
        rig.key(leaf, 241, rotation=(0, 0, -.3))
        rig.key(leaf, 480, rotation=(0, 0, .8))


def build_weather(group, m):
    for i in range(4):
        x = -1.5 + i * .95
        orb("Weather | cloud bank", (x, 4.6, 5.4 + (i % 2) * .5), (1.02, .55, .68), m["cloud"], group)
    orb("Weather | golden sun", (3.3, 5.0, 6.6), (.72, .32, .72), m["yellow"], group)
    for i in range(18):
        x = -1.6 + (i % 6) * .72
        z = 1.0 + (i // 6) * .9
        drop = orb("Weather | falling raindrop", (x, 3.0, z), (.045, .055, .24), m["cyan"], group, 16, 10)
        rig.key(drop, 241, location=(x, 3.0, z))
        rig.key(drop, 480, location=(x - .15, 3.0, z - .65))
    line("Weather | distant lightning", [(.8, 3.5, 5.2),(.55,3.5,4.4),(.92,3.5,4.0),(.5,3.5,3.0)], .075, m["yellow"], group)


def build_volcano(group, m):
    spike("Volcano | distant basalt cone", (1.5, 5.3, 3.0), 3.7, .25, 6.0, m["rock"], group, 48)
    line("Volcano | molten lava trail", [(1.5,4.55,5.6),(1.8,4.1,4.4),(2.25,3.8,3.1),(2.7,3.4,.2)], .16, m["lava"], group)
    orb("Volcano | magma pool", (2.7, 3.0, .34), (.76, .24, .23), m["lava"], group)
    for i in range(7):
        bubble = orb("Volcano | gas bubble", (.8 + i * .22, 4.3, 1.2 + (i % 3) * .38), (.14, .12, .15), m["yellow"], group, 20, 14)
        rig.key(bubble, 241, scale=(.12, .10, .10))
        rig.key(bubble, 480, scale=(.28, .18, .31))
    for i in range(7):
        ash = orb("Volcano | ash plume", (1.0 + i * .33, 5.2, 6.0 + (i % 3) * .42), (.42, .4, .42), m["cloud"], group)
        rig.key(ash, 241, location=ash.location.copy())
        rig.key(ash, 480, location=(ash.location.x + .3, ash.location.y, ash.location.z + .8))


def build_animal(group, m):
    body = orb("Animal | friendly creature body", (1.3, 4.0, 2.35), (1.15, .58, .74), m["green"], group)
    head = orb("Animal | friendly creature head", (2.25, 3.65, 2.8), (.58, .48, .55), m["yellow"], group)
    orb("Animal | bright eye left", (2.45, 3.22, 2.93), (.09, .06, .12), m["black"], group, 16, 10)
    orb("Animal | bright eye shine", (2.48, 3.16, 2.98), (.035, .025, .04), m["whiteGlow"], group, 12, 8)
    for side in (-1, 1):
        spike("Animal | soft ear", (2.05 + side * .42, 3.8, 3.28), .20, .03, .52, m["pink"], group, 24)
        for leg_x in (0.65, 1.75):
            leg = spike("Animal | moving foot", (leg_x, 4.0, 1.55), .17, .12, .56, m["yellow"], group, 16)
            rig.key(leg, 241, rotation=(side * .1, 0, 0))
            rig.key(leg, 480, rotation=(-side * .22, 0, 0))
    tail = line("Animal | curved tail", [(0.35,4.2,2.4),(-.1,4.2,2.6),(-.35,4.2,2.95)], .12, m["yellow"], group)
    rig.key(tail, 241, rotation=(0, 0, -.2))
    rig.key(tail, 480, rotation=(0, 0, .25))
    rig.key(body, 241, location=body.location.copy())
    rig.key(body, 480, location=(1.55,4.0,2.5))
    rig.key(head, 241, rotation=(0,0,-.12))
    rig.key(head, 480, rotation=(0,0,.12))


def build_science(group, m):
    nucleus = orb("Science | glowing atom core", (1.2, 4.4, 4.35), (.57, .38, .57), m["yellow"], group)
    for plane in range(3):
        points = []
        for i in range(80):
            angle = 2 * math.pi * i / 80
            x = 1.2 + math.cos(angle) * 2.1
            z = 4.35 + math.sin(angle) * .78
            y = 4.4 + math.sin(angle) * .5
            if plane == 1:
                z = 4.35 + math.sin(angle) * 1.55
                y = 4.4 + math.cos(angle) * .9
            if plane == 2:
                x = 1.2 + math.cos(angle) * 1.5
                y = 4.4 + math.sin(angle) * 1.2
            points.append((x, y, z))
        line("Science | atomic orbit", points, .045, m["cyan"], group, True)
        angle = plane * 2.1
        orb("Science | orbiting electron", (1.2 + math.cos(angle) * 2.1, 4.4, 4.35 + math.sin(angle) * .78), (.15, .15, .15), m["whiteGlow"], group, 16, 10)
    for x in (-1.2, 3.6):
        orb("Science | molecule node", (x, 3.8, 2.3), (.3, .3, .3), m["pink"], group)
    line("Science | molecule bond", [(-1.2,3.8,2.3),(1.2,3.8,2.3),(3.6,3.8,2.3)], .09, m["yellow"], group)


BUILDERS = {
    "space": build_space,
    "ocean": build_ocean,
    "forest": build_forest,
    "weather": build_weather,
    "volcano": build_volcano,
    "animal": build_animal,
    "science": build_science,
}


def build_scene():
    if not PLAN_PATH.is_file():
        raise FileNotFoundError(f"Script plan missing: {PLAN_PATH}")
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    if plan.get("schema_version") != 1 or plan.get("duration_seconds") != DURATION or len(plan.get("scenes", [])) != 7:
        raise RuntimeError("Expected a valid version-1 seven-scene script plan.")
    if " ".join(" ".join(s["narration"] for s in plan["scenes"]).split()) != " ".join(str(plan.get("narration", "")).split()):
        raise RuntimeError("The scene narration does not match the supplied script.")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "frames").mkdir(parents=True, exist_ok=True)
    rig.OUT = str(OUT)
    rig.WIDTH = WIDTH
    rig.HEIGHT = HEIGHT
    rig.TOPIC = str(plan.get("title") or TOPIC)
    rig.TOTAL_FRAMES = TOTAL_FRAMES

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    test_cpu = os.environ.get("BL_TEST_CPU", "0") == "1"
    scene.cycles.device = "CPU" if test_cpu else "GPU"
    scene.cycles.samples = 4 if test_cpu else 24
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .045
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 20
    scene.render.filepath = str(OUT / "frames" / "frame_")
    scene.render.use_file_extension = True
    scene.render.threads_mode = "AUTO"
    scene.render.film_transparent = False
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = .3
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = .1

    world = bpy.data.worlds.new("BrainLattice | story world")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.018,.035,.075,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .42

    m = palette()
    floor_mat = rig.material("Story stage | midnight teal floor", (.025,.06,.085), .88)
    bpy.ops.mesh.primitive_plane_add(size=180, location=(0,0,-.15))
    floor = bpy.context.object
    floor.name = "Story stage | continuous ground"
    floor.data.materials.append(floor_mat)

    # Each beat gets its own animated environment group and visible set props.
    groups = []
    for index, beat in enumerate(plan["scenes"]):
        environment = beat.get("environment", "science")
        builder = BUILDERS.get(environment, build_science)
        group = make_group(f"STORY BEAT {index + 1} | {environment}")
        start = int(float(beat["start"]) * FPS) + 1
        end = min(TOTAL_FRAMES, int(float(beat["end"]) * FPS))
        objects_before = set(bpy.data.objects)
        builder(group, m)
        beat_objects = set(bpy.data.objects) - objects_before
        for obj in beat_objects:
            remap_beat_animation(obj, start, end)
        group.location = (-3.2, -2.0, 0.0)
        group.scale = (0.70, 0.70, 0.70)
        animate_scale(group, start, end)
        groups.append(group)

    timing_path = OUT / "caption_timing.json"
    if not timing_path.is_file():
        raise RuntimeError("Create speech-timed captions before building Pip's mouth animation.")
    cues = json.loads(timing_path.read_text(encoding="utf-8"))
    if not cues:
        raise RuntimeError("Speech cue intervals are empty.")
    pip_root = rig.build_pip(
        (m["orange"],m["cream"],m["dark"],m["teal"],m["copper"],m["glass"],m["white"],m["black"],m["inner"]),
        cues,
    )

    def area(name, loc, power, color, size, target):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = power
        data.color = color
        data.shape = "DISK"
        data.size = size
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = loc
        obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
        return obj

    area("Story | warm key", (-8,-12,16), 1850, (1.0,.66,.42), 10, (0,0,4))
    area("Story | cool fill", (8,-6,12), 1550, (.28,.52,1.0), 11, (0,0,5))
    area("Story | rim glow", (0,8,13), 2200, (1.0,.34,.09), 9, (0,1,4))

    cam_data = bpy.data.cameras.new("Pip | script cinematic vertical camera")
    cam = bpy.data.objects.new("Pip | script cinematic vertical camera", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = 40
    cam.data.sensor_fit = "VERTICAL"
    # Composition keeps Pip fully inside the lower frame; compact topic sets sit behind and above him.
    camera_shots = [
        (1, (-3.6,-15.0,4.1), (-3.6,-6.5,2.4)),
        (44, (-3.2,-17.0,6.0), (-3.2,-5.7,3.25)),
    ]
    for i in range(1, 7):
        frame = i * 240 + 1
        camera_shots.append((
            frame,
            (-3.2 - .06 * (i % 2), -17.2, 6.0 + .10 * (i % 3)),
            (-3.2, -5.7, 3.25 + .06 * (i % 2)),
        ))
    camera_shots.append((1680, (-3.6,-15.5,4.8), (-3.6,-6.2,2.7)))
    for frame, loc, target in camera_shots:
        cam.location = loc
        cam.rotation_euler = (Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler()
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)
    rig.set_smooth_keys(cam)

    for frame in (1, 120, 360, 600, 840, 1080, 1320, 1560, 1680):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        face = bpy.data.objects.get("Pip | fox head")
        if face is None:
            raise RuntimeError("Pip's face mesh is missing.")
        projected = rig.world_to_camera_view(scene, cam, face.matrix_world.translation)
        if projected.z <= 0 or not (0.025 <= projected.x <= .975 and .025 <= projected.y <= .975):
            raise RuntimeError(
                f"Pip's face is outside the portrait camera at frame {frame}: "
                f"{projected.x:.3f}, {projected.y:.3f}, depth {projected.z:.3f}"
            )

    scene["brainlattice_topic"] = str(plan.get("title") or TOPIC)
    scene["brainlattice_script_word_count"] = int(plan.get("word_count", 0))
    scene["brainlattice_character"] = "Pip orange fox / brown aviator goggles / teal backpack"
    scene["brainlattice_duration_seconds"] = DURATION

    if test_cpu:
        scene.cycles.device = "CPU"
        scene.cycles.samples = 4
        scene.render.resolution_percentage = 25
    else:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        backend = None
        for candidate in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = candidate
                prefs.get_devices()
                devices = [d for d in prefs.devices if d.type == candidate]
                if devices:
                    for device in prefs.devices:
                        device.use = device.type == candidate
                    backend = candidate
                    break
            except Exception:
                continue
        if not backend:
            raise RuntimeError("No supported NVIDIA GPU. Select a free Colab GPU runtime; CPU fallback is disabled.")
        scene.cycles.device = "GPU"
        modes = scene.cycles.bl_rna.properties["denoiser"].enum_items.keys()
        if backend == "OPTIX" and "OPTIX" in modes:
            scene.cycles.denoiser = "OPTIX"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    print("SCRIPT_PLAN", json.dumps({
        "title": plan.get("title"),
        "word_count": plan.get("word_count"),
        "environments": [beat.get("environment") for beat in plan["scenes"]],
    }))
    print("BLENDER_SCRIPT_SCENE_READY", str(BLEND_PATH))
    return scene


if __name__ == "__main__":
    build_scene()
