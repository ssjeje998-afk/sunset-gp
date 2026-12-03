#!/usr/bin/env python3
"""make_kart.py — build an original low-poly open-wheel kart in Blender
and export it as game/assets/kart.glb.

Everything here is OUR OWN creation: the kart is assembled from Blender
primitives (boxes, cylinders, spheres, torus) by this script — no model
was downloaded, no asset was copied. The script is the authorship record:
re-running it reproduces the same GLB.

Conventions (must match the game's Three.js car):
- forward = +X (Blender), up = +Z (Blender) -> +X forward, +Y up in glTF.
- origin at ground centre (wheels touch z=0).
- size ~4.6 long, ~2.0 wide, wheel radius 0.42 (same as the old box car).
- named nodes the game wires up: Body, WheelFL/FR/RL/RR, SteerFL/SteerFR.
- material named "Paint" is re-coloured per car at runtime.

Run: blender --background --python tools/make_kart.py
"""
import os
import bpy
import math

OUT = "/home/hatch/workspace/makefun-racing-game/sunset-gp-3d/game/assets/kart.glb"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

# ---- clean scene ----
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ---- materials ----
def mat(name, color, metallic=0.0, roughness=0.5, emissive=None, emissive_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emissive is not None:
        bsdf.inputs["Emission Color"].default_value = (*emissive, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emissive_strength
    return m

PAINT = mat("Paint", (1.0, 0.48, 0.10), metallic=0.25, roughness=0.35)
GLASS = mat("DarkGlass", (0.08, 0.11, 0.18), metallic=0.6, roughness=0.15)
TIRE = mat("Tire", (0.05, 0.05, 0.05), roughness=0.95)
HUB = mat("Hub", (0.53, 0.53, 0.53), metallic=0.7, roughness=0.4)
WHITE = mat("White", (0.96, 0.96, 0.94), roughness=0.4)
LAMP = mat("Lamp", (1.0, 0.95, 0.69), emissive=(1.0, 0.87, 0.42), emissive_strength=0.9)
SEAT = mat("Seat", (0.10, 0.10, 0.12), roughness=0.9)
METAL = mat("Metal", (0.65, 0.65, 0.68), metallic=0.85, roughness=0.3)
SUIT = mat("Suit", (0.92, 0.92, 0.92), roughness=0.6)

# ---- helpers ----
root = bpy.data.objects.new("Kart", None)
bpy.context.collection.objects.link(root)

def _finish(obj, parent=None, bevel=None):
    bpy.context.view_layer.objects.active = obj
    if bevel:
        mod = obj.modifiers.new("bev", 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    # root and Body sit at the origin with identity transform, so direct
    # parenting keeps world transforms.
    obj.parent = parent if parent is not None else root
    return obj

def box(name, loc, size, material, bevel=None, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    return _finish(o, parent, bevel)

def cyl(name, loc, radius, depth, material, rot=(0, 0, 0), vertices=20, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth,
                                        location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(material)
    return _finish(o, parent)

def sphere(name, loc, radius, material, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=radius, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(material)
    return _finish(o, parent)

def torus(name, loc, major, minor, material, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=20, minor_segments=8,
                                     location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(material)
    return _finish(o, parent)

def tapered_box(name, loc, size, taper_y, taper_z, material, bevel=None, parent=None):
    """Box whose +X face is scaled in Y and Z (a nose that narrows forward)."""
    import bmesh
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)  # verts at +/-0.5
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
        if v.co.x > 0:  # front face: taper
            v.co.y *= taper_y
            v.co.z *= taper_z
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(o)
    o.location = loc
    mesh.materials.append(material)
    return _finish(o, parent, bevel)

# ---- chassis & body (forward +X, up +Z) ----
box("Floor", (0, 0, 0.28), (4.4, 1.6, 0.12), SEAT)
box("BodyMain", (-0.35, 0, 0.72), (2.7, 1.45, 0.5), PAINT, bevel=0.12)
tapered_box("Nose", (1.85, 0, 0.60), (1.7, 1.05, 0.36), taper_y=0.45, taper_z=0.7, material=PAINT, bevel=0.06)
box("Cockpit", (-0.35, 0, 0.99), (1.7, 1.0, 0.08), GLASS)
box("SidePodL", (-0.55, 0.82, 0.62), (1.9, 0.34, 0.42), PAINT, bevel=0.08)
box("SidePodR", (-0.55, -0.82, 0.62), (1.9, 0.34, 0.42), PAINT, bevel=0.08)
box("Stripe", (0.1, 0, 1.0), (4.0, 0.5, 0.03), WHITE)
box("Fin", (-1.25, 0, 1.18), (1.1, 0.06, 0.55), PAINT, bevel=0.03)
box("Diffuser", (-2.28, 0, 0.30), (0.35, 1.5, 0.14), SEAT, rot=(0, -0.35, 0))
for i, y in enumerate((-0.5, 0.0, 0.5)):
    box(f"DiffFin{i}", (-2.32, y, 0.32), (0.3, 0.05, 0.22), METAL, rot=(0, -0.35, 0))

# ---- driver ----
box("SeatBack", (-1.05, 0, 1.08), (0.18, 0.9, 0.75), SEAT, rot=(0, -0.28, 0))
box("DriverTorso", (-0.45, 0, 1.18), (0.55, 0.75, 0.5), SUIT, bevel=0.08)
sphere("Helmet", (-0.28, 0, 1.52), 0.30, WHITE)
box("Visor", (0.0, 0, 1.52), (0.1, 0.5, 0.2), GLASS)
torus("SteerWheel", (0.32, 0, 1.18), 0.23, 0.035, SEAT, rot=(0, 1.1, 0))
cyl("SteerCol", (0.18, 0, 1.05), 0.035, 0.45, SEAT, rot=(0, 1.1, 0))

# ---- wings ----
box("FrontWing", (2.62, 0, 0.34), (0.55, 2.15, 0.07), PAINT, bevel=0.02)
box("FrontWingEndL", (2.62, 1.08, 0.55), (0.55, 0.06, 0.45), PAINT)
box("FrontWingEndR", (2.62, -1.08, 0.55), (0.55, 0.06, 0.45), PAINT)
box("RearWing", (-2.25, 0, 1.5), (0.42, 2.05, 0.07), PAINT, bevel=0.02)
box("RearWingEndL", (-2.25, 1.03, 1.5), (0.42, 0.06, 0.62), PAINT)
box("RearWingEndR", (-2.25, -1.03, 1.5), (0.42, 0.06, 0.62), PAINT)
box("WingStrutL", (-2.25, 0.5, 1.2), (0.09, 0.09, 0.55), SEAT)
box("WingStrutR", (-2.25, -0.5, 1.2), (0.09, 0.09, 0.55), SEAT)

# ---- details ----
cyl("ExhaustL", (-2.38, 0.28, 0.88), 0.09, 0.34, METAL, rot=(0, math.pi / 2, 0))
cyl("ExhaustR", (-2.38, -0.28, 0.88), 0.09, 0.34, METAL, rot=(0, math.pi / 2, 0))
box("HeadlampL", (2.72, 0.45, 0.62), (0.06, 0.3, 0.16), LAMP)
box("HeadlampR", (2.72, -0.45, 0.62), (0.06, 0.3, 0.16), LAMP)
box("MirrorL", (0.35, 0.88, 1.22), (0.1, 0.06, 0.14), PAINT)
box("MirrorR", (0.35, -0.88, 1.22), (0.1, 0.06, 0.14), PAINT)

# ---- wheels ----
def make_wheel(name, loc):
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.42, depth=0.36,
                                        location=loc, rotation=(math.pi / 2, 0, 0))
    tire = bpy.context.active_object
    tire.name = name + "_tire"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    tire.data.materials.append(TIRE)
    parts.append(tire)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.24, depth=0.38,
                                        location=loc, rotation=(math.pi / 2, 0, 0))
    hub = bpy.context.active_object
    hub.name = name + "_hub"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    hub.data.materials.append(HUB)
    parts.append(hub)
    for i in range(5):
        a = (i / 5.0) * math.pi * 2
        # Spokes must stay inside the tyre radius (0.42): length 0.50 centred
        # at radius 0.15 reaches 0.40 out, 0.10 in (hidden inside the hub).
        dx = math.cos(a) * 0.15
        dz = math.sin(a) * 0.15
        bpy.ops.mesh.primitive_cube_add(
            location=(loc[0] + dx, loc[1], loc[2] + dz), rotation=(0, -a, 0))
        sp = bpy.context.active_object
        sp.name = f"{name}_spoke{i}"
        sp.dimensions = (0.50, 0.10, 0.12)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        sp.data.materials.append(HUB)
        parts.append(sp)
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = tire
    bpy.ops.object.join()
    wheel = bpy.context.active_object
    wheel.name = name
    wheel.parent = root
    return wheel

def steer_empty(name, loc):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = 'PLAIN_AXES'
    e.location = loc
    bpy.context.collection.objects.link(e)
    e.parent = root
    return e

FL = (1.45, 0.98, 0.42)
FR = (1.45, -0.98, 0.42)
RL = (-1.45, 0.98, 0.42)
RR = (-1.45, -0.98, 0.42)
sfl = steer_empty("SteerFL", FL)
sfr = steer_empty("SteerFR", FR)
wfl = make_wheel("WheelFL", FL)
wfr = make_wheel("WheelFR", FR)
wrl = make_wheel("WheelRL", RL)
wrr = make_wheel("WheelRR", RR)

# Parent front wheels to their steer pivots, keeping world transforms.
for wheel, pivot in ((wfl, sfl), (wfr, sfr)):
    bpy.ops.object.select_all(action='DESELECT')
    wheel.select_set(True)
    pivot.select_set(True)
    bpy.context.view_layer.objects.active = pivot
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)

# Body group (for roll/pitch): parent the body parts under one empty.
body = bpy.data.objects.new("Body", None)
bpy.context.collection.objects.link(body)
body.parent = root
for o in list(root.children):
    if o.name in ("SteerFL", "SteerFR", "WheelRL", "WheelRR", "Body"):
        continue
    o.parent = body

# ---- export ----
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True)
print("EXPORTED", OUT)
