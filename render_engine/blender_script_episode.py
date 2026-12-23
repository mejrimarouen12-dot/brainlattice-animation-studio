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

def animate_visibility(obj, start, end):
    """Use stepped render-visibility keys to isolate each scene's 3D assets."""
    obj.hide_render = True
    obj.keyframe_insert(data_path="hide_render", frame=1)
    if start > 1:
        obj.keyframe_insert(data_path="hide_render", frame=start - 1)
    obj.hide_render = False
    obj.keyframe_insert(data_path="hide_render", frame=start)
    obj.keyframe_insert(data_path="hide_render", frame=end)
    if end < TOTAL_FRAMES:
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=end + 1)
    if obj.animation_data and obj.animation_data.action:
        for curve in obj.animation_data.action.fcurves:
            if curve.data_path == "hide_render":
                for point in curve.keyframe_points:
                    point.interpolation = "CONSTANT"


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
    # Dark turquoise water shelf and readable schools of animated fish.
    orb("Ocean | deep water shelf",(0.2,4.15,1.0),(3.45,.62,.28),m["blue"],group,48,20)
    for wave_index in range(4):
        y=3.60+wave_index*.30
        points=[]
        for step in range(40):
            x=-3.0+step*(6.0/39)
            z=1.25+math.sin(step*.45+wave_index*.7)*.075
            points.append((x,y,z))
        line("Ocean | moving surface ripple",points,.025,m["cyan"],group)
    for index,(x,z,color) in enumerate([(-1.55,3.0,m["yellow"]),(.15,4.0,m["pink"]),(1.65,3.35,m["cyan"])]):
        body=orb("Ocean | fish streamlined body",(x,3.25,z),(.62,.22,.27),color,group,32,20)
        tail=spike("Ocean | fish tail fin",(x-.70,3.25,z),.30,.015,.58,color,group,3)
        tail.rotation_euler[1]=math.pi/2
        dorsal=spike("Ocean | dorsal fin",(x,3.28,z+.26),.16,.015,.42,m["yellow"] if index%2 else m["pink"],group,3)
        dorsal.rotation_euler[0]=math.radians(90)
        orb("Ocean | fish eye",(x+.34,3.00,z+.055),(.075,.055,.085),m["white"],group,16,10)
        orb("Ocean | fish pupil",(x+.36,2.948,z+.055),(.036,.025,.045),m["black"],group,12,8)
        rig.key(body,241,location=(x,3.25,z))
        rig.key(body,480,location=(x+.55,3.25,z+.18))
        rig.key(tail,241,rotation=(0,0,-.18))
        rig.key(tail,480,rotation=(0,0,.22))
    # Coral stalks and branches make the underwater setting immediately identifiable.
    for index,x in enumerate((-2.2,-.85,1.0,2.25)):
        base_z=1.32
        coral_mat=m["pink"] if index%2 else m["yellow"]
        line("Ocean | branching coral trunk",
             [(x,4.22,base_z),(x+.04,4.18,1.9),(x-.10,4.15,2.35)],
             .085,coral_mat,group)
        line("Ocean | coral left branch",
             [(x+.01,4.18,1.85),(x-.28,4.15,2.12),(x-.42,4.12,2.45)],
             .06,coral_mat,group)
        line("Ocean | coral right branch",
             [(x-.02,4.18,1.92),(x+.27,4.15,2.18),(x+.42,4.12,2.43)],
             .06,coral_mat,group)
    for index in range(8):
        x=-1.8+(index%4)*1.05
        z=2.2+(index//4)*.72
        bubble=orb("Ocean | small air bubble",(x,2.72,z),(.035,.035,.035),m["whiteGlow"],group,12,8)
        rig.key(bubble,241,location=(x,2.72,z))
        rig.key(bubble,480,location=(x+.08,2.72,z+.42))

def build_forest(group, m):
    # Seven distinct forest story stages: seed, rain, roots, sprout, leaves,
    # mature tree and wildlife. Each is real geometry with its own animation.
    # The fox stays in the foreground while the upper half tells the beat.
    stage = int(os.environ.get("BL_SCENE_INDEX", "0"))
    stage = max(0, min(6, stage))
    soil = rig.material("Forest | rich layered earth", (.16,.075,.035), .94)
    soil_top = rig.material("Forest | soft moss ground", (.12,.28,.075), .9)
    bark = m["brown"]
    if stage == 0:  # A seed waits in dark soil.
        orb("Seed | soil mound", (0,4.0,1.55), (2.9,.72,.60), soil, group, 48, 24)
        orb("Seed | green moss top", (0,3.86,1.90), (2.8,.66,.20), soil_top, group, 48, 20)
        seed = orb("Seed | warm golden seed", (-.1,3.05,2.18), (.40,.25,.56), m["yellow"], group)
        seam = line("Seed | central seam", [(-.1,2.79,1.92),(-.08,2.78,2.18),(-.1,2.80,2.42)], .025, bark, group)
        rig.key(seed,241,rotation=(0,0,-.12)); rig.key(seed,480,rotation=(0,0,.12))
        for i in range(12):
            pebble=orb("Seed | soil pebble",(-2.2+i*.4,3.0+(i%3)*.15,2.0),(.09,.07,.06),bark,group,12,8)
            rig.key(pebble,241,location=pebble.location.copy()); rig.key(pebble,480,location=(pebble.location.x+.06,pebble.location.y,pebble.location.z+.04))
    elif stage == 1:  # Rain wakes the seed.
        orb("Rain | soft earth bed",(0,4.1,1.45),(3.1,.7,.48),soil,group,48,24)
        orb("Rain | moss carpet",(0,3.95,1.78),(3.0,.68,.18),soil_top,group,48,20)
        seed=orb("Rain | opening seed",(-.1,3.05,2.08),(.42,.24,.45),m["yellow"],group)
        for i in range(18):
            x=-2.2+(i%6)*.85; z=2.8+(i//6)*.52
            drop=orb("Rain | falling water drop",(x,3.15,z),(.045,.045,.16),m["cyan"],group,12,8)
            rig.key(drop,241,location=(x,3.15,z+.65)); rig.key(drop,480,location=(x-.15,3.15,z-.25))
        for i in range(7):
            ripple=line("Rain | water ripple",[(-.6+i*.2,2.95,1.98),(-.5+i*.2,2.94,2.01),(-.4+i*.2,2.95,1.98)],.018,m["whiteGlow"],group)
            rig.key(ripple,241,scale=(.3,.3,.3)); rig.key(ripple,480,scale=(1.5,1.5,1.5))
    elif stage == 2:  # Roots spread through a soil cutaway.
        orb("Roots | soil cross section",(0,4.2,1.3),(3.2,.72,.62),soil,group,48,24)
        orb("Roots | grassy surface",(0,3.95,1.72),(3.1,.66,.15),soil_top,group,48,20)
        line("Roots | main taproot",[(-.05,3.0,2.2),(-.05,3.0,1.65),(-.12,3.0,1.2),(-.35,3.0,.88)],.11,m["cream"],group)
        for i,side in enumerate((-1,1)):
            line("Roots | branching root "+str(i),[(-.1,3.02,1.65),(.35*side,3.0,1.42),(.85*side,3.0,1.12),(1.25*side,3.0,.96)],.065,m["cream"],group)
            for j in range(3):
                x=side*(.38+j*.25)
                line("Roots | fine rootlet "+str(i)+" "+str(j),[(x,3.01,1.35-j*.06),(x+side*.2,3.0,1.12-j*.06)],.022,m["yellow"],group)
        for i in range(8):
            nutrient=orb("Roots | glowing water mineral",( -1.8+(i%4)*1.15,2.8,.85+(i//4)*.45),(.055,.055,.055),m["cyan"],group,12,8)
            rig.key(nutrient,241,location=nutrient.location.copy()); rig.key(nutrient,480,location=(nutrient.location.x+.25,2.8,nutrient.location.z+.38))
    elif stage == 3:  # A green shoot breaks into sunlight.
        orb("Sprout | soil mound",(0,4.1,1.45),(3.0,.7,.45),soil,group,48,24)
        orb("Sprout | moss surface",(0,3.95,1.76),(2.95,.66,.15),soil_top,group,48,20)
        line("Sprout | curved stem",[(-.1,3.2,1.8),(-.08,3.15,2.4),(.02,3.12,2.95),(.25,3.1,3.35)],.095,m["green"],group)
        for side in (-1,1):
            leaf=orb("Sprout | first bright leaf",(.25+side*.38,3.08,3.05),(.42,.10,.20),m["leaf"],group)
            leaf.rotation_euler[1]=side*.42
            rig.key(leaf,241,rotation=(0,side*.12,side*.18)); rig.key(leaf,480,rotation=(0,side*.42,side*.36))
        sun=orb("Sprout | sunrise",(1.8,5.0,6.4),(.55,.25,.55),m["yellow"],group)
        for i in range(7):
            ray=line("Sprout | golden sun ray",[(1.8,4.9,6.4),(1.2+i*.2,4.6,4.5)],.025,m["yellow"],group)
            rig.key(ray,241,scale=(.7,.7,.7)); rig.key(ray,480,scale=(1.15,1.15,1.15))
    elif stage == 4:  # Leaves collect light and exchange gases.
        for i in range(3):
            x=-1.45+i*1.45
            stem=line("Leaves | branching stem",[(x,4.4,2.0),(x,4.35,3.6),(x+.18,4.3,4.55)],.09,bark,group)
            for side in (-1,1):
                leaf=orb("Leaves | broad sunlit leaf",(x+side*.48,4.1,3.2+(.25 if side>0 else 0)),(.48,.10,.25),m["leaf"] if i%2 else m["green"],group)
                leaf.rotation_euler[1]=side*.35
                rig.key(leaf,241,rotation=(0,side*.15,0)); rig.key(leaf,480,rotation=(0,side*.55,.12))
        sun=orb("Leaves | bright sunlight",(1.8,5.0,6.35),(.52,.24,.52),m["yellow"],group)
        for i in range(14):
            particle=orb("Leaves | photosynthesis particle",(-2.0+(i%7)*.65,2.85,2.4+(i//7)*.8),(.07,.07,.07),m["whiteGlow"],group,12,8)
            rig.key(particle,241,location=particle.location.copy()); rig.key(particle,480,location=(particle.location.x+.2,particle.location.y,particle.location.z+.35))
    elif stage == 5:  # A mature tree grows a crown and sturdy trunk.
        for i,x in enumerate((-1.45,0,1.45)):
            spike("Mature tree | textured trunk",(x,4.5,4.25),.22,.09,4.2,bark,group,24)
            for side in (-1,1):
                line("Mature tree | broad branch",[(x,4.25,3.8),(x+side*.35,4.15,4.5),(x+side*.62,4.05,5.0)],.085,bark,group)
            for j in range(9):
                angle=j*math.tau/9
                pos=(x+math.cos(angle)*.42,4.05+math.sin(angle)*.12,6.15+math.sin(angle*2)*.2)
                orb("Mature tree | detailed foliage cluster",pos,(.34,.30,.38),m["green"] if j%2 else m["leaf"],group,20,12)
        for i in range(12):
            leaf=orb("Mature tree | falling leaf",(-1.8+(i%6)*.7,2.8,3.3+(i//6)*1.0),(.07,.035,.12),m["leaf"],group,12,8)
            rig.key(leaf,241,location=leaf.location.copy()); rig.key(leaf,480,location=(leaf.location.x+.35,leaf.location.y,leaf.location.z-.6))
    else:  # Birds, flowers and insects complete a living forest.
        for i,x in enumerate((-1.55,0,1.55)):
            spike("Wildlife | tree trunk",(x,4.5,4.15),.19,.08,4.0,bark,group,20)
            for j in range(7):
                angle=j*math.tau/7
                orb("Wildlife | leafy crown",(x+math.cos(angle)*.43,4.1,6.0+math.sin(angle)*.18),(.32,.28,.34),m["green"] if j%2 else m["leaf"],group,18,10)
        for i in range(5):
            x=-1.8+i*.85
            orb("Wildlife | flower centre",(x,2.8,.58),(.13,.10,.13),m["yellow"],group,16,10)
            for j in range(5):
                a=j*math.tau/5
                orb("Wildlife | flower petal",(x+math.cos(a)*.17,2.78,.60+math.sin(a)*.12),(.11,.07,.09),m["pink"],group,12,8)
        for i in range(4):
            x=-1.5+i*.9
            butterfly=orb("Wildlife | bright butterfly",(x,2.9,3.7+(i%2)*.7),(.16,.07,.11),m["yellow"],group,16,10)
            for side in (-1,1):
                wing=orb("Wildlife | butterfly wing",(x+side*.18,2.92,3.8+(i%2)*.7),(.16,.05,.20),m["pink"],group,16,10)
                rig.key(wing,241,rotation=(0,side*.3,-.15)); rig.key(wing,480,rotation=(0,side*.6,.15))
            rig.key(butterfly,241,location=butterfly.location.copy()); rig.key(butterfly,480,location=(x+.25,2.9,4.1+(i%2)*.7))

    # Three visible trunk-and-crown silhouettes with enough negative space to read as trees.
    for i, x in enumerate((-1.55, 0.0, 1.55)):
        trunk_bottom = 2.15 + (i % 2) * .10
        trunk_top = 6.35 + (i % 2) * .10
        trunk_center = (trunk_bottom + trunk_top) / 2
        trunk_height = trunk_top - trunk_bottom
        spike("Forest | clearly visible tree trunk", (x, 4.5, trunk_center),
              .19, .085, trunk_height, m["brown"], group, 20)
        # Branches angle outward below the crown so the trunk remains visible.
        line("Forest | left spreading branch",
             [(x,4.32,4.4),(x-.30,4.25,4.85),(x-.58,4.18,5.35)],
             .075, m["brown"], group)
        line("Forest | right spreading branch",
             [(x,4.34,4.55),(x+.31,4.25,4.98),(x+.58,4.18,5.35)],
             .075, m["brown"], group)
        crown_mat = m["green"] if i % 2 else m["leaf"]
        orb("Forest | upper leafy crown", (x,4.12,6.55), (.49,.38,.57), crown_mat, group)
        orb("Forest | left crown lobe", (x-.34,4.17,6.26), (.36,.32,.40), m["leaf"], group)
        orb("Forest | right crown lobe", (x+.34,4.17,6.28), (.36,.32,.40), m["green"], group)
        orb("Forest | sunlit crown tip", (x+.08,3.98,6.88), (.25,.23,.28), m["leaf"], group)
        for j in range(3):
            leaf = orb("Forest | moving leaf cluster",
                       (x-.22+j*.22,3.82,5.95+(j%2)*.28),
                       (.095,.035,.16), m["leaf"], group, 16, 10)
            rig.key(leaf,241,rotation=(0,0,-.18))
            rig.key(leaf,480,rotation=(0,0,.22))
    # Small ferns, grass and flowers at the roots establish scale.
    for x, y, z in [(-1.9,3.2,.65),(0.0,3.0,.62),(1.85,3.3,.68)]:
        orb("Forest | low fern base",(x,y,z),(.32,.22,.20),m["green"],group)
        for side in (-1,1):
            spike("Forest | fern frond",(x+side*.20,y-.04,z+.25),
                  .075,.008,.55,m["leaf"],group,8)
    for i in range(5):
        x=-1.65+i*.82
        orb("Forest | tiny woodland flower",(x,2.65,.48),(.11,.08,.11),
            m["yellow"] if i%2 else m["pink"],group,16,10)

def build_weather(group, m):
    # A single layered storm cloud with irregular puffs; the sun is separated to one side.
    cloud_center = (0.15,4.65,6.10)
    orb("Weather | broad cloud base", cloud_center, (1.05,.38,.34), m["cloud"], group)
    for name, offset, scale in (
        ("left puff",(-.78,0,.12),(.46,.35,.42)),
        ("middle puff",(-.25,-.02,.38),(.54,.38,.52)),
        ("high puff",(.38,-.01,.49),(.48,.35,.48)),
        ("right puff",(.83,0,.13),(.43,.33,.39)),
        ("lower front puff",(.12,-.18,-.14),(.63,.26,.29)),
    ):
        orb("Weather | sculpted cloud " + name,
            (cloud_center[0]+offset[0],cloud_center[1]+offset[1],cloud_center[2]+offset[2]),
            scale,m["cloud"],group)
    sun = orb("Weather | golden sun",(2.45,5.05,6.72),(.48,.22,.48),m["yellow"],group)
    sun.rotation_euler[1] = .12
    for index in range(14):
        x=-1.55+(index%4)*.82
        z=1.55+(index//4)*.72
        drop=orb("Weather | individual falling raindrop",(x,3.05,z),
                 (.032,.035,.15),m["cyan"],group,16,10)
        rig.key(drop,241,location=(x,3.05,z))
        rig.key(drop,480,location=(x-.13,3.05,z-.62))
    line("Weather | stylized lightning bolt",
         [(.82,3.55,5.6),(.55,3.55,4.95),(.84,3.55,4.6),(.42,3.55,3.7)],
         .05,m["yellow"],group)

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
    # Friendly owl with duplicate front/back facial details so its expression stays readable in portrait shots.
    body=orb("Animal | owl rounded body",(1.0,4.35,3.45),(.70,.52,.88),m["purple"],group)
    orb("Animal | owl cream breast",(1.0,3.89,3.40),(.48,.18,.61),m["cream"],group)
    head=orb("Animal | owl head",(1.0,4.02,4.62),(.64,.49,.58),m["purple"],group)
    for side in (-1,1):
        spike("Animal | feather ear tuft",(1.0+side*.39,4.05,5.02),
              .19,.02,.52,m["purple"],group,20)
        face_plane=4.02+side*.60
        surround_y=4.02+side*.49
        white_y=4.02+side*.64
        pupil_y=4.02+side*.75
        glint_y=4.02+side*.80
        for eye_side in (-1,1):
            eye_x=1.0+eye_side*.245
            orb("Animal | owl eye surround",(eye_x,surround_y,4.70),
                (.245,.10,.275),m["cream"],group)
            orb("Animal | owl eye white",(eye_x,white_y,4.70),
                (.19,.085,.205),m["white"],group)
            orb("Animal | owl pupil",(eye_x,pupil_y,4.69),
                (.105,.06,.14),m["black"],group,20,12)
            orb("Animal | owl eye catchlight",(eye_x-.035,glint_y,4.76),
                (.045,.028,.05),m["whiteGlow"],group,12,8)
        beak=spike("Animal | owl golden beak",(1.0,4.02+side*.72,4.30),
                   .13,.012,.25,m["yellow"],group,24)
        beak.rotation_euler[0]=math.radians(-90*side)
    wings=[]
    for side in (-1,1):
        wing=orb("Animal | owl wing",(1.0+side*.66,4.18,3.70),
                 (.28,.22,.62),m["teal"],group)
        wing.rotation_euler[1]=side*.25
        wings.append(wing)
        orb("Animal | wing feather",(1.0+side*.66,3.96,3.58),
            (.12,.07,.35),m["cyan"],group,16,10)
        for toe in range(3):
            line("Animal | owl toe",
                 [(1.0+side*.25+toe*.07,3.77,2.70),
                  (1.0+side*.25+toe*.07,3.67,2.55),
                  (1.0+side*.25+toe*.07+side*.08,3.60,2.52)],
                 .04,m["yellow"],group)
    line("Animal | tree perch",
         [(-.25,4.72,2.72),(.35,4.72,2.65),(1.05,4.72,2.72),(1.75,4.72,2.64),(2.25,4.72,2.72)],
         .12,m["brown"],group)
    for x in (-.65,2.55):
        spike("Animal | habitat fern",(x,4.05,2.45),.30,.015,1.30,m["green"],group,9)
    for wing in wings:
        rig.key(wing,241,rotation=(0,0,-.14))
        rig.key(wing,480,rotation=(0,0,.18))
    rig.key(body,241,location=body.location.copy())
    rig.key(body,480,location=(1.03,4.35,3.56))
    rig.key(head,241,rotation=(0,0,-.08))
    rig.key(head,480,rotation=(0,0,.10))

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

    # A lit-looking vertical cyclorama replaces the empty black horizon and
    # gives every topic scene a consistent cinematic story-world backdrop.
    backdrop_mat = bpy.data.materials.new("Story stage | blue-hour gradient cyclorama")
    backdrop_mat.use_nodes = True
    nodes = backdrop_mat.node_tree.nodes
    links = backdrop_mat.node_tree.links
    nodes.clear()
    tex = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (.008, .025, .055, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (.10, .30, .42, 1)
    mid = ramp.color_ramp.elements.new(.48)
    mid.color = (.025, .105, .19, 1)
    upper = ramp.color_ramp.elements.new(.82)
    upper.color = (.10, .20, .29, 1)
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Strength"].default_value = .8
    output = nodes.new("ShaderNodeOutputMaterial")
    links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs["Emission"], output.inputs["Surface"])
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 8.0, 4.2),
                                     rotation=(math.radians(90), 0, 0))
    backdrop = bpy.context.object
    backdrop.name = "Story stage | blue-hour gradient backdrop"
    backdrop.data.materials.append(backdrop_mat)

    # Each beat gets its own animated environment group and visible set props.
    groups = []
    group_objects = []
    for index, beat in enumerate(plan["scenes"]):
        environment = beat.get("environment", "science")
        builder = BUILDERS.get(environment, build_science)
        group = make_group(f"STORY BEAT {index + 1} | {environment}")
        start = int(float(beat["start"]) * FPS) + 1
        end = min(TOTAL_FRAMES, int(float(beat["end"]) * FPS))
        objects_before = set(bpy.data.objects)
        if environment == "forest":
            os.environ["BL_SCENE_INDEX"] = str(index)
            builder(group, m)
        else:
            builder(group, m)
        beat_objects = set(bpy.data.objects) - objects_before
        unparented = [obj.name for obj in beat_objects if obj.parent != group]
        if unparented:
            raise RuntimeError(
                f"Scene {index + 1} contains objects outside its visibility group: {unparented[:8]}"
            )
        for obj in beat_objects:
            remap_beat_animation(obj, start, end)
            animate_visibility(obj, start, end)
        group.location = (-3.2, -2.0, 0.0)
        group.scale = (0.70, 0.70, 0.70)
        animate_scale(group, start, end)
        groups.append(group)
        group_objects.append(beat_objects)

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

    # Regression gate: exactly one set of renderable 3D props is active at every story midpoint.
    for expected_index, group in enumerate(groups):
        beat = plan["scenes"][expected_index]
        midpoint = int(((float(beat["start"]) + float(beat["end"])) / 2) * FPS) + 1
        scene.frame_set(midpoint)
        bpy.context.view_layer.update()
        active_groups = []
        for candidate_index, objects in enumerate(group_objects):
            visible_objects = [obj for obj in objects if not obj.hide_render]
            if visible_objects:
                active_groups.append(candidate_index + 1)
        if active_groups != [expected_index + 1]:
            raise RuntimeError(
                f"3D environment overlap at frame {midpoint}: visible groups {active_groups}; "
                f"expected only scene {expected_index + 1}."
            )
        expected_objects = group_objects[expected_index]
        hidden_expected = [obj.name for obj in expected_objects if obj.hide_render]
        if hidden_expected:
            raise RuntimeError(
                f"Scene {expected_index + 1} has props hidden at its midpoint: {hidden_expected[:8]}"
            )
        print("SCENE_GROUP_VISIBILITY", midpoint, active_groups, "visible_objects", len(expected_objects))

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
        scene.render.resolution_percentage = 50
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
