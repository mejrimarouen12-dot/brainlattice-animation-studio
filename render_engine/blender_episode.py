"""Build a self-contained 70-second stylized 3D Pip episode in Blender.
Run with: blender -b --python blender_episode.py
No external models, image assets, APIs, or paid services are required.
"""
import bpy
import json
import math
import os
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

FPS = 24
DURATION = 70
TOTAL_FRAMES = FPS * DURATION
OUT = os.environ.get("BL_OUTPUT_DIR", "/content/brainlattice_job")
WIDTH = int(os.environ.get("BL_WIDTH", "1080"))
HEIGHT = int(os.environ.get("BL_HEIGHT", "1920"))
TOPIC = os.environ.get("BL_TOPIC", "Why do volcanoes erupt?")
BLEND_PATH = os.path.join(OUT, "pip_episode.blend")
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)


def material(name, color, roughness=0.55, metallic=0.0, emission=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.0)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        socket = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        if socket:
            socket.default_value = (*emission, 1.0)
        power = bsdf.inputs.get("Emission Strength")
        if power:
            power.default_value = strength
    return m


def smooth(obj):
    if obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def sphere(name, loc, scale, mat, parent=None, segments=32, rings=20):
    spawn = (0, 0, 0) if parent else loc
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1, location=spawn)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    smooth(o)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse.identity()
        o.location = loc
    return o


def cone(name, loc, radius_bottom, radius_top, depth, mat, vertices=64):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius_bottom, radius2=radius_top, depth=depth, location=loc)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    smooth(o)
    bevel = o.modifiers.new("soft rock edges", "BEVEL")
    bevel.width = 0.16
    bevel.segments = 3
    o.modifiers.new("weighted corner normals", "WEIGHTED_NORMAL")
    return o


def curve_object(name, points, bevel, mat, cyclic=False):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.resolution_u = 24
    c.bevel_depth = bevel
    c.bevel_resolution = 4
    s = c.splines.new("BEZIER")
    s.bezier_points.add(len(points) - 1)
    for bp, co in zip(s.bezier_points, points):
        bp.co = co
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    s.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, c)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat)
    return o


def key(obj, frame, location=None, rotation=None, scale=None):
    if location is not None:
        obj.location = location
        obj.keyframe_insert(data_path="location", frame=frame)
    if rotation is not None:
        obj.rotation_euler = rotation
        obj.keyframe_insert(data_path="rotation_euler", frame=frame)
    if scale is not None:
        obj.scale = scale
        obj.keyframe_insert(data_path="scale", frame=frame)


def set_smooth_keys(obj):
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"


def build_pip(mats, speech_cues=None):
    orange, cream, dark, teal, copper, glass, white, black, inner = mats
    root = bpy.data.objects.new("PIP | character root", None)
    bpy.context.collection.objects.link(root)
    root.location = (-3.6, -7.2, 0.0)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.35

    body = bpy.data.objects.new("PIP | body control", None)
    bpy.context.collection.objects.link(body)
    body.parent = root
    body.location = (0, 0, 1.42)
    sphere("Pip | soft orange body", (0, 0, 0), (0.68, 0.48, 0.94), orange, body)
    sphere("Pip | cream chest", (0, -0.405, -0.13), (0.45, 0.12, 0.68), cream, body)
    sphere("Pip | teal backpack", (0, 0.42, 0.12), (0.52, 0.26, 0.66), teal, body)
    for side in (-1, 1):
        strap = curve_object("Pip | backpack strap", [(side*.43,-.30,.62),(side*.52,-.38,.18),(side*.43,-.31,-.36)], .055, copper)
        strap.parent = body
        strap.location = (0,0,0)

    head = bpy.data.objects.new("PIP | head control", None)
    bpy.context.collection.objects.link(head)
    head.parent = body
    head.location = (0, -0.04, 1.0)
    sphere("Pip | fox head", (0, 0, 0), (0.79, 0.62, 0.68), orange, head)
    sphere("Pip | muzzle", (0, -0.57, -0.20), (0.40, 0.24, 0.28), cream, head)
    sphere("Pip | nose", (0, -0.80, -0.12), (0.11, 0.075, 0.085), black, head)
    smile = curve_object(
        "Pip | clear friendly smile",
        [(-.20,-.755,-.29),(-.12,-.805,-.37),(0,-.825,-.40),(.12,-.805,-.37),(.20,-.755,-.29)],
        .028, dark
    )
    smile.parent = head
    speaking_mouth = sphere(
        "Pip | animated speaking mouth",
        (0, -.775, -.345), (.012, .026, .012), dark, head, 24, 16
    )
    tongue = sphere(
        "Pip | speaking tongue",
        (0, -.802, -.385), (.001, .001, .001), inner, head, 20, 12
    )
    eyes_to_blink = []
    for side in (-1, 1):
        ear = cone("Pip | pointed ear", (side*.48, .0, .62), .28, .035, .78, orange, 40)
        ear.parent = head
        ear.location = (side*.48, .0, .63)
        ear.rotation_euler[1] = -side*.20
        inner_ear = cone("Pip | inner ear", (0,0,0), .16, .02, .51, inner, 32)
        inner_ear.parent = head
        inner_ear.location = (side*.48, -.12, .67)
        inner_ear.rotation_euler[1] = -side*.20
        eye_white = sphere("Pip | eye white", (side*.29, -.535, .11), (.18,.09,.22), white, head)
        eye_pupil = sphere("Pip | eye pupil", (side*.29, -.615, .09), (.087,.045,.13), black, head)
        eye_sparkle = sphere("Pip | eye sparkle", (side*.265, -.658, .15), (.035,.02,.045), white, head, 16, 12)
        eyes_to_blink.extend([
            (eye_white, (.18,.09,.22)),
            (eye_pupil, (.087,.045,.13)),
            (eye_sparkle, (.035,.02,.045)),
        ])
        bpy.ops.mesh.primitive_torus_add(major_segments=40, minor_segments=12, location=(0,0,0), major_radius=.225, minor_radius=.045)
        rim = bpy.context.object
        rim.name = "Pip | aviator goggle rim"
        rim.parent = head
        rim.location = (side*.285, -.575, .43)
        rim.rotation_euler[0] = math.radians(90)
        rim.data.materials.append(copper)
        sphere("Pip | goggle lens", (side*.285, -.565, .43), (.185,.035,.185), glass, head)
    brow = curve_object("Pip | goggle strap", [(-.64,.08,.46),(-.40,.18,.53),(0,.20,.54),(.40,.18,.53),(.64,.08,.46)], .035, dark)
    brow.parent = head

    arms, legs = [], []
    for side in (-1, 1):
        arm = bpy.data.objects.new("PIP | arm pivot", None)
        bpy.context.collection.objects.link(arm)
        arm.parent = body
        arm.location = (side*.60, -.02, .34)
        sphere("Pip | arm", (side*.13, -.04, -.36), (.20,.20,.47), orange, arm)
        sphere("Pip | paw", (side*.15, -.10, -.72), (.20,.18,.19), cream, arm)
        arms.append(arm)
        leg = bpy.data.objects.new("PIP | leg pivot", None)
        bpy.context.collection.objects.link(leg)
        leg.parent = body
        leg.location = (side*.31, 0, -.68)
        sphere("Pip | leg", (0,0,-.27), (.20,.22,.40), orange, leg)
        sphere("Pip | explorer boot", (0,-.12,-.55), (.26,.34,.17), dark, leg)
        legs.append(leg)

    tail = bpy.data.objects.new("PIP | tail control", None)
    bpy.context.collection.objects.link(tail)
    tail.parent = body
    tail.location = (0, .32, -.18)
    curve_object("Pip | fluffy curved tail", [(0,0,0),(.12,.32,-.26),(.34,.56,-.60),(.55,.48,-.83)], .22, orange).parent = tail
    sphere("Pip | cream tail tip", (.55,.48,-.83), (.23,.22,.25), cream, tail)

    for frame, z in [(1,1.42),(100,1.52),(190,1.42),(380,1.50),(520,1.42),(760,1.48),(940,1.42),(1200,1.58),(1400,1.42),(1680,1.48)]:
        key(body, frame, location=(0,0,z))
    for frame, y in [(1,0),(110,-.20),(210,.12),(360,-.15),(520,.10),(760,-.12),(1000,.08),(1250,-.12),(1450,.16),(1680,0)]:
        key(head, frame, rotation=(0,0,y))
    # Brief synchronized blinks add life without relying on external facial rigs.
    for eye_obj, base_scale in eyes_to_blink:
        for blink_frame in (75, 300, 540, 810, 1090, 1450, 1630):
            key(eye_obj, blink_frame-2, scale=base_scale)
            key(eye_obj, blink_frame, scale=(base_scale[0], base_scale[1], .008))
            key(eye_obj, blink_frame+2, scale=base_scale)

    # Mouth activity follows actual generated speech cue intervals.
    closed_mouth = (.012,.026,.012)
    closed_tongue = (.001,.001,.001)
    key(speaking_mouth, 1, scale=closed_mouth)
    key(tongue, 1, scale=closed_tongue)
    for cue in speech_cues or []:
        start_frame = max(1, int(float(cue["start"]) * FPS) + 1)
        end_frame = min(TOTAL_FRAMES, int(float(cue["end"]) * FPS) + 1)
        if end_frame <= start_frame:
            continue
        key(speaking_mouth, start_frame, scale=closed_mouth)
        key(tongue, start_frame, scale=closed_tongue)
        for talk_frame in range(start_frame + 1, end_frame, 8):
            key(speaking_mouth, talk_frame, scale=(.105,.035,.082))
            key(tongue, talk_frame, scale=(.048,.012,.020))
            key(speaking_mouth, min(end_frame, talk_frame+3), scale=(.075,.032,.052))
            key(tongue, min(end_frame, talk_frame+3), scale=(.025,.010,.012))
            close_frame = min(end_frame, talk_frame+6)
            key(speaking_mouth, close_frame, scale=closed_mouth)
            key(tongue, close_frame, scale=closed_tongue)
        key(speaking_mouth, end_frame, scale=closed_mouth)
        key(tongue, end_frame, scale=closed_tongue)

    for i, arm in enumerate(arms):
        sign = -1 if i == 0 else 1
        for frame, angle in [(1,0),(130,sign*.62),(220,0),(440,sign*.35),(600,0),(880,sign*.55),(1080,0),(1260,sign*.75),(1420,0),(1600,sign*.35),(1680,0)]:
            key(arm, frame, rotation=(angle,0,sign*angle*.35))
    for i, leg in enumerate(legs):
        sign = 1 if i == 0 else -1
        for frame, angle in [(1,0),(120,sign*.20),(220,0),(400,sign*.12),(520,0),(880,sign*.17),(1040,0),(1680,0)]:
            key(leg, frame, rotation=(angle,0,0))
    for frame, angle in [(1,0),(200,.22),(440,-.18),(720,.24),(980,-.18),(1240,.36),(1480,-.12),(1680,.20)]:
        key(tail, frame, rotation=(angle*.4,0,angle))
    for obj in [root, body, head, tail, speaking_mouth, tongue] + arms + legs + [eye[0] for eye in eyes_to_blink]:
        set_smooth_keys(obj)
    return root


def build_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    test_cpu = os.environ.get("BL_TEST_CPU", "0") == "1"
    scene.cycles.device = "CPU" if test_cpu else "GPU"
    scene.cycles.samples = 4 if test_cpu else 24
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.045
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
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 20
    scene.render.filepath = os.path.join(OUT, "frames", "frame_")
    scene.render.use_file_extension = True
    scene.render.threads_mode = "AUTO"
    scene.render.film_transparent = False
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.35
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.15
    scene.view_settings.gamma = 1.0

    world = bpy.data.worlds.new("Volcano twilight world")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.018,.035,.075,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .32

    mats = {
        "orange": material("Pip | warm fox orange", (.80,.19,.045), .78),
        "cream": material("Pip | warm cream", (.96,.78,.56), .82),
        "dark": material("Pip | deep brown", (.055,.035,.03), .5),
        "teal": material("Pip | explorer teal", (.025,.32,.34), .42, .12),
        "copper": material("Pip | brushed copper", (.55,.25,.075), .27, .72),
        "glass": material("Pip | blue tinted goggles", (.055,.22,.30), .16, .25),
        "white": material("Pip | eye ivory", (1,.93,.78), .25),
        "black": material("Pip | pupil", (.006,.009,.014), .15),
        "inner": material("Pip | ear russet", (.34,.075,.045), .75),
        "rock": material("Basalt | charcoal stone", (.052,.071,.095), .93),
        "rock2": material("Basalt | cool slate", (.12,.17,.21), .87),
        "lava": material("Magma | molten orange", (.95,.10,.008), .25, 0, (.9,.035,.002), .85),
        "lava2": material("Magma | hot gold core", (1,.45,.015), .24, 0, (1,.12,.004), 1.25),
        "smoke": material("Ash cloud", (.20,.24,.29), .98),
        "crystal": material("Obsidian crystal", (.035,.10,.16), .22, .45),
    }

    # Procedural basalt grain keeps the mountain from reading as a smooth cone.
    for rock_mat in (mats["rock"], mats["rock2"]):
        rock_nodes = rock_mat.node_tree.nodes
        rock_links = rock_mat.node_tree.links
        rock_bsdf = rock_nodes.get("Principled BSDF")
        rock_noise = rock_nodes.new("ShaderNodeTexNoise")
        rock_noise.inputs["Scale"].default_value = 5.2
        rock_noise.inputs["Detail"].default_value = 6.0
        rock_noise.inputs["Roughness"].default_value = 0.72
        rock_ramp = rock_nodes.new("ShaderNodeValToRGB")
        rock_ramp.color_ramp.elements[0].position = 0.22
        rock_ramp.color_ramp.elements[0].color = (0.025, 0.038, 0.050, 1)
        rock_ramp.color_ramp.elements[1].position = 0.78
        rock_ramp.color_ramp.elements[1].color = (0.18, 0.22, 0.25, 1)
        rock_bump = rock_nodes.new("ShaderNodeBump")
        rock_bump.inputs["Strength"].default_value = 0.28
        rock_bump.inputs["Distance"].default_value = 0.18
        rock_links.new(rock_noise.outputs["Fac"], rock_ramp.inputs["Fac"])
        rock_links.new(rock_ramp.outputs["Color"], rock_bsdf.inputs["Base Color"])
        rock_links.new(rock_noise.outputs["Fac"], rock_bump.inputs["Height"])
        rock_links.new(rock_bump.outputs["Normal"], rock_bsdf.inputs["Normal"])

    ground = bpy.data.materials.new("Ground | layered volcanic soil")
    ground.diffuse_color = (.035,.055,.07,1)
    ground.use_nodes = True
    nodes, links = ground.node_tree.nodes, ground.node_tree.links
    bs = nodes.get("Principled BSDF")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.6
    noise.inputs["Detail"].default_value = 5
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .22
    bump.inputs["Distance"].default_value = .16
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    bpy.ops.mesh.primitive_plane_add(size=180, location=(0,0,-.12))
    floor = bpy.context.object
    floor.name = "Wide volcanic ground"
    floor.data.materials.append(ground)

    # A foreground basalt lookout rises with Pip for the eruption reveal.
    # This gives the guide a physical platform while the camera tilts to include the lava fountain.
    lookout = cone("Pip | rising basalt lookout", (-3.9,-12.5,-1.2), 2.8, 1.2, 2.4, mats["rock2"], 8)

    cone("The sleeping volcano | main mountain", (0,3.2,6.1), 8.7, .32, 12.2, mats["rock"], 96)
    curve_object("Crater | glowing broken rim", [(-1.6,2.4,11.25),(-.8,1.7,11.65),(.25,1.55,11.7),(1.35,2.2,11.38),(1.6,3.3,11.15),(.65,4.0,11.1),(-.8,4.05,11.2),(-1.6,2.4,11.25)], .22, mats["rock2"], True)
    curve_object("Lava stream | east ridge", [(0,2.0,11.3),(.9,1.5,9.3),(1.6,.9,7.1),(2.6,-.2,4.4),(3.5,-1.6,.06)], .22, mats["lava"])
    curve_object("Lava stream | west ridge", [(-.8,2.1,11.3),(-1.8,1.2,9.4),(-2.4,.2,7.1),(-3.6,-.9,4.3),(-4.0,-2.1,.06)], .17, mats["lava2"])

    sphere("Cutaway | obsidian chamber shell", (0,-6.15,3.05), (2.15,.42,1.52), mats["rock2"])
    sphere("Cutaway | molten magma chamber", (0,-6.62,3.05), (1.63,.23,1.08), mats["lava"])
    sphere("Cutaway | glowing magma core", (0,-6.83,3.05), (1.02,.12,.56), mats["lava2"])
    curve_object("Underground conduit | glowing path", [(0,-6.5,3.8),(.1,-6.7,5.4),(-.2,-6.6,7.4),(.1,-6.35,9.2),(0,-5.8,11.15)], .25, mats["lava"])
    for i in range(9):
        x = -1.7 + i*.42
        rock = sphere("Layered basalt strata", (x,-6.35,1.05+(i%3)*.12), (.25,.22,.16), mats["rock"], segments=20, rings=12)
        rock.rotation_euler[1] = (i%4)*.12

    for i in range(22):
        angle = i*2.399
        radius = 5.0 + (i%5)*.82
        size = .36 + (i%4)*.16
        o = sphere("Foreground basalt boulder", (math.cos(angle)*radius, -3.0+math.sin(angle)*radius*.45, size*.45), (size*1.2,size,size*.68), mats["rock2"] if i%3==0 else mats["rock"], segments=20, rings=12)
        o.rotation_euler[1] = math.sin(angle)*.4
    for i in range(7):
        x = -7 + i*2.15
        c = cone("Obsidian crystal", (x,-4.3,.82), .36, .02, 1.7+(i%3)*.55, mats["crystal"], 6)
        c.rotation_euler[1] = (i%2-.5)*.16

    for i in range(8):
        x = -1.0 + (i%4)*.65
        z = 2.6 + (i//4)*.62
        b = sphere("Gas bubble | expanding", (x,-6.98,z), (.15,.11,.16), mats["lava2"], segments=24, rings=16)
        key(b, 600+i*3, scale=(.10,.08,.12))
        key(b, 720+i*3, scale=(.23,.16,.26))
        key(b, 900+i*3, scale=(.42,.24,.45))
        key(b, 1080+i*3, scale=(.18,.11,.2))

    for i in range(12):
        base = (math.sin(i*2.4)*.65, 2.4, 11.5+i*.58)
        cloud = sphere("Ash plume | rolling cloud", base, (.5+i*.045,.52+i*.06,.62+i*.09), mats["smoke"], segments=24, rings=16)
        key(cloud, 1, scale=(.002,.002,.002), location=base)
        key(cloud, 1080, scale=(.002,.002,.002), location=base)
        key(cloud, 1240, scale=(.8+i*.06,.8+i*.07,.9+i*.1), location=(math.sin(i*2.4)*1.1,2.4,12+i*.64))
        key(cloud, 1440, scale=(1.1+i*.07,1.05+i*.08,1.25+i*.12), location=(math.sin(i*2.4)*1.8,2.5,13+i*.74))
        key(cloud, 1680, scale=(1.2+i*.07,1.1+i*.08,1.35+i*.12), location=(math.sin(i*2.4)*2.2,2.7,13.5+i*.78))

    # Lava fountains and airborne incandescent rock make the eruption a physical event.
    for i in range(3):
        offset = (i - 1) * 0.72
        jet = curve_object(
            "Eruption | molten fountain",
            [(offset,2.05,11.3),(offset+.12,1.95,12.7),(offset+.42,1.9,14.3),(offset+.78,1.75,15.1)],
            .13 + i*.025, mats["lava2"]
        )
        key(jet, 1, scale=(.001,.001,.001))
        key(jet, 1120, scale=(.001,.001,.001))
        key(jet, 1200, scale=(1,1,1))
        key(jet, 1320, scale=(1.25,1.15,1.10))
        key(jet, 1450, scale=(.65,.8,.9))
        key(jet, 1680, scale=(.02,.02,.02))
    for i in range(10):
        angle = i * 2.17
        start = (math.cos(angle)*.45, 1.9+math.sin(angle)*.35, 11.8)
        chunk = sphere("Eruption | flying molten rock", start, (.12,.12,.12), mats["lava2"], segments=16, rings=10)
        key(chunk, 1, location=start, scale=(.001,.001,.001))
        key(chunk, 1150, location=start, scale=(.001,.001,.001))
        key(chunk, 1240, location=(start[0]*1.7, start[1]-1.0, 15.0+(i%3)*.7), scale=(1,1,1))
        key(chunk, 1370, location=(start[0]*2.5, start[1]-2.0, 12.0+(i%2)*.5), scale=(.8,.8,.8))
        key(chunk, 1450, location=(start[0]*3.0, start[1]-3.0, 8.0), scale=(.001,.001,.001))

    for i in range(52):
        a = i*2.399
        x = math.cos(a)*(1.7+(i%5)*.45)
        y = -1.0 + math.sin(a)*2.1
        z = .6 + (i%11)*.72
        ember = sphere("Floating ember", (x,y,z), (.045,.045,.045), mats["lava2"], segments=10, rings=8)
        key(ember,1,location=(x,y,z))
        key(ember,840,location=(x+.5,y,z+1.2))
        key(ember,1680,location=(x+1.0,y,z+2.2))

    timing_path = os.path.join(OUT, "caption_timing.json")
    speech_cues = []
    if os.path.exists(timing_path):
        with open(timing_path, "r", encoding="utf-8") as timing_file:
            speech_cues = json.load(timing_file)
    if not speech_cues:
        raise RuntimeError("Speech-timed caption data is required before building Pip's facial animation.")
    pip_root = build_pip((mats["orange"],mats["cream"],mats["dark"],mats["teal"],mats["copper"],mats["glass"],mats["white"],mats["black"],mats["inner"]), speech_cues)
    # Pull Pip into the foreground for the conduit and eruption story beats.
    # The camera can still show the science environment, but Pip must remain a readable guide.
    for frame, location, scale in (
        (1, (-3.6, -7.2, 0.0), (1.0, 1.0, 1.0)),
        (670, (-3.6, -7.2, 0.0), (1.0, 1.0, 1.0)),
        (671, (-3.8, -11.5, 0.0), (1.32, 1.32, 1.32)),
        (910, (-3.8, -11.5, 0.0), (1.32, 1.32, 1.32)),
        (911, (-3.9, -12.5, 1.9), (1.55, 1.55, 1.55)),
        (1120, (-3.9, -12.5, 1.9), (1.55, 1.55, 1.55)),
        (1121, (-3.9, -12.5, 1.9), (1.55, 1.55, 1.55)),
        (1390, (-3.9, -12.5, 1.9), (1.55, 1.55, 1.55)),
        (1391, (-3.6, -7.2, 0.0), (1.0, 1.0, 1.0)),
        (1680, (-3.6, -7.2, 0.0), (1.0, 1.0, 1.0)),
    ):
        key(pip_root, frame, location=location, scale=scale)
    set_smooth_keys(pip_root)
    for frame, location in (
        (1, (-3.9,-12.5,-1.2)),
        (910, (-3.9,-12.5,-1.2)),
        (911, (-3.9,-12.5,0.7)),
        (1120, (-3.9,-12.5,0.7)),
        (1121, (-3.9,-12.5,0.7)),
        (1390, (-3.9,-12.5,0.7)),
        (1391, (-3.9,-12.5,-1.2)),
        (1680, (-3.9,-12.5,-1.2)),
    ):
        key(lookout, frame, location=location)
    set_smooth_keys(lookout)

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
    area("Key | warm sunset", (-8,-12,16), 1900, (1.0,.63,.38), 10, (0,0,4))
    area("Fill | cool sky", (8,-6,12), 1500, (.25,.48,1.0), 11, (0,0,5))
    area("Rim | volcanic glow", (0,7,13), 2600, (1.0,.22,.055), 8, (0,-2,5))
    point_data = bpy.data.lights.new("Magma bounce", "POINT")
    point_data.energy = 950
    point_data.color = (1.0,.12,.012)
    point_data.shadow_soft_size = 3.0
    point_obj = bpy.data.objects.new("Magma bounce", point_data)
    bpy.context.collection.objects.link(point_obj)
    point_obj.location = (0,-3.7,3.3)

    cam_data = bpy.data.cameras.new("Pip cinematic vertical camera")
    cam = bpy.data.objects.new("Pip cinematic vertical camera", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = 38
    cam.data.sensor_fit = "VERTICAL"
    shots = [
        # Opening close-up: establish Pip's face and expression.
        (1, (-3.6,-15,4.1), (-3.6,-6.5,2.4)),
        (45, (-3,-22,5.8), (-2,0,5.2)),
        (190, (-3,-22,5.8), (-2,0,5.2)),
        # Reveal the front-facing cutaway.
        (191, (-4,-22,7.0), (-1.5,-6.0,3.2)),
        (430, (-4,-20,7.0), (-1.5,-6.0,3.2)),
        # Medium story shots: shift the target toward Pip so the full fox stays inside frame.
        (431, (-4,-20,7.0), (-3.0,-6.0,3.2)),
        (670, (-4,-20,7.0), (-3.0,-6.0,4.2)),
        # Follow the conduit upward without cutting Pip's feet.
        (671, (-6.0,-21.0,8.5), (-2.5,-2.0,-1.25)),
        (910, (-6.0,-21.0,8.5), (-2.5,-2.0,-1.25)),
        # Eruption shots: volcano dominates, but Pip remains a complete foreground guide.
        (911, (-6.5,-25.0,8.5), (-2.5,-0.5,4.5)),
        (1120, (-6.5,-25.0,8.5), (-2.5,-0.5,4.5)),
        (1121, (-6.5,-25.0,8.0), (-2.5,0.5,4.5)),
        (1390, (-6.5,-25.0,8.0), (-2.5,0.5,4.5)),
        # Return to a face-readable Pip hero shot for the closing question.
        (1391, (-3.6,-18,4.4), (-3.6,-5.7,2.4)),
        (1680, (-7.0,-17.0,4.4), (-3.6,-5.7,2.4)),
    ]
    for frame, loc, target in shots:
        cam.location = loc
        cam.rotation_euler = (Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler()
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)
    set_smooth_keys(cam)
    # Keep the eruption fountain visible while using the closer foreground Pip to retain character readability.
    for frame, lens in (
        (1, 38), (910, 38), (911, 38), (1120, 38),
        (1121, 24.5), (1390, 24.5), (1391, 38), (1680, 38)
    ):
        cam.data.lens = lens
        cam.data.keyframe_insert(data_path="lens", frame=frame)

    # Fail the build if Pip's face or the key eruption landmark is outside the portrait frame.
    pip_face = bpy.data.objects.get("Pip | fox head")
    if pip_face is None:
        raise RuntimeError("Pip face mesh is missing; framing validation cannot run.")
    framing = {}
    full_body_frames = {500, 900, 1200}
    for frame in (1, 45, 500, 900, 1200, 1680):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        face_point = world_to_camera_view(scene, cam, pip_face.matrix_world.translation)
        projected = []
        stack = [pip_root]
        while stack:
            parent = stack.pop()
            stack.extend(list(parent.children))
            if parent.type != "MESH":
                continue
            for corner in parent.bound_box:
                world_corner = parent.matrix_world @ Vector(corner)
                p = world_to_camera_view(scene, cam, world_corner)
                if p.z > 0:
                    projected.append((float(p.x), float(p.y)))
        if not projected:
            raise RuntimeError(f"No visible Pip mesh bounds at frame {frame}.")
        bounds = {
            "left": min(p[0] for p in projected),
            "right": max(p[0] for p in projected),
            "bottom": min(p[1] for p in projected),
            "top": max(p[1] for p in projected),
        }
        framing[str(frame)] = {
            "face": [round(float(face_point.x), 3), round(float(face_point.y), 3)],
            "body": {key: round(value, 3) for key, value in bounds.items()},
        }
        if face_point.z <= 0 or not (0.04 <= face_point.x <= 0.96 and 0.10 <= face_point.y <= 0.93):
            raise RuntimeError(
                f"Pip's face lacks portrait safe margin at frame {frame}: "
                f"x={face_point.x:.3f}, y={face_point.y:.3f}, depth={face_point.z:.3f}"
            )
        if frame in full_body_frames:
            height_ratio = bounds["top"] - bounds["bottom"]
            minimum_height = 0.30 if frame == 1200 else (0.32 if frame == 900 else 0.22)
            if not (
                bounds["left"] >= 0.025 and bounds["right"] <= 0.975
                and bounds["bottom"] >= 0.035 and bounds["top"] <= 0.965
                and height_ratio >= minimum_height
            ):
                raise RuntimeError(
                    f"Pip's full body is clipped or too small at frame {frame}: "
                    f"bounds={bounds}, height={height_ratio:.3f}, minimum={minimum_height:.3f}"
                )
        if frame == 1200:
            eruption_point = world_to_camera_view(scene, cam, Vector((0.0, 2.0, 15.1)))
            framing[str(frame)]["eruption"] = [
                round(float(eruption_point.x), 3),
                round(float(eruption_point.y), 3),
                round(float(eruption_point.z), 3),
            ]
            if eruption_point.z <= 0 or not (
                0.04 <= eruption_point.x <= 0.96 and 0.06 <= eruption_point.y <= 0.96
            ):
                raise RuntimeError(
                    "The active lava fountain is outside the eruption shot: "
                    f"x={eruption_point.x:.3f}, y={eruption_point.y:.3f}, depth={eruption_point.z:.3f}"
                )
    print("PIP_AND_ERUPTION_FRAMING", json.dumps(framing))
    scene.frame_set(1)

    scene["brainlattice_topic"] = TOPIC
    scene["brainlattice_character"] = "Pip orange fox / copper aviator goggles / teal backpack"
    scene["brainlattice_duration_seconds"] = DURATION

    if test_cpu:
        # Explicit CI-only scene validation. Production never enters this path.
        selected_backend = "CPU_TEST"
        scene.cycles.device = "CPU"
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.samples = 4
        scene.render.resolution_percentage = 50
    else:
        cycles_prefs = bpy.context.preferences.addons["cycles"].preferences
        selected_backend = None
        for backend in ("OPTIX", "CUDA"):
            try:
                cycles_prefs.compute_device_type = backend
                cycles_prefs.get_devices()
                usable = [device for device in cycles_prefs.devices if device.type == backend]
                if usable:
                    for device in cycles_prefs.devices:
                        device.use = (device.type == backend)
                    selected_backend = backend
                    break
            except Exception:
                continue
        if not selected_backend:
            raise RuntimeError("No supported NVIDIA OptiX/CUDA device found. Enable a free Colab GPU runtime; CPU fallback is intentionally disabled.")
        scene.cycles.device = "GPU"
        # Enable OptiX denoising only when this Blender build exposes that enum.
        denoiser_modes = scene.cycles.bl_rna.properties["denoiser"].enum_items.keys()
        if selected_backend == "OPTIX" and "OPTIX" in denoiser_modes:
            scene.cycles.denoiser = "OPTIX"
    bpy.ops.wm.save_userpref()
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print("BLENDER_RENDER_BACKEND", selected_backend)
    print("BLENDER_TEST_CPU", test_cpu)
    print("BLENDER_SCENE_READY", BLEND_PATH)
    return scene


if __name__ == "__main__":
    build_scene()
