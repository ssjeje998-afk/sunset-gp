#!/usr/bin/env python3
"""make_sportscar.py — build an original low-poly SPORTS CAR in Blender
and export it as game/assets/sportscar.glb.

Everything here is OUR OWN creation: the car is assembled from Blender
primitives (boxes, cylinders, spheres, torus) by this script — no model
was downloaded, no asset was copied. The script is the authorship record:
re-running it reproduces the same GLB. It follows the proven pipeline of
tools/make_kart.py (same conventions, same node names, same wheel
construction) with a completely new body.

What makes it read as a sports car instead of a kart (the design brief,
not decoration):
- STANCE: low and wide — roofline ~1.0 vs the kart's ~1.5 with driver,
  body 4.9 long / 2.0 wide, wheels pushed to the corners (wheelbase 3.1).
- PROPORTIONS: long sculpted hood, glass canopy set BACK over the rear
  axle line, short rear deck — a GT silhouette, not a tub with a driver.
- RIMS: big bright multi-spoke rims (hub 0.30 vs the kart's 0.24) with a
  metal rim lip, low-profile look.
- LIGHT SIGNATURE: full-width LED light bar up front, full-width red
  taillight bar at the rear, cyan neon underglow strip — the car reads at
  dusk, which is when this game is set.
- LIVERY: centre stripes over hood and rear deck, black splitter /
  skirts / diffuser, GT wing on struts.

Conventions (must match the game's Three.js car):
- forward = +X (Blender), up = +Z (Blender) -> +X forward, +Y up in glTF.
- origin at ground centre (wheels touch z=0).
- size ~4.9 long, ~2.05 wide, wheel radius 0.42 (same as the old box car
  and the kart, so the game's wheel-spin math is unchanged).
- named nodes the game wires up: Body, WheelFL/FR/RL/RR, SteerFL/SteerFR.
- material named "Paint" is re-coloured per car at runtime.

Run: blender --background --python tools/make_sportscar.py
"""
import os
import bpy
import math

OUT = "/home/hatch/workspace/makefun-racing-game/sunset-gp-3d/game/assets/sportscar.glb"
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
HUB = mat("Hub", (0.78, 0.78, 0.80), metallic=0.85, roughness=0.25)
WHITE = mat("White", (0.96, 0.96, 0.94), roughness=0.4)
LAMP = mat("Lamp", (1.0, 0.95, 0.69), emissive=(1.0, 0.87, 0.42), emissive_strength=1.6)
TAIL = mat("Tail", (0.55, 0.02, 0.02), emissive=(1.0, 0.05, 0.08), emissive_strength=1.6)
SEAT = mat("Seat", (0.08, 0.08, 0.10), roughness=0.9)
METAL = mat("Metal", (0.65, 0.65, 0.68), metallic=0.85, roughness=0.3)
NEON = mat("Neon", (0.0, 0.9, 1.0), emissive=(0.0, 0.85, 1.0), emissive_strength=2.0)

# ---- helpers ----
root = bpy.data.objects.new("Sportscar", None)
bpy.context.collection.objects.link(root)

def _finish(obj, parent=None, bevel=None):
    bpy.context.view_layer.objects.active = obj
    if bevel:
        mod = obj.modifiers.new("bev", 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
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

def torus(name, loc, major, minor, material, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=24, minor_segments=8,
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

# ---- underglow: cyan neon strip under the floor, reads at dusk ----
box("Underglow", (0, 0, 0.12), (4.4, 1.7, 0.06), NEON)

# ---- body: low, wide GT silhouette (forward +X, up +Z) ----
# Main lower body + wider rear deck (haunches over the rear wheels).
box("BodyMain", (0.1, 0, 0.48), (4.7, 1.95, 0.34), PAINT, bevel=0.10)
box("RearDeck", (-1.55, 0, 0.55), (1.7, 2.02, 0.30), PAINT, bevel=0.08)
# Sculpted hood: long, low, narrowing toward the nose.
tapered_box("Hood", (1.55, 0, 0.55), (1.9, 1.70, 0.22), taper_y=0.62, taper_z=0.75, material=PAINT, bevel=0.05)
# Front bumper / nose, tucked low.
tapered_box("Nose", (2.28, 0, 0.38), (0.45, 1.85, 0.28), taper_y=0.85, taper_z=0.9, material=PAINT, bevel=0.04)
# Glass canopy set back over the rear half, tapering forward; paint roof
# panel on top so it reads as a car, not a glass bubble.
tapered_box("Canopy", (-0.35, 0, 0.80), (1.75, 1.45, 0.42), taper_y=0.68, taper_z=0.62, material=GLASS, bevel=0.06)
box("Roof", (-0.45, 0, 1.00), (1.15, 0.85, 0.05), PAINT, bevel=0.02)

# ---- livery: centre stripes over hood and rear deck ----
box("StripeHood", (1.45, 0, 0.68), (1.7, 0.42, 0.03), WHITE)
box("StripeRear", (-1.65, 0, 0.72), (1.3, 0.42, 0.03), WHITE)
box("StripeRoof", (-0.45, 0, 1.03), (1.1, 0.42, 0.03), WHITE)
# Hood vents.
box("VentL", (1.45, 0.48, 0.66), (0.55, 0.28, 0.04), SEAT)
box("VentR", (1.45, -0.48, 0.66), (0.55, 0.28, 0.04), SEAT)

# ---- aero: splitter, skirts, diffuser, GT wing ----
box("Splitter", (2.32, 0, 0.18), (0.45, 2.05, 0.08), SEAT)
box("SkirtL", (0, 1.0, 0.30), (3.5, 0.12, 0.18), SEAT)
box("SkirtR", (0, -1.0, 0.30), (3.5, 0.12, 0.18), SEAT)
box("Diffuser", (-2.38, 0, 0.22), (0.35, 1.8, 0.12), SEAT, rot=(0, -0.3, 0))
for i, y in enumerate((-0.5, 0.0, 0.5)):
    box(f"DiffFin{i}", (-2.42, y, 0.24), (0.3, 0.05, 0.22), METAL, rot=(0, -0.3, 0))
# GT wing on swan-neck struts, slight rake.
box("Wing", (-2.32, 0, 1.08), (0.42, 2.0, 0.06), PAINT, bevel=0.02, rot=(0, 0.12, 0))
box("WingEndL", (-2.32, 1.0, 1.08), (0.44, 0.05, 0.34), PAINT, rot=(0, 0.12, 0))
box("WingEndR", (-2.32, -1.0, 1.08), (0.44, 0.05, 0.34), PAINT, rot=(0, 0.12, 0))
box("WingStrutL", (-2.28, 0.45, 0.82), (0.09, 0.09, 0.5), SEAT)
box("WingStrutR", (-2.28, -0.45, 0.82), (0.09, 0.09, 0.5), SEAT)

# ---- light signature ----
# Full-width LED bar up front + black intakes below it.
box("LightBarF", (2.46, 0, 0.58), (0.06, 1.65, 0.10), LAMP)
box("IntakeL", (2.42, 0.62, 0.36), (0.08, 0.42, 0.14), SEAT)
box("IntakeR", (2.42, -0.62, 0.36), (0.08, 0.42, 0.14), SEAT)
# Full-width red taillight bar at the rear.
box("LightBarR", (-2.46, 0, 0.62), (0.06, 1.8, 0.12), TAIL)
# Mirrors + exhausts.
box("MirrorL", (0.35, 1.02, 0.88), (0.12, 0.08, 0.16), PAINT)
box("MirrorR", (0.35, -1.02, 0.88), (0.12, 0.08, 0.16), PAINT)
cyl("ExhaustL", (-2.48, 0.30, 0.40), 0.09, 0.30, METAL, rot=(0, math.pi / 2, 0))
cyl("ExhaustR", (-2.48, -0.30, 0.40), 0.09, 0.30, METAL, rot=(0, math.pi / 2, 0))

# ---- wheels: big bright rims, same construction as the kart ----
# The rim must read from the SIDE of the car: the tyre is a solid cylinder,
# so anything centred on the axle is hidden inside it. The spokes and the
# rim lip therefore sit on the OUTBOARD face of the tyre (side = +1 for the
# left wheels, -1 for the right), 0.02 proud of the sidewall, bright metal
# against the dark tyre. The hub barrel (0.38 deep vs the tyre's 0.36) is
# proud on both faces and ties the rim together.
def make_wheel(name, loc, side):
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.42, depth=0.36,
                                        location=loc, rotation=(math.pi / 2, 0, 0))
    tire = bpy.context.active_object
    tire.name = name + "_tire"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    tire.data.materials.append(TIRE)
    parts.append(tire)
    # Bigger hub than the kart (0.30 vs 0.24): low-profile sports rim.
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.30, depth=0.38,
                                        location=loc, rotation=(math.pi / 2, 0, 0))
    hub = bpy.context.active_object
    hub.name = name + "_hub"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    hub.data.materials.append(HUB)
    parts.append(hub)
    # Bright rim lip: torus around the hub, on the outboard face.
    rim_y = loc[1] + side * 0.20
    bpy.ops.mesh.primitive_torus_add(major_radius=0.32, minor_radius=0.03,
                                     major_segments=24, minor_segments=8,
                                     location=(loc[0], rim_y, loc[2]),
                                     rotation=(math.pi / 2, 0, 0))
    lip = bpy.context.active_object
    lip.name = name + "_lip"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    lip.data.materials.append(HUB)
    parts.append(lip)
    for i in range(5):
        a = (i / 5.0) * math.pi * 2
        # Spokes stay inside the tyre radius (0.42): length 0.50 centred
        # at radius 0.13 reaches 0.38 out, 0.12 in (hidden inside the hub).
        dx = math.cos(a) * 0.13
        dz = math.sin(a) * 0.13
        bpy.ops.mesh.primitive_cube_add(
            location=(loc[0] + dx, rim_y, loc[2] + dz), rotation=(0, -a, 0))
        sp = bpy.context.active_object
        sp.name = f"{name}_spoke{i}"
        sp.dimensions = (0.50, 0.05, 0.12)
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

FL = (1.55, 0.98, 0.42)
FR = (1.55, -0.98, 0.42)
RL = (-1.55, 0.98, 0.42)
RR = (-1.55, -0.98, 0.42)
sfl = steer_empty("SteerFL", FL)
sfr = steer_empty("SteerFR", FR)
wfl = make_wheel("WheelFL", FL, +1)
wfr = make_wheel("WheelFR", FR, -1)
wrl = make_wheel("WheelRL", RL, +1)
wrr = make_wheel("WheelRR", RR, -1)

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
