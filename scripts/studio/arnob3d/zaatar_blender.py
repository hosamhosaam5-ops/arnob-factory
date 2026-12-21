"""ARNOB 3D Proof 1: procedural Zaatar (cat) in Blender, headless.

Builds the character exactly from docs/studio/CHARACTERS.md (sage body
#7FA99B, cream muzzle/belly #F3E5C3, pink inner ears #F2A7A7, nose
#D96C75, darker green stripes/leaf spot #4E7A67, yellow dotted scarf
#E9B44C, folded right ear tip, leaf spot on the forehead), a simple
armature, face shape keys (visemes A/E/O/U/MBP, blink, brows), scripted
camera shots from JSON, warm 3-point lighting and a Cycles render.

Run: blender -b --factory-startup -noaudio --python zaatar_blender.py -- \
  --cues cues.json --mode viseme --shots shots.json --out frames_dir
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

FPS = 12
DURATION = 5.0
FRAMES = int(FPS * DURATION)


def hex_rgb(value: str) -> tuple[float, float, float, float]:
    value = value.lstrip("#")
    parts = [int(value[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return (*linear, 1.0)


def material(name: str, color: str, roughness: float = 0.85, fur: bool = False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = hex_rgb(color)
    bsdf.inputs["Roughness"].default_value = roughness
    for key in ("Sheen Weight", "Sheen"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = 0.35
            break
    if fur:
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 90.0
        noise.inputs["Detail"].default_value = 2.0
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.12
        bump.inputs["Distance"].default_value = 0.02
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


MATS: dict[str, object] = {}


def mat(name: str, color: str, roughness: float = 0.85, fur: bool = False):
    if name not in MATS:
        MATS[name] = material(name, color, roughness, fur)
    return MATS[name]


def smooth(obj) -> None:
    for polygon in obj.data.polygons:
        polygon.use_smooth = True


def ellipsoid(name, location, scale, material_name, color, bone=None, fur=False, segments=32):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=max(8, segments // 2), location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat(material_name, color, fur=fur))
    smooth(obj)
    if bone:
        bind(obj, bone)
    return obj


def cone(name, location, radius, depth, material_name, color, bone=None, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(
        vertices=24, radius1=radius, radius2=0.02, depth=depth, location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = rotation
    obj.data.materials.append(mat(material_name, color, fur=True))
    smooth(obj)
    if bone:
        bind(obj, bone)
    return obj


def box(name, location, scale, material_name, color, bone=None, rotation=(0, 0, 0), bevel=0.02):
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rotation
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        modifier = obj.modifiers.new("soft", "BEVEL")
        modifier.width = bevel
        modifier.segments = 2
    obj.data.materials.append(mat(material_name, color))
    if bone:
        bind(obj, bone)
    return obj


ARMATURE = None


def bind(obj, bone_name: str) -> None:
    group = obj.vertex_groups.new(name=bone_name)
    group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    modifier = obj.modifiers.new("rig", "ARMATURE")
    modifier.object = ARMATURE


def build_armature():
    global ARMATURE
    bpy.ops.object.armature_add(location=(0, 0, 0))
    ARMATURE = bpy.context.object
    ARMATURE.name = "ZaatarRig"
    bpy.ops.object.mode_set(mode="EDIT")
    bones = ARMATURE.data.edit_bones
    root = bones[0]
    root.name = "root"
    root.head = (0, 0, 0.05)
    root.tail = (0, 0, 0.45)

    def add(name, head, tail, parent):
        bone = bones.new(name)
        bone.head = head
        bone.tail = tail
        bone.parent = bones[parent]
        bone.use_connect = False
        return bone

    add("spine", (0, 0, 0.45), (0, 0, 1.15), "root")
    add("head", (0, 0, 1.25), (0, 0, 1.95), "spine")
    add("jaw", (0, -0.05, 1.55), (0, -0.42, 1.42), "head")
    add("ear.R", (-0.34, 0, 2.05), (-0.48, 0, 2.52), "head")
    add("ear.L", (0.34, 0, 2.05), (0.48, 0, 2.52), "head")
    add("arm.R", (-0.52, 0, 1.12), (-0.86, -0.08, 0.72), "spine")
    add("arm.L", (0.52, 0, 1.12), (0.86, -0.08, 0.72), "spine")
    add("leg.R", (-0.28, 0, 0.42), (-0.34, -0.1, 0.08), "root")
    add("leg.L", (0.28, 0, 0.42), (0.34, -0.1, 0.08), "root")
    add("tail.1", (0, 0.42, 0.55), (0.28, 0.78, 0.62), "root")
    add("tail.2", (0.28, 0.78, 0.62), (0.62, 0.88, 0.95), "tail.1")
    add("tail.3", (0.62, 0.88, 0.95), (0.78, 0.82, 1.38), "tail.2")
    bpy.ops.object.mode_set(mode="POSE")
    for pose_bone in ARMATURE.pose.bones:
        pose_bone.rotation_mode = "XYZ"
    bpy.ops.object.mode_set(mode="OBJECT")
    return ARMATURE


def head_shape_keys(head) -> None:
    """Face shape keys on the head mesh (local unit-sphere coordinates)."""
    head.shape_key_add(name="Basis")
    definitions = {}
    for name in ("A", "E", "O", "U", "MBP", "blink", "brows"):
        definitions[name] = head.shape_key_add(name=name)
    for index, vertex in enumerate(head.data.vertices):
        x, y, z = vertex.co
        front = max(0.0, (-y - 0.35) / 0.65)
        mouth = front * max(0.0, 1.0 - abs(z + 0.48) / 0.34) * max(0.0, 1.0 - abs(x) / 0.55)
        eye = front * max(0.0, 1.0 - abs(z - 0.22) / 0.3) * max(0.0, 1.0 - abs(abs(x) - 0.38) / 0.34)
        brow = front * max(0.0, 1.0 - abs(z - 0.58) / 0.22) * max(0.0, 1.0 - abs(abs(x) - 0.38) / 0.36)
        edits = {
            "A": (x, y - 0.05 * mouth, z - 0.2 * mouth),
            "E": (x * (1.0 + 0.28 * mouth), y - 0.03 * mouth, z - 0.05 * mouth),
            "O": (x * (1.0 - 0.42 * mouth), y - 0.1 * mouth, z - 0.08 * mouth),
            "U": (x * (1.0 - 0.58 * mouth), y - 0.16 * mouth, z - 0.03 * mouth),
            "MBP": (x, y - 0.02 * mouth, z + (-0.48 - z) * 0.55 * mouth),
            "blink": (x, y, z - 0.24 * eye),
            "brows": (x, y - 0.03 * brow, z + 0.12 * brow),
        }
        for name, coords in edits.items():
            definitions[name].data[index].co = coords


def build_zaatar() -> dict:
    build_armature()
    parts: dict[str, object] = {}
    # Body and belly (repo palette).
    ellipsoid("Body", (0, 0, 0.82), (0.6, 0.5, 0.68), "sage", "#7FA99B", "spine", fur=True)
    ellipsoid("Belly", (0, -0.34, 0.78), (0.4, 0.24, 0.5), "cream", "#F3E5C3", "spine", fur=True)
    # Head with shape keys; keep unit-sphere local coords for the keys.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, location=(0, 0, 1.72))
    head = bpy.context.object
    head.name = "Head"
    head.scale = (0.58, 0.52, 0.55)
    head.data.materials.append(mat("sage", "#7FA99B", fur=True))
    smooth(head)
    head_shape_keys(head)
    bind(head, "head")
    parts["head"] = head
    # Muzzle, nose, mouth cavity, tongue, teeth.
    ellipsoid("Muzzle", (0, -0.42, 1.56), (0.34, 0.24, 0.24), "cream", "#F3E5C3", "jaw", fur=True)
    ellipsoid("Nose", (0, -0.63, 1.66), (0.09, 0.05, 0.055), "nose", "#D96C75", "head")
    parts["mouth"] = ellipsoid(
        "Mouth", (0, -0.6, 1.47), (0.17, 0.05, 0.03), "mouth", "#5B2A2E", "jaw"
    )
    parts["tongue"] = ellipsoid(
        "Tongue", (0, -0.6, 1.43), (0.1, 0.04, 0.02), "tongue", "#E58AA5", "jaw"
    )
    parts["teeth"] = box(
        "Teeth", (0, -0.615, 1.52), (0.13, 0.02, 0.035), "white", "#FFFFFF", "head", bevel=0.01
    )
    # Eyes: white, iris, pupil, highlight; brows above.
    parts["eyes"] = []
    parts["pupils"] = []
    parts["brows"] = []
    for side, sign in (("R", -1), ("L", 1)):
        eye = ellipsoid(
            f"Eye.{side}", (sign * 0.23, -0.44, 1.86), (0.14, 0.1, 0.17),
            "white", "#FFFFFF", "head",
        )
        iris = ellipsoid(
            f"Iris.{side}", (sign * 0.23, -0.525, 1.86), (0.075, 0.035, 0.095),
            "iris", "#2E5E4E", "head",
        )
        pupil = ellipsoid(
            f"Pupil.{side}", (sign * 0.23, -0.555, 1.86), (0.04, 0.02, 0.055),
            "dark", "#33261D", "head",
        )
        ellipsoid(
            f"Glint.{side}", (sign * 0.2, -0.575, 1.93), (0.022, 0.01, 0.022),
            "white", "#FFFFFF", "head",
        )
        brow = box(
            f"Brow.{side}", (sign * 0.24, -0.5, 2.08), (0.13, 0.03, 0.03),
            "stripe", "#4E7A67", "head", rotation=(0, 0, sign * -0.12), bevel=0.015,
        )
        parts["eyes"].append(eye)
        parts["pupils"].extend([iris, pupil])
        parts["brows"].append(brow)
    # Ears; right ear tip folded (viewer right = character left in repo note:
    # "right ear from viewer side" is screen-right, our +X when facing camera).
    for side, sign in (("R", -1), ("L", 1)):
        cone(
            f"Ear.{side}", (sign * 0.36, 0.02, 2.28), 0.24, 0.55,
            "sage", "#7FA99B", f"ear.{side}", rotation=(0.08, sign * -0.22, 0),
        )
        cone(
            f"InnerEar.{side}", (sign * 0.36, -0.1, 2.26), 0.14, 0.38,
            "pink", "#F2A7A7", f"ear.{side}", rotation=(0.08, sign * -0.22, 0),
        )
    cone(
        "EarFoldTip", (0.52, -0.04, 2.5), 0.13, 0.3,
        "sage", "#7FA99B", "ear.L", rotation=(1.15, -0.5, 0),
    )
    # Leaf spot on forehead + head stripes.
    ellipsoid("LeafSpot", (0.12, -0.48, 2.14), (0.11, 0.04, 0.16), "stripe", "#4E7A67", "head")
    for offset in (-0.2, 0.0, 0.2):
        box(
            "Stripe", (offset, -0.4, 2.22), (0.035, 0.06, 0.12),
            "stripe", "#4E7A67", "head", rotation=(0.5, 0, 0), bevel=0.015,
        )
    # Yellow dotted scarf.
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.42, minor_radius=0.13, major_segments=32, minor_segments=16,
        location=(0, -0.02, 1.28),
    )
    scarf = bpy.context.object
    scarf.name = "Scarf"
    scarf.scale = (1.0, 0.92, 0.8)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    scarf.data.materials.append(mat("scarf", "#E9B44C", fur=True))
    smooth(scarf)
    bind(scarf, "spine")
    for angle in range(-70, 71, 28):
        rad = math.radians(angle)
        ellipsoid(
            "ScarfDot",
            (0.42 * math.sin(rad), -0.02 - 0.42 * math.cos(rad), 1.3),
            (0.045, 0.045, 0.045), "cream", "#F3E5C3", "spine", segments=16,
        )
    box("ScarfTail", (0.34, -0.42, 1.02), (0.13, 0.05, 0.3), "scarf", "#E9B44C", "spine",
        rotation=(0.15, 0, -0.2), bevel=0.04)
    # Arms, paws, legs, feet.
    for side, sign in (("R", -1), ("L", 1)):
        ellipsoid(
            f"Arm.{side}", (sign * 0.66, -0.06, 0.92), (0.17, 0.17, 0.36),
            "sage", "#7FA99B", f"arm.{side}", fur=True,
        )
        ellipsoid(
            f"Paw.{side}", (sign * 0.8, -0.16, 0.62), (0.16, 0.16, 0.14),
            "cream", "#F3E5C3", f"arm.{side}", fur=True,
        )
        ellipsoid(
            f"Leg.{side}", (sign * 0.3, -0.05, 0.3), (0.2, 0.2, 0.3),
            "sage", "#7FA99B", f"leg.{side}", fur=True,
        )
        ellipsoid(
            f"Foot.{side}", (sign * 0.34, -0.28, 0.1), (0.19, 0.3, 0.11),
            "cream", "#F3E5C3", f"leg.{side}", fur=True,
        )
    # Tail: three segments with darker tip, striped.
    tail_points = [(0.12, 0.55, 0.58), (0.45, 0.82, 0.78), (0.68, 0.86, 1.12), (0.76, 0.82, 1.42)]
    for index, point in enumerate(tail_points):
        bone = f"tail.{min(3, index + 1)}"
        color = "#4E7A67" if index == len(tail_points) - 1 else "#7FA99B"
        name = "stripe" if index == len(tail_points) - 1 else "sage"
        ellipsoid(f"Tail{index}", point, (0.14, 0.14, 0.17), name, color, bone, fur=True)
    # Whiskers.
    for side, sign in (("R", -1), ("L", 1)):
        for row, tilt in enumerate((-0.12, 0.0, 0.12)):
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=8, radius=0.006, depth=0.55,
                location=(sign * 0.52, -0.58, 1.58 + tilt * 0.4),
            )
            whisker = bpy.context.object
            whisker.name = f"Whisker.{side}{row}"
            whisker.rotation_euler = (0, math.radians(90) + tilt, sign * 0.15)
            whisker.data.materials.append(mat("cream", "#F3E5C3"))
            bind(whisker, "head")
    return parts


def build_set() -> None:
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=11, fill_type="NGON", location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "Ground"
    ground.data.materials.append(mat("grass", "#A8C69F", roughness=1.0))
    ellipsoid("Path", (0, -1.4, 0.01), (1.5, 2.6, 0.03), "path", "#EBD9B4")
    # Tree and bushes behind, softened by depth of field.
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.32, depth=3.4, location=(-3.4, 3.2, 1.7))
    trunk = bpy.context.object
    trunk.name = "Trunk"
    trunk.data.materials.append(mat("trunk", "#8A5A36", roughness=1.0))
    smooth(trunk)
    for location, scale in (
        ((-3.4, 3.2, 4.1), (1.7, 1.4, 1.3)),
        ((-4.4, 3.4, 3.5), (1.1, 1.0, 0.95)),
        ((-2.5, 3.3, 3.6), (1.05, 0.95, 0.9)),
        ((3.6, 3.0, 0.75), (1.25, 1.0, 0.8)),
        ((-3.9, 2.2, 0.6), (1.0, 0.85, 0.65)),
        ((2.6, 3.8, 0.55), (0.9, 0.8, 0.6)),
    ):
        ellipsoid("Foliage", location, scale, "leaf", "#6FA287", fur=True)
    # Flowers.
    petal_colors = ("#F2A7A7", "#E9B44C", "#FFFFFF", "#E76F51")
    positions = [
        (-1.7, -1.2), (1.8, -1.0), (-2.3, 0.4), (2.4, 0.5), (-1.4, 1.4),
        (1.5, 1.6), (-3.0, -0.6), (3.1, -0.4), (-0.9, -2.2), (1.1, -2.4),
    ]
    for index, (x, y) in enumerate(positions):
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.025, depth=0.42, location=(x, y, 0.21))
        stem = bpy.context.object
        stem.data.materials.append(mat("leaf", "#6FA287"))
        color = petal_colors[index % len(petal_colors)]
        for petal in range(5):
            angle = petal * math.tau / 5
            ellipsoid(
                "Petal", (x + 0.09 * math.cos(angle), y + 0.09 * math.sin(angle), 0.45),
                (0.07, 0.07, 0.035), f"petal{index % 4}", color, segments=16,
            )
        ellipsoid("FlowerCore", (x, y, 0.47), (0.05, 0.05, 0.04), "scarf", "#E9B44C", segments=16)


def build_lights_and_world() -> None:
    world = bpy.data.worlds.new("WarmWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = hex_rgb("#F7E8C9")
    background.inputs["Strength"].default_value = 0.45

    def area_light(name, location, energy, color, size):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.color = hex_rgb(color)[:3]
        data.shape = "DISK"
        data.size = size
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = location
        direction = Vector((0, 0, 1.3)) - Vector(location)
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return obj

    area_light("KeyWarm", (3.2, -4.2, 5.0), 900, "#FFD9A8", 3.0)
    area_light("FillCool", (-4.0, -3.0, 2.6), 260, "#CFE4FF", 4.0)
    area_light("RimWarm", (-1.5, 4.5, 5.2), 750, "#FFC98A", 2.5)


def look_at(obj, target: Vector) -> None:
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera_pose(shots: list[dict], moment: float) -> tuple[Vector, Vector, float]:
    for shot in shots:
        if shot["start"] <= moment < shot["end"] or shot is shots[-1]:
            span = max(0.001, shot["end"] - shot["start"])
            phase = min(1.0, max(0.0, (moment - shot["start"]) / span))
            eased = phase * phase * (3 - 2 * phase)
            start = Vector(shot["from"])
            end = Vector(shot["to"])
            location = start.lerp(end, eased)
            target = Vector(shot["targetFrom"]).lerp(Vector(shot["targetTo"]), eased)
            focal = shot["focalFrom"] + (shot["focalTo"] - shot["focalFrom"]) * eased
            return location, target, focal
    raise ValueError("no camera shot covers moment")


def animate(parts: dict, track: dict, mode: str, shots: list[dict]) -> None:
    scene = bpy.context.scene
    weights = track[mode]
    if weights is None:
        raise ValueError(f"cue track has no {mode} weights")
    envelope = track["envelope"]
    blink = track["blink"]
    head = parts["head"]
    keys = head.data.shape_keys.key_blocks
    pose = ARMATURE.pose.bones
    camera_data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera_data.dof.use_dof = True
    camera_data.dof.focus_object = head
    camera_data.dof.aperture_fstop = 2.8
    pupil_base = [tuple(obj.location) for obj in parts["pupils"]]
    brow_base = [tuple(obj.location) for obj in parts["brows"]]

    for frame in range(1, FRAMES + 1):
        scene.frame_set(frame)
        index = frame - 1
        moment = index / FPS
        weight = weights[index]
        loud = envelope[index]
        for name in ("A", "E", "O", "U", "MBP"):
            keys[name].value = weight[name]
            keys[name].keyframe_insert("value", frame=frame)
        keys["blink"].value = blink[index]
        keys["blink"].keyframe_insert("value", frame=frame)
        brow_raise = 0.35 + 0.45 * loud if moment < 3.75 else 0.25
        keys["brows"].value = brow_raise
        keys["brows"].keyframe_insert("value", frame=frame)
        for brow, base in zip(parts["brows"], brow_base):
            brow.location = (base[0], base[1], base[2] + 0.035 * brow_raise)
            brow.keyframe_insert("location", frame=frame)
        # Mouth cavity follows openness; tongue shows on wide vowels.
        openness = weight["A"] + 0.55 * weight["O"] + 0.3 * weight["U"]
        mouth = parts["mouth"]
        mouth.scale = (
            1.0 + 0.45 * weight["E"] - 0.4 * weight["U"] - 0.25 * weight["MBP"],
            1.0,
            0.35 + 3.4 * openness,
        )
        mouth.keyframe_insert("scale", frame=frame)
        tongue = parts["tongue"]
        tongue.scale = (1.0, 1.0, 0.3 + 2.2 * weight["A"])
        tongue.keyframe_insert("scale", frame=frame)
        teeth = parts["teeth"]
        teeth.scale = (1.0, 1.0, 0.4 + 0.9 * max(weight["E"], weight["MBP"]))
        teeth.keyframe_insert("scale", frame=frame)
        # Jaw bone plus head bob/tilt driven by the voice envelope.
        pose["jaw"].rotation_euler = (0.16 * openness, 0, 0)
        pose["jaw"].keyframe_insert("rotation_euler", frame=frame)
        pose["head"].rotation_euler = (
            -0.03 + 0.045 * loud + 0.02 * math.sin(moment * 2.4),
            0.05 * math.sin(moment * 1.7),
            0.04 * math.sin(moment * 2.1 + 0.6),
        )
        pose["head"].keyframe_insert("rotation_euler", frame=frame)
        pose["spine"].rotation_euler = (0.02 * loud, 0, 0.015 * math.sin(moment * 2.1))
        pose["spine"].keyframe_insert("rotation_euler", frame=frame)
        for ear, phase in (("ear.R", 0.0), ("ear.L", 1.3)):
            pose[ear].rotation_euler = (0.06 * math.sin(moment * 3.1 + phase) + 0.05 * loud, 0, 0)
            pose[ear].keyframe_insert("rotation_euler", frame=frame)
        for tail_bone, phase in (("tail.1", 0.0), ("tail.2", 0.7), ("tail.3", 1.4)):
            pose[tail_bone].rotation_euler = (0, 0, 0.14 * math.sin(moment * 2.6 + phase))
            pose[tail_bone].keyframe_insert("rotation_euler", frame=frame)
        # Left arm gestures while speaking, waves in the closing beat.
        if moment >= 3.9:
            wave = math.sin((moment - 3.9) * 9.0) * 0.35
            pose["arm.L"].rotation_euler = (-2.35, 0, -0.5 + wave)
        else:
            pose["arm.L"].rotation_euler = (-0.25 - 0.35 * loud, 0, -0.12 * math.sin(moment * 2.2))
        pose["arm.L"].keyframe_insert("rotation_euler", frame=frame)
        pose["arm.R"].rotation_euler = (-0.15 - 0.2 * loud, 0, 0.1 * math.sin(moment * 1.9))
        pose["arm.R"].keyframe_insert("rotation_euler", frame=frame)
        # Eyes: blink squash + look-at drift toward an off-screen friend.
        for eye in parts["eyes"]:
            eye.scale = (1.0, 1.0, 1.0 - 0.88 * blink[index])
            eye.keyframe_insert("scale", frame=frame)
        look_x = 0.035 * math.sin(moment * 0.9) + (0.03 if moment >= 3.9 else 0.0)
        look_z = 0.02 * math.sin(moment * 1.3 + 0.4)
        for pupil, base in zip(parts["pupils"], pupil_base):
            pupil.location = (base[0] + look_x, base[1], base[2] + look_z)
            pupil.keyframe_insert("location", frame=frame)
        # Scripted camera.
        location, target, focal = camera_pose(shots, moment)
        camera.location = location
        look_at(camera, target)
        camera_data.lens = focal
        camera.keyframe_insert("location", frame=frame)
        camera.keyframe_insert("rotation_euler", frame=frame)
        camera_data.keyframe_insert("lens", frame=frame)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cues", required=True)
    parser.add_argument("--mode", choices=("viseme", "amplitude"), required=True)
    parser.add_argument("--shots", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--resolution", type=int, default=100, help="percent of 1280x720")
    parser.add_argument("--still", type=int, default=0, help="render only this frame")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    track = json.loads(Path(args.cues).read_text(encoding="utf-8"))
    shots = json.loads(Path(args.shots).read_text(encoding="utf-8"))["shots"]
    parts = build_zaatar()
    build_set()
    build_lights_and_world()
    animate(parts, track, args.mode, shots)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    try:
        scene.cycles.use_denoising = True
    except Exception:
        print("PROOF1_DENOISE_UNAVAILABLE", flush=True)
    scene.cycles.device = "CPU"
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.05
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = args.resolution
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = FRAMES
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_file_extension = False
    scene.view_settings.view_transform = "Standard"
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    frames = [args.still] if args.still else list(range(1, FRAMES + 1))
    timings = []
    for frame in frames:
        scene.frame_set(frame)
        scene.render.filepath = str(out / f"frame_{frame:04d}.png")
        started = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        timings.append({"frame": frame, "seconds": round(time.perf_counter() - started, 3)})
        print(f"PROOF1_FRAME frame={frame} seconds={timings[-1]['seconds']}", flush=True)
    report = {
        "mode": args.mode,
        "blenderVersion": bpy.app.version_string,
        "samples": args.samples,
        "resolutionPercent": args.resolution,
        "frameCount": len(frames),
        "timings": timings,
        "meanSecondsPerFrame": round(sum(t["seconds"] for t in timings) / len(timings), 3),
        "totalRenderSeconds": round(sum(t["seconds"] for t in timings), 3),
    }
    (out / "render-timings.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        "PROOF1_RENDER_DONE mode=%s frames=%d mean_s=%.3f total_s=%.3f"
        % (args.mode, len(frames), report["meanSecondsPerFrame"], report["totalRenderSeconds"]),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
