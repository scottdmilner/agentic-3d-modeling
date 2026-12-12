import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing objects in scene safely
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)


# Material helper
def create_material(name, color, roughness=0.35):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


# Materials: Wood top, Dark frame & legs
mat_wood = create_material("Wood_Top", (0.36, 0.19, 0.08, 1.0), roughness=0.35)
mat_dark = create_material(
    "Dark_Legs_Shelf", (0.04, 0.04, 0.045, 1.0), roughness=0.4
)

# Table Dimensions
table_height = 0.55
top_size = 0.46
top_thick = 0.024
top_z = table_height - top_thick / 2

# 1. TABLETOP (Wood)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, top_z))
top = bpy.context.active_object
top.name = "Tabletop"
top.scale = (top_size, top_size, top_thick)
bpy.ops.object.transform_apply(scale=True)
top.data.materials.append(mat_wood)

mod_bev = top.modifiers.new(name="Bevel", type="BEVEL")
mod_bev.width = 0.003
mod_bev.segments = 3

# 2. UNDER-TOP APRON / FRAME (Dark)
apron_size = 0.37
apron_thick = 0.020
apron_z = table_height - top_thick - apron_thick / 2
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, apron_z))
apron = bpy.context.active_object
apron.name = "Apron"
apron.scale = (apron_size, apron_size, apron_thick)
bpy.ops.object.transform_apply(scale=True)
apron.data.materials.append(mat_dark)

mod_bev_a = apron.modifiers.new(name="Bevel", type="BEVEL")
mod_bev_a.width = 0.002
mod_bev_a.segments = 2

# 3. SLENDER ANGLED LEGS (Splayed Outwards)
leg_top_inset = 0.175
leg_bot_inset = 0.215
leg_top_rad = 0.014
leg_bot_rad = 0.009
z_top = table_height - top_thick
z_bot = 0.005

positions = [(1, 1), (-1, 1), (-1, -1), (1, -1)]

for i, (sx, sy) in enumerate(positions):
    p_top = Vector((sx * leg_top_inset, sy * leg_top_inset, z_top))
    p_bot = Vector((sx * leg_bot_inset, sy * leg_bot_inset, z_bot))

    mesh = bpy.data.meshes.new(f"LegMesh_{i}")
    leg_obj = bpy.data.objects.new(f"Leg_{i}", mesh)
    bpy.context.scene.collection.objects.link(leg_obj)

    bm = bmesh.new()
    r_t = leg_top_rad
    r_b = leg_bot_rad

    v_top = [
        bm.verts.new(p_top + Vector((r_t, r_t, 0))),
        bm.verts.new(p_top + Vector((-r_t, r_t, 0))),
        bm.verts.new(p_top + Vector((-r_t, -r_t, 0))),
        bm.verts.new(p_top + Vector((r_t, -r_t, 0))),
    ]
    v_bot = [
        bm.verts.new(p_bot + Vector((r_b, r_b, 0))),
        bm.verts.new(p_bot + Vector((-r_b, r_b, 0))),
        bm.verts.new(p_bot + Vector((-r_b, -r_b, 0))),
        bm.verts.new(p_bot + Vector((r_b, -r_b, 0))),
    ]

    bm.faces.new(v_top)
    bm.faces.new(reversed(v_bot))

    for j in range(4):
        jn = (j + 1) % 4
        bm.faces.new([v_top[j], v_top[jn], v_bot[jn], v_bot[j]])

    bm.to_mesh(mesh)
    bm.free()

    leg_obj.data.materials.append(mat_dark)
    bev = leg_obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.002
    bev.segments = 2

    # Feet caps
    bpy.ops.mesh.primitive_cylinder_add(
        radius=r_b * 1.2,
        depth=0.006,
        location=(sx * leg_bot_inset, sy * leg_bot_inset, 0.003),
    )
    glide = bpy.context.active_object
    glide.name = f"Glide_{i}"
    glide.data.materials.append(mat_dark)

# 4. LOWER SHELF (Dark, Near Base)
shelf_height = 0.14
shelf_thick = 0.016

shelf_mesh = bpy.data.meshes.new("ShelfMesh")
shelf_obj = bpy.data.objects.new("Lower_Shelf", shelf_mesh)
bpy.context.scene.collection.objects.link(shelf_obj)

bm = bmesh.new()
s = 0.198
c = 0.022

pts = [
    (s - c, s),
    (-s + c, s),
    (-s, s - c),
    (-s, -s + c),
    (-s + c, -s),
    (s - c, -s),
    (s, -s + c),
    (s, s - c),
]

z_s_top = shelf_height + shelf_thick / 2
z_s_bot = shelf_height - shelf_thick / 2

vt = [bm.verts.new((x, y, z_s_top)) for x, y in pts]
vb = [bm.verts.new((x, y, z_s_bot)) for x, y in pts]

bm.faces.new(vt)
bm.faces.new(reversed(vb))

num_p = len(pts)
for i in range(num_p):
    inxt = (i + 1) % num_p
    bm.faces.new([vt[i], vt[inxt], vb[inxt], vb[i]])

bm.to_mesh(shelf_mesh)
bm.free()

shelf_obj.data.materials.append(mat_dark)
bev_s = shelf_obj.modifiers.new(name="Bevel", type="BEVEL")
bev_s.width = 0.002
bev_s.segments = 2

# 5. SHELF SUPPORT STRETCHERS
rail_thick_x = 0.012
rail_thick_z = 0.016
rail_len = (s - c) * 2

for sy in [1, -1]:
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(
            0,
            sy * (s - 0.011),
            shelf_height - shelf_thick / 2 - rail_thick_z / 2,
        ),
    )
    r = bpy.context.active_object
    r.scale = (rail_len, rail_thick_x, rail_thick_z)
    bpy.ops.object.transform_apply(scale=True)
    r.data.materials.append(mat_dark)
    bvr = r.modifiers.new(name="Bevel", type="BEVEL")
    bvr.width = 0.0015
    bvr.segments = 2

for sx in [1, -1]:
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(
            sx * (s - 0.011),
            0,
            shelf_height - shelf_thick / 2 - rail_thick_z / 2,
        ),
    )
    r = bpy.context.active_object
    r.scale = (rail_thick_x, rail_len, rail_thick_z)
    bpy.ops.object.transform_apply(scale=True)
    r.data.materials.append(mat_dark)
    bvr = r.modifiers.new(name="Bevel", type="BEVEL")
    bvr.width = 0.0015
    bvr.segments = 2
