"""ARNOB 3D Proof 1.5: reusable procedural environment for Blender 4.2.

Drop-in set dressing for the character scripts (Zaatar / Fustuq / Bunduq).
No external assets: everything is shader nodes + low-poly primitives.

Usage (inside Blender, headless or GUI)::

    from arnob3d import environment
    import zaatar_blender as helpers          # or any object exposing
                                              # mat / ellipsoid / hex_rgb / smooth
    info = environment.build_environment(helpers, palette="garden")
    environment.apply_grade(bpy.context.scene)

    # Palette swap = call again; the previous set is removed first.
    info = environment.build_environment(helpers, palette="classroom")

Design notes
------------
* Staging matches ``zaatar_blender.build_set``: character at the origin,
  camera looking from -Y, set dressing behind at +Y, ground disc r=11.
* All set objects live in one collection, ``ArnobEnvironment``.  Rebuilding
  deletes that collection's objects first, so a palette swap never leaves
  the old set behind.  Nothing outside the collection is touched, except
  ``scene.world`` (replaced by the gradient sky) and, in ``apply_grade``,
  the compositor output.
* Scatter (grass tufts, flowers) is built as raw vertex/face lists and
  merged into ONE mesh object each, with per-face material indices -- no
  particle systems, no geometry nodes, no per-blade objects.  Placement is
  deterministic (``random.Random(seed)``) and rejects the character centre,
  the path ellipse, the foreground camera lane and tree/bush bases.
* Material names are palette-prefixed (``env_garden_leaf`` ...).  This is
  load-bearing: the helpers' ``mat()`` caches by name only, so unprefixed
  names would silently keep garden colours after a classroom swap.
* Object counts: garden 43, classroom 28.  Scatter faces: grass
  150 tufts x 3 blades x 4 tris = 1800; flowers 36 x 44 = 1584.
"""

from __future__ import annotations

import math
import random

import bpy

__all__ = ["PALETTES", "build_environment", "apply_grade"]

COLLECTION_NAME = "ArnobEnvironment"
WORLD_NAME = "ArnobWorld"
GRADE_PREFIX = "ArnobGrade_"

# --------------------------------------------------------------------------
# Palettes.  Adding a palette = adding one dict here; build_environment()
# picks colours and props from it (props branch on the "props" key).
# --------------------------------------------------------------------------
PALETTES: dict[str, dict] = {
    "garden": {
        "props": "garden",
        # Sky gradient: warm cream horizon -> pale -> soft blue.
        "sky_horizon": "#FFF1D6",
        "sky_mid": "#D9EDF7",
        "sky_top": "#8FC7E8",
        "world_strength": 0.55,
        # Ground noise mixes these two greens.
        "ground_a": "#A8C69F",
        "ground_b": "#79A87B",
        "ground_mapping": (0.18, 0.18, 0.18),
        "path": "#EBD9B4",
        "stone": "#D8CDB4",
        "hill": "#8FB996",
        "trunk": "#8A5A36",
        "leaf": "#6FA287",
        "leaf_dark": "#4E7A67",
        "leaf_light": "#8FBC94",
        "blade": "#6FA968",
        "blade_light": "#93C47D",
        "cloud": "#FFFFFF",
        "flowers": ("#F2A7A7", "#E9B44C", "#FFFFFF", "#E76F51"),
        "flower_core": "#E9B44C",
        "shadow": "#2E3B2F",
        "shadow_z": 0.05,  # above the path ellipsoid (top ~0.04)
    },
    "classroom": {
        "props": "classroom",
        # Same gradient graph, warm wall tones instead of sky.
        "sky_horizon": "#FFF3DC",
        "sky_mid": "#F7DFC0",
        "sky_top": "#EFC9A8",
        "world_strength": 0.35,
        # Floor noise mixes two warm wood tones, stretched into streaks.
        "ground_a": "#D9A066",
        "ground_b": "#B97F4A",
        "ground_mapping": (0.08, 0.45, 0.45),
        "wall": "#F6E3C2",
        "wall_trim": "#E9B44C",
        "window": "#CFEAF7",
        "rug": "#E76F51",
        "rug_ring": "#F3E5C3",
        # Letter blocks: coloured cubes with a cream face plate.  Glyphs are
        # deliberately not modelled (default-font Arabic shaping is unreliable
        # headless); a caller can decal/texture the plates later.
        "blocks": ("#E76F51", "#E9B44C", "#7FA99B", "#F2A7A7", "#8FC7E8", "#F3E5C3"),
        "block_face": "#FFF8EA",
        "pot": "#C96F4A",
        "leaf": "#6FA287",
        "leaf_dark": "#4E7A67",
        "leaf_light": "#8FBC94",
        "shadow": "#4A3220",
        "shadow_z": 0.045,  # above the rug discs (top ~0.03)
    },
}

# Scatter tuning (garden).  Raise counts here, not at call sites.
GRASS_TUFTS = 150
FLOWERS = 36


# --------------------------------------------------------------------------
# Small construction helpers (own primitives; only the four documented
# helper functions are assumed to exist on ``helpers``).
# --------------------------------------------------------------------------
class _Builder:
    """Tracks every created object so they can be filed into one collection."""

    def __init__(self, helpers, palette_name: str, pal: dict):
        self.helpers = helpers
        self.palette_name = palette_name
        self.pal = pal
        self.created: list = []

    def mat_name(self, key: str) -> str:
        return f"env_{self.palette_name}_{key}"

    def mat(self, key: str, color: str, roughness: float = 0.9, fur: bool = False):
        return self.helpers.mat(self.mat_name(key), color, roughness=roughness, fur=fur)

    def track(self, obj):
        self.created.append(obj)
        return obj

    def ellipsoid(self, name, location, scale, key, color, fur=False, segments=24):
        obj = self.helpers.ellipsoid(
            name, location, scale, self.mat_name(key), color,
            fur=fur, segments=segments,
        )
        return self.track(obj)

    def cone(self, name, location, radius1, radius2, depth, key, color,
             vertices=16, rotation=(0, 0, 0)):
        bpy.ops.mesh.primitive_cone_add(
            vertices=vertices, radius1=radius1, radius2=radius2,
            depth=depth, location=location,
        )
        obj = bpy.context.object
        obj.name = name
        obj.rotation_euler = rotation
        obj.data.materials.append(self.mat(key, color, roughness=1.0))
        self.helpers.smooth(obj)
        return self.track(obj)

    def cylinder(self, name, location, radius, depth, key, color, vertices=16):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=vertices, radius=radius, depth=depth, location=location,
        )
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(self.mat(key, color, roughness=1.0))
        self.helpers.smooth(obj)
        return self.track(obj)

    def box(self, name, location, size, key, color, rotation_z=0.0, bevel=0.0):
        """Axis-aligned box from full ``size`` (x, y, z), optional Z rotation."""
        bpy.ops.mesh.primitive_cube_add(location=location)
        obj = bpy.context.object
        obj.name = name
        obj.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if rotation_z:
            obj.rotation_euler = (0, 0, rotation_z)
        if bevel:
            modifier = obj.modifiers.new("soft", "BEVEL")
            modifier.width = bevel
            modifier.segments = 2
        obj.data.materials.append(self.mat(key, color))
        return self.track(obj)

    def disc(self, name, location, radius, key, color, scale_y=1.0, vertices=48):
        bpy.ops.mesh.primitive_circle_add(
            vertices=vertices, radius=radius, fill_type="NGON", location=location,
        )
        obj = bpy.context.object
        obj.name = name
        if scale_y != 1.0:
            obj.scale = (1.0, scale_y, 1.0)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.data.materials.append(self.mat(key, color, roughness=1.0))
        return self.track(obj)


# --------------------------------------------------------------------------
# World: gradient sky (TexCoord -> SeparateXYZ -> MapRange -> ColorRamp).
# In a world shader the Generated coordinates follow the ray direction, so
# Z runs -1 (straight down) .. +1 (straight up); the map range puts the
# warm horizon colour at eye level and soft blue overhead.
# --------------------------------------------------------------------------
def _build_world(helpers, pal: dict) -> None:
    world = bpy.data.worlds.get(WORLD_NAME) or bpy.data.worlds.new(WORLD_NAME)
    bpy.context.scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    for node in list(tree.nodes):
        tree.nodes.remove(node)

    coord = tree.nodes.new("ShaderNodeNewGeometry")
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    map_range = tree.nodes.new("ShaderNodeMapRange")
    map_range.clamp = True
    map_range.inputs["From Min"].default_value = -0.38
    map_range.inputs["From Max"].default_value = 0.02
    map_range.inputs["To Min"].default_value = 1.0
    map_range.inputs["To Max"].default_value = 0.0

    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"
    stops = ramp.color_ramp.elements
    stops[0].position = 0.0
    stops[0].color = helpers.hex_rgb(pal["sky_horizon"])
    stops[1].position = 1.0
    stops[1].color = helpers.hex_rgb(pal["sky_top"])
    mid = stops.new(0.45)
    mid.color = helpers.hex_rgb(pal["sky_mid"])

    background = tree.nodes.new("ShaderNodeBackground")
    background.inputs["Strength"].default_value = pal["world_strength"]
    output = tree.nodes.new("ShaderNodeOutputWorld")

    links = tree.links
    links.new(coord.outputs["Incoming"], separate.inputs["Vector"])
    links.new(separate.outputs["Z"], map_range.inputs["Value"])
    links.new(map_range.outputs["Result"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], background.inputs["Color"])
    links.new(background.outputs["Background"], output.inputs["Surface"])


# --------------------------------------------------------------------------
# Materials that need more than a flat colour.  Each augments the cached
# helper material exactly once (guarded by node name), so rebuilding or
# swapping palettes never stacks duplicate node chains.
# --------------------------------------------------------------------------
def _ground_material(builder: _Builder):
    """Noise-mixed two-tone ground/floor with a whisper of bump."""
    pal = builder.pal
    material = builder.mat("ground", pal["ground_a"], roughness=1.0)
    tree = material.node_tree
    bsdf = tree.nodes["Principled BSDF"]
    if "EnvGroundNoise" not in tree.nodes:
        coord = tree.nodes.new("ShaderNodeTexCoord")
        mapping = tree.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = pal["ground_mapping"]
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.name = "EnvGroundNoise"
        noise.inputs["Scale"].default_value = 1.6
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.7
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.name = "EnvGroundRamp"
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.15
        bump.inputs["Distance"].default_value = 0.03
        links = tree.links
        links.new(coord.outputs["Object"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    ramp = tree.nodes["EnvGroundRamp"]
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = builder.helpers.hex_rgb(pal["ground_b"])
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = builder.helpers.hex_rgb(pal["ground_a"])
    return material


def _translucent(builder: _Builder, key: str, color: str, alpha: float,
                 emission: float = 0.0):
    """Flat material made translucent (clouds, contact shadow)."""
    material = builder.mat(key, color, roughness=1.0)
    bsdf = material.node_tree.nodes["Principled BSDF"]
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission:
        for name in ("Emission Color", "Emission"):  # 4.x name, then pre-4.0
            if name in bsdf.inputs:
                bsdf.inputs[name].default_value = builder.helpers.hex_rgb(color)
                break
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission
    # Eevee transparency; attribute names differ across versions, all optional.
    if hasattr(material, "blend_method"):
        material.blend_method = "BLEND"
    if hasattr(material, "shadow_method"):
        material.shadow_method = "NONE"
    return material


# --------------------------------------------------------------------------
# Merged scatter geometry: raw verts/faces, per-face material index.
# --------------------------------------------------------------------------
_ICO_T = (1.0 + math.sqrt(5.0)) / 2.0
_ICO_VERTS = [
    (-1, _ICO_T, 0), (1, _ICO_T, 0), (-1, -_ICO_T, 0), (1, -_ICO_T, 0),
    (0, -1, _ICO_T), (0, 1, _ICO_T), (0, -1, -_ICO_T), (0, 1, -_ICO_T),
    (_ICO_T, 0, -1), (_ICO_T, 0, 1), (-_ICO_T, 0, -1), (-_ICO_T, 0, 1),
]
_ICO_FACES = [
    (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
    (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
    (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
    (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
]


class _MeshSoup:
    def __init__(self):
        self.verts: list[tuple] = []
        self.faces: list[tuple] = []
        self.face_material: list[int] = []

    def _add(self, verts, faces, material_index):
        base = len(self.verts)
        self.verts.extend(verts)
        for face in faces:
            self.faces.append(tuple(base + i for i in face))
            self.face_material.append(material_index)

    def blade(self, x, y, height, radius, lean_angle, lean, material_index):
        """One grass blade: 4-sided cone, base sunk below the ground."""
        ring = []
        for i in range(4):
            angle = lean_angle + i * math.tau / 4
            ring.append((x + radius * math.cos(angle),
                         y + radius * math.sin(angle), -0.02))
        tip = (x + lean * math.cos(lean_angle),
               y + lean * math.sin(lean_angle), height)
        self._add(ring + [tip],
                  [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)],
                  material_index)

    def prism(self, x, y, z0, z1, radius, material_index):
        """Thin 4-sided stem."""
        bottom, top = [], []
        for i in range(4):
            angle = math.pi / 4 + i * math.tau / 4
            dx, dy = radius * math.cos(angle), radius * math.sin(angle)
            bottom.append((x + dx, y + dy, z0))
            top.append((x + dx * 0.7, y + dy * 0.7, z1))
        faces = [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)]
        self._add(bottom + top, faces, material_index)

    def blob(self, center, radii, material_index):
        """Flattened icosahedron (flower head / core)."""
        norm = math.sqrt(1.0 + _ICO_T * _ICO_T)
        verts = [
            (center[0] + vx / norm * radii[0],
             center[1] + vy / norm * radii[1],
             center[2] + vz / norm * radii[2])
            for vx, vy, vz in _ICO_VERTS
        ]
        self._add(verts, _ICO_FACES, material_index)

    def build(self, builder: _Builder, name: str, materials: list):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        for material in materials:
            mesh.materials.append(material)
        for polygon, material_index in zip(mesh.polygons, self.face_material):
            polygon.material_index = material_index
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        builder.helpers.smooth(obj)
        return builder.track(obj)


def _clear_of_stage(x: float, y: float, obstacles: list) -> bool:
    """Keep scatter off the character, the path, the camera lane, tree bases."""
    if math.hypot(x, y) < 1.35:                       # character centre
        return False
    if (x / 1.75) ** 2 + ((y + 1.4) / 2.85) ** 2 < 1.0:  # path ellipse
        return False
    if y < -3.4 and abs(x) < 2.0:                     # foreground camera lane
        return False
    return all(math.hypot(x - ox, y - oy) > r for ox, oy, r in obstacles)


def _scatter_points(rng: random.Random, count: int, obstacles: list) -> list:
    points, attempts = [], 0
    while len(points) < count and attempts < count * 40:
        attempts += 1
        # **1.4 biases points toward the character, where detail is seen.
        radius = 1.45 + 7.5 * rng.random() ** 1.4
        angle = rng.uniform(0, math.tau)
        x, y = radius * math.cos(angle), radius * math.sin(angle)
        if _clear_of_stage(x, y, obstacles):
            points.append((x, y))
    return points


# --------------------------------------------------------------------------
# Garden props: hills, clouds, path, 3 tree/bush variants, scatter.
# --------------------------------------------------------------------------
def _tree_round(builder: _Builder, x, y, scale=1.0):
    pal = builder.pal
    builder.cone("EnvTrunk", (x, y, 1.6 * scale), 0.34 * scale, 0.20 * scale,
                 3.2 * scale, "trunk", pal["trunk"])
    for dx, dy, z, s, key in (
        (0.0, 0.0, 4.0, 1.55, "leaf"),
        (-0.95, 0.15, 3.4, 1.0, "leaf_dark"),
        (0.9, 0.1, 3.5, 0.95, "leaf_light"),
    ):
        builder.ellipsoid(
            "EnvCanopy", (x + dx * scale, y + dy * scale, z * scale),
            (s * scale, s * 0.85 * scale, s * 0.8 * scale),
            key, pal[key], fur=True, segments=24,
        )


def _tree_pine(builder: _Builder, x, y, scale=1.0):
    pal = builder.pal
    builder.cone("EnvTrunk", (x, y, 0.9 * scale), 0.26 * scale, 0.16 * scale,
                 1.8 * scale, "trunk", pal["trunk"])
    for z, radius, depth, key in (
        (2.2, 1.35, 2.0, "leaf_dark"),
        (3.3, 1.05, 1.8, "leaf"),
        (4.3, 0.72, 1.6, "leaf_light"),
    ):
        builder.cone("EnvPineTier", (x, y, z * scale), radius * scale,
                     0.05 * scale, depth * scale, key, pal[key], vertices=20)


def _bush(builder: _Builder, x, y, scale=1.0):
    pal = builder.pal
    for dx, dy, z, s, key in (
        (0.0, 0.0, 0.62, 0.95, "leaf"),
        (-0.7, 0.1, 0.45, 0.65, "leaf_dark"),
        (0.68, 0.05, 0.5, 0.7, "leaf_light"),
    ):
        builder.ellipsoid(
            "EnvBush", (x + dx * scale, y + dy * scale, z * scale),
            (s * scale, s * 0.8 * scale, s * 0.65 * scale),
            key, pal[key], fur=True, segments=20,
        )


def _clouds(builder: _Builder):
    material = _translucent(builder, "cloud", builder.pal["cloud"],
                            alpha=0.9, emission=0.25)
    # 3 clusters x 3 flattened ellipsoids, high and behind the set.
    for cx, cy, cz, spread in ((-4.2, 6.5, 4.0, 1.4),
                               (0.8, 7.5, 4.6, 1.7),
                               (4.6, 6.0, 3.7, 1.2)):
        for dx, dz, sx in ((-spread, -0.12, 1.05), (0.0, 0.18, 1.45),
                           (spread, -0.08, 0.95)):
            obj = builder.ellipsoid(
                "EnvCloud", (cx + dx, cy, cz + dz), (sx, 0.55, 0.36),
                "cloud", builder.pal["cloud"], segments=20,
            )
            obj.data.materials[0] = material
            obj.visible_shadow = False


def _garden(builder: _Builder, rng: random.Random) -> dict:
    pal = builder.pal

    # Rolling hills on the horizon, behind everything.
    for x, y, sx, sz in ((-4.8, 8.6, 5.5, 1.9), (4.2, 9.0, 6.0, 2.2)):
        builder.ellipsoid("EnvHill", (x, y, -0.5), (sx, 2.2, sz),
                          "hill", pal["hill"], segments=24)

    _clouds(builder)

    # Sandy path toward camera + stepping stones (matches proof-1 staging).
    builder.ellipsoid("EnvPath", (0, -1.4, 0.01), (1.5, 2.6, 0.03),
                      "path", pal["path"], segments=32)
    for i, y in enumerate((-3.1, -2.35, -1.6, -0.85, -0.1)):
        builder.ellipsoid(
            "EnvStone", (0.32 if i % 2 else -0.32, y, 0.045),
            (0.42, 0.34, 0.035), "stone", pal["stone"], segments=16,
        )

    # Two tree variants + bushes; bases become scatter obstacles.
    _tree_round(builder, -3.6, 3.3)
    _tree_pine(builder, 3.9, 3.5)
    _tree_round(builder, 5.6, 1.6, scale=0.72)
    _bush(builder, -2.7, 2.5)
    _bush(builder, 2.8, 2.7, scale=0.9)
    _bush(builder, -5.0, 1.1, scale=1.1)
    obstacles = [(-3.6, 3.3, 0.8), (3.9, 3.5, 0.8), (5.6, 1.6, 0.6),
                 (-2.7, 2.5, 1.1), (2.8, 2.7, 1.0), (-5.0, 1.1, 1.2)]

    # Grass: one merged mesh, two greens alternating per blade.
    soup = _MeshSoup()
    for x, y in _scatter_points(rng, GRASS_TUFTS, obstacles):
        for blade in range(3):
            angle = rng.uniform(0, math.tau)
            soup.blade(
                x + rng.uniform(-0.07, 0.07), y + rng.uniform(-0.07, 0.07),
                height=rng.uniform(0.16, 0.30), radius=0.035,
                lean_angle=angle, lean=rng.uniform(0.03, 0.10),
                material_index=blade % 2,
            )
    grass = soup.build(builder, "EnvGrass", [
        builder.mat("blade", pal["blade"], roughness=1.0),
        builder.mat("blade_light", pal["blade_light"], roughness=1.0),
    ])

    # Flowers: one merged mesh; stem / petal colour / core material slots.
    soup = _MeshSoup()
    petal_count = len(pal["flowers"])
    for i, (x, y) in enumerate(_scatter_points(rng, FLOWERS, obstacles)):
        height = rng.uniform(0.34, 0.5)
        soup.prism(x, y, -0.02, height, 0.022, material_index=0)
        soup.blob((x, y, height + 0.03), (0.11, 0.11, 0.06),
                  material_index=1 + i % petal_count)
        soup.blob((x, y - 0.02, height + 0.09), (0.05, 0.05, 0.04),
                  material_index=1 + petal_count)
    flowers = soup.build(builder, "EnvFlowers",
                         [builder.mat("leaf", pal["leaf"], roughness=1.0)]
                         + [builder.mat(f"flower{i}", color)
                            for i, color in enumerate(pal["flowers"])]
                         + [builder.mat("flower_core", pal["flower_core"])])
    return {"grass_faces": len(grass.data.polygons),
            "flower_faces": len(flowers.data.polygons)}


# --------------------------------------------------------------------------
# Classroom props: wall + window, rug, letter blocks, potted plant.
# --------------------------------------------------------------------------
def _classroom(builder: _Builder, rng: random.Random) -> dict:
    pal = builder.pal

    # Back wall + baseboard (the gradient world fills above/around it).
    builder.box("EnvWall", (0, 4.4, 3.0), (16, 0.25, 6), "wall", pal["wall"])
    builder.box("EnvBaseboard", (0, 4.24, 0.22), (16, 0.08, 0.44),
                "wall_trim", pal["wall_trim"])

    # Window: emissive glass + 4 frame bars, upper left of the wall.
    glass = builder.box("EnvWindowGlass", (-3.4, 4.24, 3.5), (2.2, 0.06, 2.4),
                        "window", pal["window"])
    glass.data.materials[0] = _translucent(
        builder, "window", pal["window"], alpha=1.0, emission=0.55)
    for name, loc, size in (
        ("EnvWindowFrame", (-3.4, 4.18, 4.76), (2.44, 0.1, 0.14)),
        ("EnvWindowFrame", (-3.4, 4.18, 2.24), (2.44, 0.1, 0.14)),
        ("EnvWindowFrame", (-4.57, 4.18, 3.5), (0.14, 0.1, 2.66)),
        ("EnvWindowFrame", (-2.23, 4.18, 3.5), (0.14, 0.1, 2.66)),
    ):
        builder.box(name, loc, size, "wall_trim", pal["wall_trim"])

    # Rug under the character: outer disc + inner ring disc.
    builder.disc("EnvRug", (0, 0, 0.015), 2.1, "rug", pal["rug"])
    builder.disc("EnvRugRing", (0, 0, 0.03), 1.55, "rug_ring", pal["rug_ring"])

    # Letter blocks in a shallow arc behind the character (one stacked).
    positions = [(-2.6, 2.5, 0.31, 0.18), (-1.55, 2.85, 0.31, -0.12),
                 (1.55, 2.85, 0.31, 0.10), (2.6, 2.5, 0.31, -0.2),
                 (2.6, 2.5, 0.93, 0.14), (-3.5, 1.7, 0.31, 0.35)]
    for i, (x, y, z, rot) in enumerate(positions):
        color = pal["blocks"][i % len(pal["blocks"])]
        builder.box("EnvBlock", (x, y, z), (0.62, 0.62, 0.62),
                    f"block{i}", color, rotation_z=rot, bevel=0.045)
        # Cream face plate toward camera; the glyph/decal slot.
        plate_y = y - 0.32 * math.cos(rot)
        plate_x = x + 0.32 * math.sin(rot)
        builder.box("EnvBlockFace", (plate_x, plate_y, z), (0.44, 0.04, 0.44),
                    "block_face", pal["block_face"], rotation_z=rot, bevel=0.02)

    # Potted plant, right corner (reuses the bush silhouette).
    builder.cone("EnvPot", (3.7, 2.9, 0.35), 0.34, 0.48, 0.7,
                 "pot", pal["pot"], vertices=20)
    for dx, dz, s, key in ((0.0, 1.25, 0.62, "leaf"),
                           (-0.42, 1.0, 0.45, "leaf_dark"),
                           (0.42, 1.05, 0.48, "leaf_light")):
        builder.ellipsoid("EnvPlant", (3.7 + dx, 2.9, dz),
                          (s, s * 0.8, s * 0.75), key, pal[key],
                          fur=True, segments=20)
    return {}


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------
def build_environment(helpers, palette: str = "garden", seed: int = 7) -> dict:
    """Build (or rebuild) the set for ``palette``; returns a summary dict.

    ``helpers`` must expose ``mat(name, color, roughness=, fur=)``,
    ``ellipsoid(name, location, scale, material_name, color, bone=None,
    fur=, segments=)``, ``hex_rgb(value)`` and ``smooth(obj)`` -- e.g. the
    ``zaatar_blender`` module itself.  Calling again with another palette
    swaps the whole set (previous ``ArnobEnvironment`` collection removed).
    """
    if palette not in PALETTES:
        raise ValueError(
            f"unknown palette {palette!r}; choose from {sorted(PALETTES)}")
    pal = PALETTES[palette]
    rng = random.Random(seed)
    builder = _Builder(helpers, palette, pal)

    # Remove the previous set so palette swaps are clean.
    old = bpy.data.collections.get(COLLECTION_NAME)
    if old is not None:
        for obj in list(old.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(old)

    _build_world(helpers, pal)

    # Ground / floor disc with noise colour variation.
    ground = builder.disc("EnvGround", (0, 0, 0), 11.0,
                          "ground", pal["ground_a"])
    ground.data.materials[0] = _ground_material(builder)

    if pal["props"] == "garden":
        stats = _garden(builder, rng)
    else:
        stats = _classroom(builder, rng)

    # Soft fake contact shadow under the character: two stacked translucent
    # discs (wide faint + tight darker) read as a blurred shadow at any
    # sample count and never acne.  Real shadow still comes from the lights.
    for name, radius, alpha, dz in (("EnvContactShadow", 0.95, 0.16, 0.0),
                                    ("EnvContactShadowCore", 0.62, 0.20, 0.006)):
        disc = builder.disc(name, (0, 0, pal["shadow_z"] + dz), radius,
                            f"shadow_{radius}", pal["shadow"], scale_y=0.82)
        disc.data.materials[0] = _translucent(
            builder, f"shadow_{radius}", pal["shadow"], alpha=alpha)
        disc.visible_shadow = False

    # File everything into the environment collection.
    collection = bpy.data.collections.new(COLLECTION_NAME)
    bpy.context.scene.collection.children.link(collection)
    for obj in builder.created:
        for parent in list(obj.users_collection):
            parent.objects.unlink(obj)
        collection.objects.link(obj)

    return {
        "palette": palette,
        "collection": COLLECTION_NAME,
        "objects": [obj.name for obj in builder.created],
        "object_count": len(builder.created),
        **stats,
    }


def apply_grade(scene, vignette: bool = True) -> dict:
    """Gentle compositor grade: slight saturation/warmth + soft vignette.

    Owns the compositor output (reconnects the Composite node) but leaves
    any non-grade nodes in place; re-calling replaces only its own nodes
    (``ArnobGrade_*``), so it is idempotent.  Works headless on 4.2 via
    ``scene.use_nodes``.  If the vignette chain cannot be built for any
    reason, the colour grade alone is connected rather than failing.
    """
    # Blender builds without the compositor compiled in (the Ubuntu
    # apt/dfsg 4.0.2 build used by the Proof 1 workflow) expose no
    # scene.node_tree at all: touching it raises AttributeError before
    # any frame renders.  Fall back explicitly -- no grade, plain
    # render -- instead of crashing; official builds keep the grade.
    try:
        scene.use_nodes = True
    except Exception:
        pass
    tree = getattr(scene, "node_tree", None)
    if tree is None:
        try:
            scene.use_nodes = False
        except Exception:
            pass
        print("ARNOB3D_GRADE_UNAVAILABLE no compositor node_tree", flush=True)
        return {"nodes": [], "vignette": False, "applied": False}
    for node in list(tree.nodes):
        if node.name.startswith(GRADE_PREFIX):
            tree.nodes.remove(node)

    def node(node_type, name, x, y):
        created = tree.nodes.new(node_type)
        created.name = GRADE_PREFIX + name
        created.label = GRADE_PREFIX + name
        created.location = (x, y)
        return created

    layers = next((n for n in tree.nodes
                   if n.bl_idname == "CompositorNodeRLayers"), None)
    if layers is None:
        layers = node("CompositorNodeRLayers", "RenderLayers", -600, 0)
    composite = next((n for n in tree.nodes
                      if n.bl_idname == "CompositorNodeComposite"), None)
    if composite is None:
        composite = node("CompositorNodeComposite", "Composite", 600, 0)

    hue_sat = node("CompositorNodeHueSat", "HueSat", -300, 0)
    hue_sat.inputs["Saturation"].default_value = 1.07
    hue_sat.inputs["Value"].default_value = 1.02

    balance = node("CompositorNodeColorBalance", "ColorBalance", -60, 0)
    balance.correction_method = "LIFT_GAMMA_GAIN"
    balance.lift = (1.02, 1.0, 0.98)    # faint warm lift in the shadows
    balance.gamma = (1.0, 1.0, 1.0)
    balance.gain = (1.03, 1.01, 0.98)   # gentle warm highlights

    links = tree.links
    links.new(layers.outputs["Image"], hue_sat.inputs["Image"])
    links.new(hue_sat.outputs["Image"], balance.inputs["Image"])
    graded = balance.outputs["Image"]

    vignette_applied = False
    if vignette:
        try:
            mask = node("CompositorNodeEllipseMask", "VignetteMask", -300, -320)
            mask.x, mask.y = 0.5, 0.5
            mask.width, mask.height = 0.92, 0.78
            blur = node("CompositorNodeBlur", "VignetteBlur", -60, -320)
            blur.filter_type = "FAST_GAUSSIAN"
            blur.use_relative = True
            blur.size_x, blur.size_y = 18, 18
            invert = node("CompositorNodeInvert", "VignetteInvert", 140, -320)
            scale = node("CompositorNodeMath", "VignetteScale", 320, -320)
            scale.operation = "MULTIPLY"
            scale.inputs[1].default_value = 0.22  # max corner darkening mix
            mix = node("CompositorNodeMixRGB", "VignetteMix", 340, 0)
            mix.blend_type = "MULTIPLY"
            mix.use_clamp = True
            mix.inputs[2].default_value = (0.45, 0.42, 0.40, 1.0)
            links.new(mask.outputs["Mask"], blur.inputs["Image"])
            links.new(blur.outputs["Image"], invert.inputs["Color"])
            links.new(invert.outputs["Color"], scale.inputs[0])
            links.new(scale.outputs["Value"], mix.inputs["Fac"])
            links.new(graded, mix.inputs[1])
            graded = mix.outputs["Image"]
            vignette_applied = True
        except Exception:
            vignette_applied = False  # colour grade alone still applies

    links.new(graded, composite.inputs["Image"])
    return {"nodes": [n.name for n in tree.nodes
                      if n.name.startswith(GRADE_PREFIX)],
            "vignette": vignette_applied, "applied": True}
