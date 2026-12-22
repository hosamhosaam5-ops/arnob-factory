"""ARNOB HERO Stage 1: maximum-quality stills, turnaround + expression sheets.

Original character Zaatar (repo design: sage cat, cream muzzle/belly, pink
inner ears, yellow dotted scarf, folded ear tip, forehead leaf marking).
$0, no publishing, no Proof 2. Hero tier is the default; Draft is iteration
only and is never delivered.
"""
import argparse, json, math, os, random, sys, time
import bpy
from mathutils import Vector

random.seed(7)
SAGE, SAGE_D, CREAM, PINK, SCARF = "#5E9C84", "#35604E", "#F6E7C8", "#EE9296", "#D99A26"

def rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i+2], 16)/255 for i in (0,2,4)) + (1.0,)

def mat(name, color, rough=0.8, sss=0.0, sheen=0.0, metallic=0.0, alpha=1.0,
        emission=None, transmission=0.0, ior=1.45, micro=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    if alpha < 1: m.surface_render_method = 'DITHERED'
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = rgb(color)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Alpha"].default_value = alpha
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        bsdf.inputs["Subsurface Radius"].default_value = (0.25, 0.12, 0.08)
        bsdf.inputs["Subsurface Scale"].default_value = 0.04
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
        bsdf.inputs["Sheen Roughness"].default_value = 0.45
        bsdf.inputs["Sheen Tint"].default_value = rgb(color)
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
        bsdf.inputs["IOR"].default_value = ior
    if emission:
        bsdf.inputs["Emission Color"].default_value = rgb(emission)
        bsdf.inputs["Emission Strength"].default_value = 0.6
    if micro:  # micro-detail bump so surfaces are not plastic
        nt = m.node_tree
        tex = nt.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value = 90
        tex.inputs["Detail"].default_value = 6; tex.inputs["Roughness"].default_value = 0.8
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = micro
        bump.inputs["Distance"].default_value = 0.01
        nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def fur_mat(name, root, tip):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    hair = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    hair.inputs["Roughness"].default_value = 0.42
    hair.inputs["Radial Roughness"].default_value = 0.65
    hair.inputs["Coat"].default_value = 0.05
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = rgb(root)
    ramp.color_ramp.elements[1].color = rgb(tip)
    info = nt.nodes.new("ShaderNodeHairInfo")
    nt.links.new(info.outputs["Intercept"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], hair.inputs["Color"])
    nt.links.new(hair.outputs["BSDF"], out.inputs["Surface"])
    return m

def smooth(o):
    for p in o.data.polygons: p.use_smooth = True
    return o

def ellipsoid(name, loc, scale, material, parent=None, seg=48, disp=0.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=max(16, seg*2//3), location=loc)
    o = bpy.context.object; o.name = name; o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if disp:
        tex = bpy.data.textures.new(name+"Disp", 'CLOUDS'); tex.noise_scale = 0.35
        mod = o.modifiers.new("Organic", 'DISPLACE'); mod.texture = tex; mod.strength = disp
        sub = o.modifiers.new("Sub", 'SUBSURF'); sub.levels = 2; sub.render_levels = 2
    o.data.materials.append(material)
    if parent: o.parent = parent
    return smooth(o)

def cone(name, loc, r1, r2, depth, material, parent=None, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name
    sub = o.modifiers.new("Sub", 'SUBSURF'); sub.levels = 2; sub.render_levels = 2
    o.data.materials.append(material)
    if parent: o.parent = parent
    return smooth(o)

def curve(name, points, radii, material, parent=None, bevel=0.05):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = bevel; cu.bevel_resolution = 5; cu.resolution_u = 24
    cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(points)-1)
    for bp, p, r in zip(sp.bezier_points, points, radii):
        bp.co = p; bp.radius = r; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(o)
    cu.materials.append(material)
    if parent: o.parent = parent
    return o

def add_fur(obj, count, length, root, tip, children=10, clump=0.35, kink=0.25,
            seed=1, vertex_group=None, dynamics=True):
    """Real particle hair: clumped, kinked, root->tip colour, soft dynamics."""
    ps = obj.modifiers.new("HeroFur", 'PARTICLE_SYSTEM').particle_system
    s = ps.settings; s.type = 'HAIR'; s.count = count; s.hair_length = length
    s.hair_step = 5; s.render_type = 'PATH'; s.use_advanced_hair = True
    s.child_type = 'INTERPOLATED'; s.child_percent = 20
    s.rendered_child_count = children
    s.clump_factor = clump; s.clump_shape = -0.4
    s.kink = 'CURL'; s.kink_amplitude = kink*0.12; s.kink_frequency = 2.0
    s.roughness_1 = 0.14; s.roughness_1_size = 0.4; s.roughness_endpoint = 0.1
    s.root_radius = 0.0035; s.tip_radius = 0.0006; s.radius_scale = 1.0
    s.use_hair_bspline = True; s.material = 1
    s.use_dynamic_rotation = True
    # soft-body-like idle dynamics for ears/whiskers/tail/tufts (wind-free sway)
    ps.use_hair_dynamics = dynamics
    s.mass = 0.12
    try:
        ps.cloth.bending_stiffness = 14.0; ps.cloth.damping = 0.6
    except Exception: pass
    ps.seed = seed
    if vertex_group: ps.vertex_group_density = vertex_group
    obj.data.materials.append(fur_mat(f"Fur_{root}_{tip}", root, tip))
    s.material = len(obj.data.materials)
    return ps

def eye(parent, x, y, z, expr):
    g = bpy.data.objects.new("EyeGroup", None); bpy.context.collection.objects.link(g)
    g.location = (x, y, z); g.parent = parent
    white = mat("EyeWhite", "#FFFFFF", rough=0.18, sss=0.35)
    ellipsoid("Sclera", (0,0,0), (0.14,0.105,0.155), white, g)
    # iris with radial fibre detail
    im = bpy.data.materials.new("Iris"); im.use_nodes = True
    nt = im.node_tree; bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.25
    tex = nt.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value = 22
    tex.inputs["Detail"].default_value = 8
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = rgb("#173F31")
    ramp.color_ramp.elements[1].color = rgb("#2E7D5F")
    nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    look = {"sad":(0,0.03),"surprised":(0,0.02)}.get(expr,(0,0))
    iris = ellipsoid("Iris", (look[0],-0.095,look[1]), (0.095,0.035,0.115), im, g)
    pupil_r = 0.055 if expr == "surprised" else 0.042
    ellipsoid("Pupil", (look[0],-0.12,look[1]), (pupil_r,0.02,pupil_r*1.35),
              mat("Pupil", "#120D0A", rough=0.1), g)
    # layered cornea: transparent glossy dome over iris
    cornea = ellipsoid("Cornea", (0,-0.045,0), (0.15,0.1,0.175),
                       mat("Cornea", "#FFFFFF", rough=0.03, alpha=0.07), g)
    cornea.visible_shadow = False
    # wet meniscus ring at lower lid line
    bpy.ops.mesh.primitive_torus_add(major_radius=0.125, minor_radius=0.012,
        major_segments=40, minor_segments=10, location=(0,-0.1,-0.145), rotation=(math.radians(78),0,0))
    men = bpy.context.object; men.name = "Meniscus"; men.scale = (0.85,0.85,0.4)
    men.data.materials.append(mat("Meniscus", "#BFE8DC", rough=0.02, alpha=0.22))
    men.parent = g; smooth(men)
    # lids: thin furred shells, expression-driven openness (no sleepy slabs)
    open_amt = {"happy":0.55,"laugh":0.35,"sad":0.6,"surprised":1.0}.get(expr,0.88)
    lid = ellipsoid("UpperLid", (0,-0.04,0.14+(open_amt-0.88)*0.09), (0.15,0.07,0.06),
                    mat("SageSkin", SAGE, rough=0.75, sss=0.25, sheen=0.5, micro=0.15), g)
    ellipsoid("LowerLid", (0,-0.05,-0.155), (0.145,0.08,0.045),
              mat("SageSkin", SAGE, rough=0.75, sss=0.25, sheen=0.5, micro=0.15), g)
    return g

EXPR = {  # mouth(w,h,curve), brow tilt, ear droop, head tilt
 "neutral":   ((0.15,0.028,0.0), 0.0, 0.0, 0.0),
 "happy":     ((0.19,0.05,0.5), -0.08, 0.0, 0.04),
 "surprised": ((0.09,0.11,0.0), -0.25, -0.15, -0.05),
 "sad":       ((0.14,0.03,-0.6), 0.38, 0.45, 0.12),
 "laugh":     ((0.21,0.13,0.7), -0.12, 0.05, -0.08),
 "viseme_A":  ((0.16,0.14,0.1), -0.05, 0.0, 0.0),
 "viseme_E":  ((0.22,0.045,0.3), -0.05, 0.0, 0.02),
 "viseme_O":  ((0.085,0.1,0.0), -0.1, 0.0, 0.0),
 "viseme_MBP":((0.17,0.012,0.0), 0.05, 0.0, 0.0),
}

def build_zaatar(origin=(0,0,0), yaw=0.0, expr="happy", fur_scale=1.0, name="Zaatar"):
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root)
    root.location = origin; root.rotation_euler = (0,0,yaw)
    (mw,mh,mcurve), brow_tilt, ear_droop, head_tilt = EXPR[expr]
    sage = mat("SageSkin", SAGE, rough=0.75, sss=0.25, sheen=0.5, micro=0.15)
    cream = mat("CreamSkin", CREAM, rough=0.8, sss=0.3, sheen=0.5, micro=0.12)
    pink = mat("PinkSkin", PINK, rough=0.55, sss=0.55, micro=0.2)
    dark = mat("SageDark", SAGE_D, rough=0.8, sss=0.2, sheen=0.4, micro=0.15)
    n = lambda c: max(200, int(c*fur_scale))
    # body: pear silhouette, belly blended (fur-to-skin at edges via short fur)
    body = ellipsoid("Body", (0,0,0.78), (0.62,0.52,0.64), sage, root, disp=0.012)
    add_fur(body, n(2600), 0.075, "#2F6B52", "#5FA487", seed=11)
    belly = ellipsoid("Belly", (0,-0.34,0.74), (0.42,0.27,0.5), cream, root, disp=0.008)
    add_fur(belly, n(1400), 0.05, "#E4D2A8", "#FFF3D6", seed=12, clump=0.2)
    # head group
    head_g = bpy.data.objects.new("HeadGroup", None); bpy.context.collection.objects.link(head_g)
    head_g.location = (0,0,1.68); head_g.rotation_euler = (head_tilt,0,head_tilt*0.6)
    head_g.parent = root
    head = ellipsoid("Head", (0,0,0.06), (0.6,0.54,0.55), sage, head_g, seg=64, disp=0.01)
    add_fur(head, n(3200), 0.042, "#2F6B52", "#5FA487", seed=13)
    for s in (-1,1):  # cheek fluff, furred (not headphone blobs)
        cheek = ellipsoid("Cheek", (s*0.5,-0.1,-0.16), (0.2,0.22,0.24), sage, head_g, disp=0.015)
        add_fur(cheek, n(900), 0.11, "#2F6B52", "#6FA98F", seed=14+s, clump=0.5, kink=0.4)
    # forehead leaf marking: flattened dark leaf shape hugging skull + short fur
    leaf = ellipsoid("LeafMark", (0.14,-0.42,0.42), (0.13,0.09,0.2), dark, head_g)
    leaf.rotation_euler = (0.5,0,-0.35)
    add_fur(leaf, n(350), 0.03, "#3E6656", "#2F6B52", seed=15, clump=0.15)
    # tuft: hair clumps, not cones
    tuft = ellipsoid("TuftBase", (0,0.02,0.58), (0.2,0.16,0.09), sage, head_g)
    add_fur(tuft, n(700), 0.17, "#2F6B52", "#6FA98F", seed=16, clump=0.65, kink=0.55)
    # muzzle / nose / mouth / tongue / teeth
    muzzle = ellipsoid("Muzzle", (0,-0.42,-0.14), (0.34,0.24,0.23), cream, head_g, disp=0.006)
    add_fur(muzzle, n(800), 0.028, "#E4D2A8", "#FFF3D6", seed=17, clump=0.12)
    nose = ellipsoid("Nose", (0,-0.63,-0.03), (0.1,0.055,0.065),
                     mat("Nose", "#D96C75", rough=0.32, sss=0.6, micro=0.35), head_g)
    mouth = ellipsoid("Mouth", (0,-0.6,-0.24), (mw,0.05,mh),
                      mat("Mouth", "#4A2028", rough=0.35, sss=0.4), head_g)
    if mh > 0.04:
        ellipsoid("Tongue", (0,-0.6,-0.24-mh*0.45), (mw*0.55,0.04,mh*0.4),
                  mat("Tongue", "#E58AA5", rough=0.3, sss=0.6, micro=0.3), head_g)
        t = ellipsoid("Teeth", (0,-0.615,-0.24+mh*0.62), (mw*0.62,0.025,0.035),
                      mat("Teeth", "#FFFFFF", rough=0.22, sss=0.25), head_g)
    for s in (-1,1):  # smile crease curves
        curve("SmileCrease", [(s*mw*0.8,-0.62,-0.24),(s*(mw+0.07),-0.58,-0.24+mcurve*0.09)],
              [1,0.4], mat("Crease", "#8A6A55", rough=0.7), head_g, bevel=0.008)
    for s in (-1,1):
        eye(head_g, s*0.24, -0.44, 0.2, expr)
        # brow ridge: furred low ridge, expression tilt (not a floating slab)
        brow = ellipsoid("BrowRidge", (s*0.25,-0.47,0.42), (0.15,0.06,0.045), sage, head_g)
        brow.rotation_euler = (0, s*brow_tilt, s*-0.1)
        add_fur(brow, n(300), 0.045, "#46685A", "#7FA99B", seed=18+s, clump=0.5)
    # ears with fur + pink inner, folded tip on character-left
    for s in (-1,1):
        ear = cone("Ear", (s*0.37,0.03,0.62), 0.23, 0.02, 0.55, sage, head_g,
                   rot=(0.1+ear_droop*0.5, s*(-0.2-ear_droop*0.35), 0))
        add_fur(ear, n(900), 0.06, "#2F6B52", "#5FA487", seed=20+s)
        inner = cone("InnerEar", (s*0.37,-0.09,0.6), 0.135, 0.015, 0.4, pink, head_g,
                     rot=(0.1+ear_droop*0.5, s*(-0.2-ear_droop*0.35), 0))
        add_fur(inner, n(250), 0.02, "#E59A9A", "#F7C4C4", seed=22+s, clump=0.1)
    fold = cone("EarFold", (0.55,-0.06,0.82), 0.12, 0.02, 0.3, sage, head_g, rot=(1.2,-0.45,0))
    add_fur(fold, n(350), 0.055, "#2F6B52", "#5FA487", seed=24)
    # whiskers: tapered curves, gentle idle sway keyframes
    for s in (-1,1):
        for i, dz in enumerate((0.05,0.0,-0.05)):
            w = curve("Whisker", [(s*0.28,-0.6,-0.1+dz),(s*0.55,-0.68,-0.08+dz*1.7),
                                  (s*0.82,-0.7,-0.12+dz*2.4)], [1,0.6,0.15],
                      mat("Whisker", "#FFF8EA", rough=0.4), head_g, bevel=0.005)
            w.rotation_euler = (0,0,0); w.keyframe_insert("rotation_euler", frame=1)
            w.rotation_euler = (0.02*(i-1),0,s*0.03); w.keyframe_insert("rotation_euler", frame=48)
            w.rotation_euler = (0,0,0); w.keyframe_insert("rotation_euler", frame=96)
    # scarf: cloth-displaced torus + simulated tail (cache baked in main)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.43, minor_radius=0.145,
        major_segments=64, minor_segments=28, location=(0,-0.02,1.3))
    scarf = bpy.context.object; scarf.name = "Scarf"; scarf.scale = (1,0.92,0.82)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    tex = bpy.data.textures.new("ScarfWrinkle", 'CLOUDS'); tex.noise_scale = 0.18
    d = scarf.modifiers.new("Wrinkle", 'DISPLACE'); d.texture = tex; d.strength = 0.035
    scarf.data.materials.append(mat("ScarfCloth", SCARF, rough=0.92, sheen=0.7, micro=0.4))
    scarf.parent = root; smooth(scarf)
    for ang in range(-75, 76, 25):
        r = math.radians(ang)
        dot = ellipsoid("ScarfDot", (0.45*math.sin(r), -0.02-0.42*math.cos(r), 1.32),
                        (0.042,0.03,0.042), cream, root, seg=20)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=14, y_subdivisions=22, size=1,
                                    location=(0.38,-0.42,1.02), rotation=(math.radians(82),0,-0.18))
    tail_cloth = bpy.context.object; tail_cloth.name = "ScarfTailCloth"
    tail_cloth.scale = (0.16,0.34,1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    sol = tail_cloth.modifiers.new("Solid", 'SOLIDIFY'); sol.thickness = 0.012
    cloth = tail_cloth.modifiers.new("Cloth", 'CLOTH')
    cloth.settings.quality = 8; cloth.settings.mass = 0.25
    cloth.settings.tension_stiffness = 18; cloth.settings.compression_stiffness = 18
    cloth.settings.bending_stiffness = 2.5; cloth.settings.air_damping = 1.2
    cloth.collision_settings.use_self_collision = True
    vg = tail_cloth.vertex_groups.new(name="Pin")
    top = [v.index for v in tail_cloth.data.vertices if v.co.y > 0.42]
    vg.add(top, 1.0, 'REPLACE'); cloth.settings.vertex_group_mass = "Pin"
    tail_cloth.data.materials.append(mat("ScarfCloth", SCARF, rough=0.92, sheen=0.7, micro=0.4))
    tail_cloth.parent = root; smooth(tail_cloth)
    # limbs: tapered capsules, paws with toe beans (SSS pads)
    for s in (-1,1):
        arm = ellipsoid("Arm", (s*0.68,-0.05,0.9), (0.17,0.17,0.36), sage, root, disp=0.01)
        arm.rotation_euler = (0.15, s*0.18, s*0.12); add_fur(arm, n(700), 0.06, "#2F6B52", "#5FA487", seed=26+s)
        paw = ellipsoid("Paw", (s*0.82,-0.2,0.58), (0.17,0.17,0.15), cream, root)
        add_fur(paw, n(450), 0.04, "#E4D2A8", "#FFF3D6", seed=28+s)
        for tx in (-0.07,0,0.07):
            ellipsoid("ToeBean", (s*0.82+tx,-0.35,0.54), (0.034,0.028,0.042), pink, root, seg=20)
        leg = ellipsoid("Leg", (s*0.3,-0.04,0.3), (0.2,0.2,0.3), sage, root, disp=0.01)
        add_fur(leg, n(650), 0.06, "#2F6B52", "#5FA487", seed=30+s)
        foot = ellipsoid("Foot", (s*0.34,-0.3,0.1), (0.19,0.3,0.11), cream, root)
        add_fur(foot, n(500), 0.04, "#E4D2A8", "#FFF3D6", seed=32+s)
        for tx in (-0.08,0,0.08):
            ellipsoid("FootToe", (s*0.34+tx,-0.57,0.09), (0.04,0.035,0.045), pink, root, seg=20)
    # tail: continuous S curve, furred, idle sway
    tail = curve("Tail", [(0.05,0.42,0.55),(0.45,0.75,0.62),(0.75,0.85,0.95),(0.8,0.75,1.38)],
                 [1,0.95,0.8,0.5], sage, root, bevel=0.13)
    bpy.ops.object.select_all(action='DESELECT'); tail.select_set(True)
    bpy.context.view_layer.objects.active = tail
    bpy.ops.object.convert(target='MESH'); tail = bpy.context.object; tail.parent = root
    add_fur(tail, n(1100), 0.09, "#2F6B52", "#6FA98F", seed=34, clump=0.45, kink=0.35)
    tip = ellipsoid("TailTip", (0.8,0.75,1.4), (0.08,0.08,0.1), dark, root)
    add_fur(tip, n(300), 0.08, "#3E6656", "#2F6B52", seed=35)
    root.keyframe_insert("location", frame=1)
    root.location = (origin[0], origin[1], origin[2]+0.015)
    root.keyframe_insert("location", frame=48)
    root.location = origin; root.keyframe_insert("location", frame=96)
    return root

COLOR_SCRIPT = {  # hand-made palette per scene
 "hero_wide":    {"sky":"#BFE3F2","sun":"#FFD9A0","grass":"#79B96A","hill":"#47855A","accent":"#E9B44C"},
 "hero_close":   {"sky":"#CFEAF5","sun":"#FFE3B0","grass":"#6CAD77","hill":"#4E8A5E","accent":"#E9B44C"},
 "turnaround":   {"sky":"#EDEAE2","sun":"#FFF2DF","grass":"#D8D2C4","hill":"#CFC8B8","accent":"#E9B44C"},
 "expressions":  {"sky":"#EDEAE2","sun":"#FFF2DF","grass":"#D8D2C4","hill":"#CFC8B8","accent":"#E9B44C"},
}

def build_world(pal, studio=False):
    # sky: Nishita physical sky, warm late-morning
    world = bpy.data.worlds.new("World"); bpy.context.scene.world = world
    world.use_nodes = True; nt = world.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = 0.45 if studio else 0.22
    if studio:
        bg.inputs["Color"].default_value = rgb(pal["sky"])
    else:
        sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = 'NISHITA'
        sky.sun_elevation = math.radians(38); sky.sun_rotation = math.radians(35)
        sky.altitude = 300; sky.air_density = 1.1; sky.dust_density = 1.4
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    if studio:
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0,0,0))
        g = bpy.context.object; g.name = "StudioFloor"
        g.data.materials.append(mat("StudioFloor", pal["grass"], rough=0.95, micro=0.1))
        # cyclorama backdrop
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0,7,6), rotation=(math.radians(90),0,0))
        b = bpy.context.object; b.name = "Backdrop"
        b.data.materials.append(mat("Backdrop", pal["sky"], rough=1.0))
        return
    # ground with colour variation + path
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0,4,0))
    ground = bpy.context.object; ground.name = "Ground"
    gm = bpy.data.materials.new("GrassGround"); gm.use_nodes = True
    bsdf = gm.node_tree.nodes["Principled BSDF"]; bsdf.inputs["Roughness"].default_value = 0.95
    tex = gm.node_tree.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value = 2.2
    tex.inputs["Detail"].default_value = 7
    ramp = gm.node_tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = rgb("#47855A"); ramp.color_ramp.elements[1].color = rgb("#7FB96B")
    gm.node_tree.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    gm.node_tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    ground.data.materials.append(gm)
    sub = ground.modifiers.new("Sub", 'SUBSURF'); sub.levels = 3
    # wind-moved grass: hair particles, dynamics on (cached by bake in main)
    add_fur(ground, 3500, 0.16, "#4E8A4A", "#A8DC96", children=10, clump=0.3, kink=0.5, seed=41, dynamics=False)
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=1.7, fill_type='NGON', location=(0,-0.3,0.015))
    path = bpy.context.object; path.name = "Path"; path.scale = (1.15,1.5,1)
    path.data.materials.append(mat("PathSand", "#EAD9AE", rough=1.0, micro=0.3))
    # depth layers: rolling hills back, mid bushes, foreground flowers
    for i,(x,y,sx,sz,c) in enumerate([(-9,13,9,2.6,"#4E8A5E"),(7,15,11,3.2,"#47855A"),
                                      (0,20,16,4.2,"#5FA36B"),(-13,8,6,1.8,"#6CAD77"),(12,9,7,2.0,"#6CAD77")]):
        h = ellipsoid("Hill", (x,y,-sz*0.45), (sx,3.2,sz), mat(f"Hill{i}", c, rough=1.0, micro=0.1), disp=0.25)
    def tree(x,y,s=1.0,pine=False):
        trunk = cone("Trunk", (x,y,1.1*s), 0.22*s, 0.1*s, 2.2*s,
                     mat("Bark", "#7A5238", rough=1.0, micro=0.6))
        trunk.rotation_euler = (0.04,0.05,0)
        for bx,by,bz,br in [(0.5,0,1.9,0.09),(-0.45,0.1,2.1,0.08),(0.1,-0.4,2.2,0.07)]:
            curve("Branch", [(x,y,1.5*s),(x+bx*s,y+by*s,bz*s)], [1,0.4],
                  mat("Bark", "#7A5238", rough=1.0, micro=0.6), bevel=br*s)
        if pine:
            for i in range(3):
                c = cone("PineTier", (x,y,(2.2+i*0.75)*s), (1.25-i*0.3)*s, 0.05, 1.5*s,
                         mat("Pine", "#4E8A5E", rough=0.95, sheen=0.3, micro=0.4), disp:=None) if False else \
                    cone("PineTier", (x,y,(2.2+i*0.75)*s), (1.25-i*0.3)*s, 0.05, 1.5*s,
                         mat("Pine", "#4E8A5E", rough=0.95, sheen=0.3, micro=0.4))
                add_fur(c, 250, 0.14*s, "#3E7350", "#4E8A5E", children=12, seed=50+i, dynamics=False)
        else:
            for dx,dy,dz,ds in [(0,0,3.1,1.35),(-0.95,0.2,2.6,0.95),(0.95,-0.1,2.7,1.0),(0.2,0.5,3.7,0.9)]:
                blob = ellipsoid("Canopy", (x+dx*s,y+dy*s,dz*s), (ds*s,ds*0.9*s,ds*0.85*s),
                                 mat("Leaf", "#47855A", rough=0.95, sheen=0.35, micro=0.45), disp=0.09*s)
                add_fur(blob, 350, 0.13*s, "#4E8A5E", "#93CC8E", children=14, seed=60+int(dx*10+dz), dynamics=False)
    tree(-4.6,3.4,1.15); tree(4.9,4.2,1.3); tree(-7.5,7,1.5,True); tree(8,8,1.6)
    tree(-2.8,8.5,1.2,True); tree(3.2,9.5,1.4)
    for x,y,s in [(-2.6,1.8,0.55),(2.7,2.0,0.65),(-3.8,0.4,0.45),(3.9,0.2,0.5),(1.9,5.5,0.8),(-2.0,5.8,0.75)]:
        b = ellipsoid("Bush", (x,y,s*0.55), (s,s*0.85,s*0.7),
                      mat("Leaf", "#47855A", rough=0.95, sheen=0.35, micro=0.45), disp=0.05)
        add_fur(b, 300, 0.1, "#4E8A5E", "#93CC8E", children=14, seed=int(x*10+y), dynamics=False)
    # flowers foreground (bokeh layer) + mid
    rng = random.Random(3)
    petal_cols = ["#F6C453","#F28BA8","#FFFFFF","#B79CED","#F28B6C"]
    for i in range(90):
        x = rng.uniform(-5.5,5.5); y = rng.uniform(-2.6,4.5)
        if abs(x) < 1.6 and y < 1.2: continue
        h = rng.uniform(0.14,0.3)
        curve("Stem", [(x,y,0),(x+rng.uniform(-.03,.03),y,h)], [1,0.6],
              mat("Stem", "#4E8A4A", rough=0.9), bevel=0.008)
        c = petal_cols[i % len(petal_cols)]
        for a in range(5):
            px, py = x+0.045*math.cos(a*1.257), y+0.045*math.sin(a*1.257)
            ellipsoid("Petal", (px,py,h), (0.045,0.045,0.018),
                      mat(f"Petal{c}", c, rough=0.7, sss=0.4), seg=16)
        ellipsoid("FlowerCore", (x,y,h+0.015), (0.03,0.03,0.025),
                  mat("Core", "#E9B44C", rough=0.8), seg=16)
    # soft clouds: SSS blob clusters
    for cx,cy,cz,cs in [(-7,16,7.5,1.6),(5,18,8.5,2.0),(0,22,10,2.4),(-12,20,9,1.8)]:
        for dx,dz,ds in [(0,0,1),(-1.1,-0.15,0.7),(1.1,-0.1,0.75),(0.4,0.35,0.65)]:
            ellipsoid("Cloud", (cx+dx*cs,cy,cz+dz*cs), (ds*cs,ds*cs*0.55,ds*cs*0.5),
                      mat("Cloud", "#FFFFFF", rough=1.0, sss=0.7), disp=0.12)
    # floating dust motes in light
    for i in range(160):
        x,y,z = rng.uniform(-3,3), rng.uniform(-2,3), rng.uniform(0.2,3.2)
        d = ellipsoid("Dust", (x,y,z), (0.008,0.008,0.008),
                      mat("Dust", "#FFF3D6", rough=0.4, emission="#FFE9B8"), seg=8)
        d.visible_shadow = False
    # volumetric light shafts: low-density volume + sun through canopy gaps
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0,2.5,2.6))
    vol = bpy.context.object; vol.name = "LightShaftVolume"; vol.scale = (9,8,5.2)
    vm = bpy.data.materials.new("ShaftVolume"); vm.use_nodes = True
    nt = vm.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vs = nt.nodes.new("ShaderNodeVolumeScatter")
    vs.inputs["Color"].default_value = rgb("#FFE8C4"); vs.inputs["Density"].default_value = 0.0011
    vs.inputs["Anisotropy"].default_value = 0.55
    nt.links.new(vs.outputs["Volume"], out.inputs["Volume"])
    vol.data.materials.append(vm); vol.visible_shadow = False

def build_lights(pal, studio=False):
    def light(name, typ, loc, energy, color, size=3.0, angle=0.6):
        d = bpy.data.lights.new(name, typ); d.energy = energy; d.color = rgb(color)[:3]
        if typ == 'AREA': d.shape = 'DISK'; d.size = size
        if typ == 'SUN': d.angle = angle
        o = bpy.data.objects.new(name, d); bpy.context.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (Vector((0,0,1.3))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
        return o
    light("Sun", 'SUN', (6,-4,9), 2.4 if not studio else 1.2, pal["sun"], angle=0.035)
    light("KeyWarm", 'AREA', (3.4,-4.4,5.2), 260, "#FFD9A8", 3.2)
    light("FillCool", 'AREA', (-4.2,-3.2,2.8), 90, "#CFE4FF", 4.5)
    light("RimWarm", 'AREA', (-1.8,4.6,5.4), 320, "#FFC98A", 2.6)
    light("GroundBounce", 'AREA', (0,-3.6,0.4), 70, "#B9D6A8", 5.5)
    # reflection cards: invisible to camera, visible in cornea/eye reflections
    for loc, rot, col, strength in [((2.5,-5,3.4),(1.2,0,0.4),"#FFF6E0",6),
                                    ((-3,-4.5,2.2),(1.3,0,-0.5),"#DCEEFF",3)]:
        bpy.ops.mesh.primitive_plane_add(size=2.2, location=loc, rotation=rot)
        card = bpy.context.object; card.name = "ReflectCard"
        m = bpy.data.materials.new("ReflectCard"); m.use_nodes = True
        em = m.node_tree.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = rgb(col); em.inputs["Strength"].default_value = strength
        m.node_tree.links.new(em.outputs["Emission"],
                              m.node_tree.nodes["Material Output"].inputs["Surface"])
        card.data.materials.append(m)
        card.visible_camera=False; card.visible_shadow=False; card.visible_diffuse=False; card.visible_transmission=False; card.visible_volume_scatter=False

def compositor(scene):
    scene.use_nodes = True; nt = scene.node_tree; nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare"); glare.glare_type = 'FOG_GLOW'
    glare.quality = 'HIGH'; glare.threshold = 1.1; glare.mix = -0.35; glare.size = 7
    lens = nt.nodes.new("CompositorNodeLensdist")
    lens.use_projector = False
    try:
        lens.inputs["Dispersion"].default_value = 0.004
    except Exception:
        pass
    grade = nt.nodes.new("CompositorNodeColorBalance")
    grade.lift = (0.995,0.99,1.01); grade.gamma = (1.0,1.0,1.0); grade.gain = (1.04,1.015,0.985)
    # vignette
    mask = nt.nodes.new("CompositorNodeEllipseMask")
    mask.width = 0.92; mask.height = 0.78; mask.rotation = 0
    blur = nt.nodes.new("CompositorNodeBlur"); blur.size_x = 220; blur.size_y = 220
    inv = nt.nodes.new("CompositorNodeInvert")
    mixv = nt.nodes.new("CompositorNodeMixRGB"); mixv.blend_type = 'MULTIPLY'
    mixv.inputs[0].default_value = 0.32
    # film grain
    noise = nt.nodes.new("CompositorNodeTexNoise") if hasattr(bpy.types,"CompositorNodeTexNoise") else None
    out = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], lens.inputs["Image"])
    nt.links.new(lens.outputs["Image"], grade.inputs["Image"])
    nt.links.new(mask.outputs["Mask"], blur.inputs["Image"])
    nt.links.new(blur.outputs["Image"], inv.inputs["Color"])
    nt.links.new(grade.outputs["Image"], mixv.inputs[1])
    nt.links.new(inv.outputs["Color"], mixv.inputs[2])
    nt.links.new(mixv.outputs["Image"], out.inputs["Image"])

def camera(loc, target, lens=50, fstop=2.8, name="Camera"):
    d = bpy.data.cameras.new(name); d.lens = lens
    d.dof.use_dof = True; d.dof.aperture_fstop = fstop
    d.dof.focus_distance = (Vector(target)-Vector(loc)).length
    o = bpy.data.objects.new(name, d); bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    bpy.context.scene.camera = o
    return o

TIERS = {  # Draft = iteration only, never delivered. Hero = default.
 # Hero rebalanced 2026-12-22 after CI measured hero_wide at 71:38
 # (1920x1080, cap 192, threshold 0.025) and the single 330-min job lost
 # every still. With OIDN albedo+normal denoising, threshold 0.05 / cap 128
 # is the A/B candidate: adaptive sampling stops far earlier in flat areas
 # while fur/eye detail keeps sampling. Motion blur stays ON for animated
 # shots per the addendum; stills may pass --no-motion-blur (pose is static,
 # deformation blur on fur is pure cost there). A/B stills must confirm no
 # visible loss before the quality gate scores them.
 "draft":  dict(res=(960,540),   samples=24,  bounces=4,  motion_blur=False, threshold=0.08),
 "hero":   dict(res=(1920,1080), samples=128, bounces=8,  motion_blur=True,  threshold=0.05),
 "hero4k": dict(res=(3840,2160), samples=128, bounces=8,  motion_blur=True,  threshold=0.05),
}

def setup_render(scene, tier):
    t = TIERS[tier]
    scene.render.engine = 'CYCLES'
    c = scene.cycles
    c.samples = t["samples"]; c.use_adaptive_sampling = True
    c.adaptive_threshold = t["threshold"]; c.adaptive_min_samples = 16
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.max_bounces = t["bounces"]; c.diffuse_bounces = 6; c.glossy_bounces = 8
    c.transmission_bounces = 8; c.transparent_max_bounces = 12; c.volume_bounces = 4
    c.caustics_reflective = False; c.caustics_refractive = False  # no visible gain here, large cost
    c.blur_glossy = 1.0; c.sample_clamp_indirect = 8.0
    c.use_light_tree = True
    c.volume_step_rate = 4.0; c.volume_preview_step_rate = 16.0
    try:
        c.hair_shape = 'RIBBONS'; c.hair_subdivisions = 1
    except Exception: pass
    scene.render.resolution_x, scene.render.resolution_y = t["res"]
    scene.render.resolution_percentage = 100
    scene.render.use_motion_blur = t["motion_blur"]
    scene.render.motion_blur_shutter = 0.35
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -0.65
    scene.render.image_settings.file_format = 'PNG'
    scene.render.film_transparent = False
    return t

def bake_dynamics(scene):
    """Bake cloth scarf + hair dynamics caches (stable, resumable)."""
    scene.frame_set(1)
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type == 'CLOTH':
                mod.point_cache.frame_start = 1; mod.point_cache.frame_end = 24
                bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True)
                bpy.context.view_layer.objects.active = obj
                try: bpy.ops.ptcache.bake(bake=True)
                except Exception as e: print("CLOTH_BAKE_WARN", e, flush=True)
    scene.frame_set(16)  # settled cloth + idle sway pose

def build_scene(kind, tier):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end, scene.render.fps = 1, 96, 24
    pal = COLOR_SCRIPT[kind]
    studio = kind in ("turnaround","expressions")
    build_world(pal, studio=studio)
    build_lights(pal, studio=studio)
    if kind == "hero_wide":
        build_zaatar(expr="happy")
        camera((2.6,-6.4,2.0), (0,0,1.25), lens=42, fstop=3.2)
    elif kind == "hero_close":
        build_zaatar(expr="happy")
        camera((1.3,-4.1,2.1), (0,-0.1,1.66), lens=55, fstop=4.0)
    elif kind == "turnaround":
        for i,(yaw,label) in enumerate([(0,"front"),(math.radians(35),"three_quarter"),
                                        (math.radians(90),"side"),(math.radians(180),"back")]):
            build_zaatar(origin=(-3.0+i*2.0,0,0), yaw=yaw, expr="neutral", fur_scale=0.45, name=f"Zaatar_{label}")
        camera((0,-11.5,1.8), (0,0,1.2), lens=50, fstop=8)
    elif kind == "expressions":
        exprs = ["happy","surprised","sad","laugh","viseme_A","viseme_E","viseme_O","viseme_MBP"]
        for i,e in enumerate(exprs):
            build_zaatar(origin=(-3.85+(i%4)*2.55, 0, 2.55 if i<4 else 0), expr=e,
                          fur_scale=0.2, name=f"Zaatar_{e}")
        camera((0,-12.5,2.7), (0,0,2.4), lens=50, fstop=8)
    compositor(scene)
    setup_render(scene, tier)
    return scene

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", required=True, choices=list(COLOR_SCRIPT))
    ap.add_argument("--tier", default="hero", choices=list(TIERS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=0)
    ap.add_argument("--threshold", type=float, default=0.0,
                    help="override adaptive noise threshold (A/B evaluation)")
    ap.add_argument("--no-motion-blur", action="store_true",
                    help="stills only: static pose, skip deformation blur cost")
    ap.add_argument("--skip-bake", action="store_true")
    ap.add_argument("--res-scale", type=float, default=1.0)
    ap.add_argument("--hide", default="", help="profiling: comma names volume,fur,dust")
    argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    args = ap.parse_args(argv)
    t0 = time.time()
    scene = build_scene(args.kind, args.tier)
    if args.samples: scene.cycles.samples = args.samples
    if args.threshold: scene.cycles.adaptive_threshold = args.threshold
    if args.no_motion_blur: scene.render.use_motion_blur = False
    scene.render.resolution_x = int(scene.render.resolution_x*args.res_scale)
    scene.render.resolution_y = int(scene.render.resolution_y*args.res_scale)
    for tag in [t for t in args.hide.split(",") if t]:
        for o in bpy.data.objects:
            if tag=="volume" and o.name=="LightShaftVolume": o.hide_render=True
            if tag=="comp": scene.use_nodes=False
            if tag=="dust" and o.name.startswith("Dust"): o.hide_render=True
            if tag=="fur":
                for m in o.modifiers:
                    if m.type=='PARTICLE_SYSTEM': m.show_render=False
    print('HERO_PHASE built', round(time.time()-t0,1), flush=True)
    if not args.skip_bake: bake_dynamics(scene)
    print('HERO_PHASE baked', round(time.time()-t0,1), flush=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    scene.render.filepath = args.out
    build_s = time.time()-t0
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    render_s = time.time()-t1
    info = {"kind":args.kind,"tier":args.tier,
            "res":[scene.render.resolution_x, scene.render.resolution_y],
            "samples":scene.cycles.samples,
            "threshold":scene.cycles.adaptive_threshold,
            "motion_blur":scene.render.use_motion_blur,
            "build_s":round(build_s,2),
            "render_s":round(render_s,2),"out":args.out}
    print("HERO_RESULT", json.dumps(info), flush=True)
    with open(args.out+".json","w") as f: json.dump(info,f,indent=2)
    return 0

if __name__ == "__main__":
    try: sys.exit(main())
    except Exception:
        import traceback; traceback.print_exc(); os._exit(1)
