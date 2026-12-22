"""ARNOB 3D Proof 1.5 Look-Dev: procedural Zaatar (cat) in Blender.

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
import os
import math
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import environment  # noqa: E402
import lipsync  # noqa: E402

DURATION = 5.0


def hex_rgb(value: str) -> tuple[float, float, float, float]:
    value = value.lstrip("#")
    parts = [int(value[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return (*linear, 1.0)


def material(name, color, roughness=0.85, fur=False, cloth=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = hex_rgb(color)
    bsdf.inputs["Roughness"].default_value = roughness
    for key in ("Sheen Weight", "Sheen"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = 0.25 if fur else 0.1
            break
    if fur:
        # Cheap fur feel: fine noise bump + whisper of subsurface.
        # No hair particles (frame budget).
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.12
        if "Subsurface Radius" in bsdf.inputs:
            bsdf.inputs["Subsurface Radius"].default_value = (0.25, 0.12, 0.08)
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        coord = nodes.new("ShaderNodeTexCoord")
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 140.0
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.7
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.18
        bump.inputs["Distance"].default_value = 0.012
        links.new(coord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if cloth:
        # Scarf fabric: stretched wave wrinkles as bump.
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        coord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (6.0, 6.0, 22.0)
        wave = nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.inputs["Scale"].default_value = 3.0
        wave.inputs["Distortion"].default_value = 6.0
        wave.inputs["Detail"].default_value = 3.0
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.02
        links.new(coord.outputs["Object"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
        links.new(wave.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


MATS: dict[str, object] = {}


def mat(name, color, roughness=0.85, fur=False, cloth=False):
    if name not in MATS:
        MATS[name] = material(name, color, roughness, fur, cloth)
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


def paint_head_marking(head) -> None:
    """Painted leaf marking + forehead stripes via vertex colors.

    Replaces Proof 1 loose block/oval pieces: marking is part of the
    head surface, mixed in the material by a color attribute."""
    mesh = head.data
    layer = mesh.color_attributes.new(name="marking", type="FLOAT_COLOR", domain="CORNER")
    sage = hex_rgb("#7FA99B")
    stripe = hex_rgb("#4E7A67")
    for loop in mesh.loops:
        vertex = mesh.vertices[loop.vertex_index]
        x, y, z = vertex.co
        front = max(0.0, (-y - 0.25) / 0.75)
        lx, lz = x - 0.18, z - 0.8
        leaf_d = (lx / 0.2) ** 2 + (lz / 0.34) ** 2 + lx * lz * 2.2
        leaf = max(0.0, 1.0 - leaf_d) * front
        stripes = 0.0
        for offset in (-0.36, -0.14, 0.08):
            band = max(0.0, 1.0 - abs(x - offset) / 0.07)
            height = max(0.0, 1.0 - abs(z - 0.86) / 0.24)
            stripes = max(stripes, band * height * front * 0.85)
        mix = min(1.0, max(leaf, stripes))
        layer.data[loop.index].color = tuple(sage[i] + (stripe[i] - sage[i]) * mix for i in range(4))
    head_mat = material("sagePainted", "#7FA99B", fur=True)
    nodes, links = head_mat.node_tree.nodes, head_mat.node_tree.links
    # Painted marking in the shader from object coordinates (leaf ellipse
    # on the forehead); vertex colors above carry the same marking data.
    coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], sep.inputs["Vector"])

    def math_node(operation, a=None, b=None):
        node = nodes.new("ShaderNodeMath")
        node.operation = operation
        if a is not None:
            if isinstance(a, (int, float)):
                node.inputs[0].default_value = a
            else:
                links.new(a, node.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                node.inputs[1].default_value = b
            else:
                links.new(b, node.inputs[1])
        return node.outputs[0]

    dx = math_node("DIVIDE", math_node("SUBTRACT", sep.outputs["X"], 0.22), 0.13)
    dz = math_node("DIVIDE", math_node("SUBTRACT", sep.outputs["Z"], 0.84), 0.22)
    dist = math_node("ADD", math_node("POWER", dx, 2.0), math_node("POWER", dz, 2.0))
    leaf = math_node("LESS_THAN", dist, 1.0)
    front = math_node("LESS_THAN", sep.outputs["Y"], -0.25)
    mask = math_node("MULTIPLY", leaf, front)
    mix = nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = sage
    mix.inputs["Color2"].default_value = stripe
    links.new(mask, mix.inputs["Fac"])
    links.new(mix.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    mesh.materials.clear()
    mesh.materials.append(head_mat)


def curve_tube(name, points, radii, material_name, color, bone=None, bevel=0.1):
    """One continuous tapered tube along a Bezier curve (tail, whiskers)."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = bevel
    curve.bevel_resolution = 3
    curve.resolution_u = 12
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, co, radius in zip(spline.bezier_points, points, radii):
        point.co = co
        point.radius = radius
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(mat(material_name, color, fur=True))
    if bone:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.convert(target="MESH")
        obj = bpy.context.object
        obj.name = name
        smooth(obj)
        bind(obj, bone)
    return obj


class Spring:
    """Damped spring for secondary motion (ears, tail lag/overlap)."""

    def __init__(self, stiffness=55.0, damping=7.0):
        self.value = 0.0
        self.velocity = 0.0
        self.stiffness = stiffness
        self.damping = damping

    def step(self, target, dt):
        accel = (target - self.value) * self.stiffness - self.velocity * self.damping
        self.velocity += accel * dt
        self.value += self.velocity * dt
        return self.value



def build_zaatar() -> dict:
    build_armature()
    parts: dict[str, object] = {}
    # Body and belly (repo palette).
    parts["body"] = ellipsoid("Body", (0, 0, 0.8), (0.66, 0.54, 0.66), "sage", "#7FA99B", "spine", fur=True)
    ellipsoid("Belly", (0, -0.37, 0.76), (0.44, 0.26, 0.5), "cream", "#F3E5C3", "spine", fur=True)
    # Head with shape keys; keep unit-sphere local coords for the keys.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=40, location=(0, 0, 1.72))
    head = bpy.context.object
    head.name = "Head"
    head.scale = (0.62, 0.55, 0.57)
    smooth(head)
    head_shape_keys(head)
    paint_head_marking(head)
    bind(head, "head")
    parts["head"] = head
    for side, sign in (("R", -1), ("L", 1)):
        ellipsoid(f"Cheek.{side}", (sign * 0.54, -0.08, 1.5), (0.16, 0.2, 0.22),
                  "sage", "#7FA99B", "head", fur=True)
    for index, (dx, tilt) in enumerate(((-0.1, 0.35), (0.0, 0.0), (0.1, -0.35))):
        cone(f"Tuft{index}", (dx, -0.02, 2.28), 0.07, 0.22,
             "sage", "#7FA99B", "head", rotation=(0.25, tilt, 0))
    # Muzzle, nose, mouth cavity, tongue, teeth.
    ellipsoid("Muzzle", (0, -0.45, 1.55), (0.36, 0.25, 0.25), "cream", "#F3E5C3", "jaw", fur=True)
    ellipsoid("Nose", (0, -0.67, 1.66), (0.095, 0.05, 0.06), "nose", "#D96C75", "head")
    parts["mouth"] = ellipsoid(
        "Mouth", (0, -0.64, 1.46), (0.17, 0.05, 0.03), "mouth", "#5B2A2E", "jaw"
    )
    parts["tongue"] = ellipsoid(
        "Tongue", (0, -0.64, 1.42), (0.1, 0.04, 0.02), "tongue", "#E58AA5", "jaw"
    )
    parts["teeth"] = box(
        "Teeth", (0, -0.655, 1.52), (0.13, 0.02, 0.035), "white", "#FFFFFF", "head", bevel=0.01
    )
    # Eyes: white, iris, pupil, highlight; brows above.
    parts["eyes"], parts["pupils"], parts["brows"], parts["lids"] = [], [], [], []
    for side, sign in (("R", -1), ("L", 1)):
        eye = ellipsoid(
            f"Eye.{side}", (sign * 0.24, -0.47, 1.87), (0.145, 0.1, 0.175),
            "white", "#FFFFFF", "head",
        )
        iris = ellipsoid(
            f"Iris.{side}", (sign * 0.24, -0.555, 1.87), (0.078, 0.035, 0.098),
            "iris", "#2E5E4E", "head",
        )
        pupil = ellipsoid(
            f"Pupil.{side}", (sign * 0.24, -0.585, 1.87), (0.042, 0.02, 0.057),
            "dark", "#33261D", "head",
        )
        ellipsoid(
            f"Glint.{side}", (sign * 0.21, -0.605, 1.94), (0.022, 0.01, 0.022),
            "white", "#FFFFFF", "head",
        )
        lid = ellipsoid(f"LidUpper.{side}", (sign * 0.24, -0.5, 2.04), (0.15, 0.085, 0.045),
                        "sage", "#7FA99B", "head", fur=True)
        ellipsoid(f"LidLower.{side}", (sign * 0.24, -0.5, 1.71), (0.14, 0.075, 0.03),
                  "sage", "#7FA99B", "head", fur=True)
        brow = box(
            f"Brow.{side}", (sign * 0.25, -0.53, 2.12), (0.12, 0.025, 0.018),
            "stripe", "#4E7A67", "head", rotation=(0, 0, sign * -0.12), bevel=0.015,
        )
        parts["eyes"].append(eye)
        parts["pupils"].extend([iris, pupil])
        parts["brows"].append(brow)
        parts["lids"].append(lid)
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
    # Yellow dotted scarf.
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.44, minor_radius=0.14, major_segments=40, minor_segments=20,
        location=(0, -0.02, 1.27),
    )
    scarf = bpy.context.object
    scarf.name = "Scarf"
    scarf.scale = (1.0, 0.92, 0.8)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    scarf.data.materials.append(mat("scarfCloth", "#E9B44C", cloth=True))
    smooth(scarf)
    bind(scarf, "spine")
    for angle in range(-70, 71, 28):
        rad = math.radians(angle)
        ellipsoid(
            "ScarfDot",
            (0.44 * math.sin(rad), -0.02 - 0.44 * math.cos(rad), 1.29),
            (0.045, 0.045, 0.045), "cream", "#F3E5C3", "spine", segments=16,
        )
    scarf_tail = box("ScarfTail", (0.36, -0.44, 1.0), (0.14, 0.05, 0.32), "scarfCloth",
                     "#E9B44C", "spine", rotation=(0.15, 0, -0.2), bevel=0.05)
    scarf_tail.data.materials.clear()
    scarf_tail.data.materials.append(mat("scarfCloth", "#E9B44C", cloth=True))
    # Arms, paws, legs, feet.
    for side, sign in (("R", -1), ("L", 1)):
        ellipsoid(
            f"Arm.{side}", (sign * 0.7, -0.06, 0.92), (0.18, 0.18, 0.37),
            "sage", "#7FA99B", f"arm.{side}", fur=True,
        )
        ellipsoid(
            f"Paw.{side}", (sign * 0.84, -0.18, 0.6), (0.18, 0.18, 0.16),
            "cream", "#F3E5C3", f"arm.{side}", fur=True,
        )
        for toe in (-0.07, 0.0, 0.07):
            ellipsoid(f"Toe.{side}", (sign * 0.84 + toe, -0.34, 0.56), (0.035, 0.03, 0.045),
                      "pink", "#F2A7A7", f"arm.{side}", segments=12)
        ellipsoid(
            f"Leg.{side}", (sign * 0.31, -0.05, 0.3), (0.21, 0.21, 0.3),
            "sage", "#7FA99B", f"leg.{side}", fur=True,
        )
        ellipsoid(
            f"Foot.{side}", (sign * 0.35, -0.3, 0.1), (0.2, 0.31, 0.11),
            "cream", "#F3E5C3", f"leg.{side}", fur=True,
        )
    # Tail: ONE continuous tapered curve, gentle S-shape, darker tip.
    parts["tail"] = curve_tube(
        "Tail",
        [(0.05, 0.45, 0.55), (0.42, 0.78, 0.66), (0.72, 0.88, 0.98), (0.78, 0.8, 1.4)],
        [1.0, 0.95, 0.8, 0.55], "sage", "#7FA99B", bone="tail.1", bevel=0.13,
    )
    ellipsoid("TailTip", (0.78, 0.8, 1.4), (0.075, 0.075, 0.09), "stripe", "#4E7A67",
              "tail.3", fur=True)
    # Whiskers: short curved tapered curves rooted in the muzzle.
    for side, sign in (("R", -1), ("L", 1)):
        for row, dz in enumerate((0.06, 0.0, -0.06)):
            curve_tube(
                f"Whisker.{side}{row}",
                [(sign * 0.3, -0.62, 1.58 + dz), (sign * 0.55, -0.7, 1.6 + dz * 1.6),
                 (sign * 0.78, -0.72, 1.58 + dz * 2.2)],
                [1.0, 0.7, 0.25], "cream", "#F3E5C3", bone="head", bevel=0.006,
            )
    return parts



def build_lights() -> None:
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
    area_light("FillCool", (-4.0, -3.0, 2.6), 240, "#CFE4FF", 4.0)
    area_light("RimWarm", (-1.5, 4.5, 5.2), 850, "#FFC98A", 2.5)
    area_light("GroundBounce", (0, -3.4, 0.35), 180, "#B9D6A8", 5.0)

def look_at(obj, target: Vector) -> None:
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera_pose(shots, moment):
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
            return location, target, focal, shot["name"]
    raise ValueError("no camera shot covers moment")


def animate(parts, track, mode, shots, fps) -> None:
    scene = bpy.context.scene
    weights = track[mode]
    if weights is None:
        raise ValueError(f"cue track has no {mode} weights")
    envelope = track["envelope"]
    blink = track["blink"]
    saccade = track.get("saccade") or [[0.0, 0.0]] * len(weights)
    emphasis = track.get("emphasis") or envelope
    head = parts["head"]
    keys = head.data.shape_keys.key_blocks
    pose = ARMATURE.pose.bones
    camera_data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera_data.dof.use_dof = True
    camera_data.dof.aperture_fstop = 2.8
    pupil_base = [tuple(obj.location) for obj in parts["pupils"]]
    brow_base = [tuple(obj.location) for obj in parts["brows"]]
    lid_base = [tuple(obj.location) for obj in parts["lids"]]
    ear_springs = {"ear.R": Spring(), "ear.L": Spring()}
    tail_springs = [Spring(38, 5.5), Spring(30, 5.0), Spring(24, 4.5)]
    frames = int(round(DURATION * fps))
    dt = 1.0 / fps
    focus_current = None

    for frame in range(1, frames + 1):
        scene.frame_set(frame)
        index = min(frame - 1, len(weights) - 1)
        moment = index / fps
        weight = weights[index]
        loud = envelope[index]
        emph = emphasis[index]
        for name in ("A", "E", "O", "U", "MBP"):
            keys[name].value = weight[name]
            keys[name].keyframe_insert("value", frame=frame)
        keys["blink"].value = blink[index]
        keys["blink"].keyframe_insert("value", frame=frame)
        brow_raise = 0.35 + 0.5 * emph if moment < 3.75 else 0.3
        keys["brows"].value = brow_raise
        keys["brows"].keyframe_insert("value", frame=frame)
        for brow, base in zip(parts["brows"], brow_base):
            brow.location = (base[0], base[1], base[2] + 0.04 * brow_raise)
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
        breathe = math.sin(moment * 2.2)
        crouch = math.sin((moment - 3.72) / 0.2 * math.pi) if 3.72 <= moment < 3.92 else 0.0
        squash = 0.035 * emph + 0.05 * crouch
        pose["root"].location = (0.02 * math.sin(moment * 1.1), 0,
                                 0.012 * breathe - 0.05 * crouch)
        pose["root"].keyframe_insert("location", frame=frame)
        pose["spine"].scale = (1.0 + squash, 1.0 + squash, 1.0 - squash + 0.008 * breathe)
        pose["spine"].keyframe_insert("scale", frame=frame)
        head.scale = (0.62 * (1.0 + 0.5 * squash), 0.55, 0.57 * (1.0 - 0.5 * squash))
        head.keyframe_insert("scale", frame=frame)
        head_rot = (
            -0.03 + 0.045 * loud + 0.02 * math.sin(moment * 2.4),
            0.05 * math.sin(moment * 1.7),
            0.04 * math.sin(moment * 2.1 + 0.6),
        )
        pose["head"].rotation_euler = head_rot
        pose["head"].keyframe_insert("rotation_euler", frame=frame)
        pose["spine"].rotation_euler = (0.02 * loud, 0, 0.015 * math.sin(moment * 2.1))
        pose["spine"].keyframe_insert("rotation_euler", frame=frame)
        for ear, phase in (("ear.R", 0.0), ("ear.L", 1.3)):
            target = 0.06 * math.sin(moment * 3.1 + phase) + 0.09 * loud - 0.6 * head_rot[0]
            pose[ear].rotation_euler = (ear_springs[ear].step(target, dt), 0, 0)
            pose[ear].keyframe_insert("rotation_euler", frame=frame)
        previous = 0.16 * math.sin(moment * 2.6) + 0.1 * loud
        for spring, bone in zip(tail_springs, ("tail.1", "tail.2", "tail.3")):
            value = spring.step(previous, dt)
            pose[bone].rotation_euler = (0, 0, value)
            pose[bone].keyframe_insert("rotation_euler", frame=frame)
            previous = value * 1.15
        # Left arm gestures while speaking, waves in the closing beat.
        if moment >= 3.92:
            wave = math.sin((moment - 3.92) * 9.0) * 0.35
            pose["arm.L"].rotation_euler = (-2.35, 0, -0.5 + wave)
        else:
            pose["arm.L"].rotation_euler = (-0.25 - 0.55 * emph, 0, -0.12 * math.sin(moment * 2.2) - 0.2 * emph)
        pose["arm.L"].keyframe_insert("rotation_euler", frame=frame)
        pose["arm.R"].rotation_euler = (-0.15 - 0.4 * emph, 0, 0.1 * math.sin(moment * 1.9) + 0.15 * emph)
        pose["arm.R"].keyframe_insert("rotation_euler", frame=frame)
        # Eyes: blink squash + look-at drift toward an off-screen friend.
        for eye in parts["eyes"]:
            eye.scale = (1.0, 1.0, 1.0 - 0.88 * blink[index])
            eye.keyframe_insert("scale", frame=frame)
        look_x, look_z = saccade[index]["x"], saccade[index]["y"]
        if moment >= 3.92:
            look_x += 0.03
        for lid, base in zip(parts["lids"], lid_base):
            lid.location = (base[0], base[1], base[2] - 0.2 * blink[index] + 0.35 * look_z)
            lid.keyframe_insert("location", frame=frame)
        for pupil, base in zip(parts["pupils"], pupil_base):
            pupil.location = (base[0] + look_x, base[1], base[2] + look_z)
            pupil.keyframe_insert("location", frame=frame)
        # Scripted camera.
        location, target, focal, _shot = camera_pose(shots, moment)
        drift = Vector((0.02 * math.sin(moment * 1.7 + 1.0),
                        0.012 * math.sin(moment * 2.3),
                        0.015 * math.sin(moment * 1.3 + 0.5)))
        camera.location = location + drift
        look_at(camera, target)
        camera_data.lens = focal
        focus_target = (camera.location - Vector((0, -0.2, 1.8))).length
        if focus_current is None:
            focus_current = focus_target
        focus_current += (focus_target - focus_current) * min(1.0, dt * 2.2)
        camera_data.dof.focus_distance = focus_current
        camera.keyframe_insert("location", frame=frame)
        camera.keyframe_insert("rotation_euler", frame=frame)
        camera_data.keyframe_insert("lens", frame=frame)
        camera_data.dof.keyframe_insert("focus_distance", frame=frame)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cues", required=True)
    parser.add_argument("--mode", choices=("viseme", "amplitude"), default="viseme")
    parser.add_argument("--shots", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--bounces", type=int, default=6)
    parser.add_argument("--fps", type=int, default=0, help="0 = use cue track fps")
    parser.add_argument("--frame-list", default="")
    parser.add_argument("--on-twos-wide", action="store_true")
    parser.add_argument("--palette", default="garden")
    parser.add_argument("--resolution", type=int, default=100, help="percent of 1280x720")
    parser.add_argument("--still", type=int, default=0, help="render only this frame")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    track = json.loads(Path(args.cues).read_text(encoding="utf-8"))
    args.fps = lipsync.resolve_render_fps(args.fps or None, track)
    shots = json.loads(Path(args.shots).read_text(encoding="utf-8"))["shots"]
    print('ARNOB3D_PHASE build_zaatar', flush=True)
    parts = build_zaatar()
    print('ARNOB3D_PHASE build_environment', flush=True)
    environment.build_environment(sys.modules[__name__], palette=args.palette)
    build_lights()
    print('ARNOB3D_PHASE animate', flush=True)
    animate(parts, track, args.mode, shots, args.fps)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    # Official Blender builds ship OpenImageDenoise; the Ubuntu apt
    # build used by the Proof 1 workflow does not, and forcing it
    # there aborts the render. Fall back honestly and report which.
    denoiser = "OPENIMAGEDENOISE"
    try:
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        scene.cycles.use_denoising = False
        denoiser = "NONE"
        print("ARNOB3D_DENOISE_UNAVAILABLE", flush=True)
    scene.cycles.device = "CPU"
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.max_bounces = args.bounces
    scene.cycles.diffuse_bounces = min(4, args.bounces)
    scene.cycles.glossy_bounces = min(4, args.bounces)
    scene.cycles.transparent_max_bounces = 4
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = args.resolution
    scene.render.fps = args.fps
    scene.frame_start = 1
    scene.frame_end = int(round(DURATION * args.fps))
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_file_extension = False
    scene.view_settings.view_transform = "Standard"
    print('ARNOB3D_PHASE apply_grade', flush=True)
    environment.apply_grade(scene)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.frame_list:
        frames = [int(v) for v in args.frame_list.split(",") if v.strip()]
    elif args.still:
        frames = [args.still]
    else:
        frames = list(range(1, scene.frame_end + 1))
    timings = []
    rendered = 0
    for frame in frames:
        moment = (frame - 1) / args.fps
        _loc, _tgt, _focal, shot_name = camera_pose(shots, moment)
        if (args.on_twos_wide and shot_name == "wide" and frame % 2 == 0
                and (out / f"frame_{frame - 1:04d}.png").exists()):
            shutil.copyfile(out / f"frame_{frame - 1:04d}.png",
                            out / f"frame_{frame:04d}.png")
            timings.append({"frame": frame, "seconds": 0.0, "onTwos": True})
            continue
        scene.frame_set(frame)
        scene.render.filepath = str(out / f"frame_{frame:04d}.png")
        started = time.perf_counter()
        try:
            bpy.ops.render.render(write_still=True)
        except RuntimeError as error:
            # The Ubuntu apt Blender build compiles OpenImageDenoise out:
            # assigning the denoiser succeeds there and the failure only
            # surfaces at render time ("Build without
            # OpenImageDenoiser"), so the assignment-time fallback above
            # never fires. Disable denoising and retry the frame once.
            # The apt/dfsg build may also lack CPU compositing, which
            # only fails when the grade tree executes at render time.
            # Retry once with denoising and the compositor off (the
            # official build used by Proof 1.5 keeps both); anything
            # else, or a second failure, propagates loudly.
            if not scene.cycles.use_denoising and not scene.use_nodes:
                raise
            scene.cycles.use_denoising = False
            denoiser = "NONE"
            scene.use_nodes = False
            print(f"ARNOB3D_RENDER_FALLBACK error={error}", flush=True)
            bpy.ops.render.render(write_still=True)
        timings.append({"frame": frame, "seconds": round(time.perf_counter() - started, 3)})
        rendered += 1
        print(f"PROOF15_FRAME frame={frame} seconds={timings[-1]['seconds']}", flush=True)
    missing = [f for f in frames if not (out / f"frame_{f:04d}.png").exists()]
    if missing:
        raise RuntimeError(f"render wrote no file for frames {missing} in {out}")
    report = {
        "mode": args.mode,
        "blenderVersion": bpy.app.version_string,
        "samples": args.samples,
        "resolutionPercent": args.resolution,
        "bounces": args.bounces,
        "fps": args.fps,
        "denoiser": denoiser,
        "frameCount": len(frames),
        "renderedFrames": rendered,
        "timings": timings,
        "meanSecondsPerFrame": round(
            sum(t["seconds"] for t in timings if t["seconds"] > 0) / max(1, rendered), 3),
        "meanSecondsPerRenderedFrame": round(
            sum(t["seconds"] for t in timings if t["seconds"] > 0) / max(1, rendered), 3),
        "totalRenderSeconds": round(sum(t["seconds"] for t in timings), 3),
    }
    (out / "render-timings.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        "PROOF15_RENDER_DONE mode=%s frames=%d mean_s=%.3f total_s=%.3f"
        % (args.mode, len(frames), report["meanSecondsPerFrame"], report["totalRenderSeconds"]),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException:
        import traceback

        traceback.print_exc()
        os._exit(1)
