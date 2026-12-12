import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear default scene completely
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.curves]:
    for item in collection:
        collection.remove(item)

bpy.context.scene.cursor.location = (0, 0, 0)

# Cabinet Door Parametric Dimensions (Meters)
WIDTH = 0.45        # 45 cm narrow width
HEIGHT = 1.80       # 180 cm tall height
THICKNESS = 0.018   # 1.8 cm slim profile depth

# Create main door mesh and object
mesh = bpy.data.meshes.new("IKEA_Cabinet_Door")
door_obj = bpy.data.objects.new("IKEA_Cabinet_Door", mesh)
bpy.context.collection.objects.link(door_obj)

bpy.context.view_layer.objects.active = door_obj
door_obj.select_set(True)

# Build main door slab in BMesh
bm = bmesh.new()

half_w = WIDTH / 2.0
half_t = THICKNESS / 2.0

# 8 Corner vertices of the rectangular slab
verts_co = [
    Vector((-half_w, -half_t, 0.0)),
    Vector(( half_w, -half_t, 0.0)),
    Vector(( half_w,  half_t, 0.0)),
    Vector((-half_w,  half_t, 0.0)),
    Vector((-half_w, -half_t, HEIGHT)),
    Vector(( half_w, -half_t, HEIGHT)),
    Vector(( half_w,  half_t, HEIGHT)),
    Vector((-half_w,  half_t, HEIGHT)),
]

bm_verts = [bm.verts.new(co) for co in verts_co]

faces_idx = [
    (0, 1, 2, 3), # Bottom (-Z)
    (4, 7, 6, 5), # Top (+Z)
    (0, 4, 5, 1), # Back (-Y)
    (2, 6, 7, 3), # Front (+Y)
    (0, 3, 7, 4), # Left (-X)
    (1, 5, 6, 2), # Right (+X)
]

for f_idx in faces_idx:
    bm.faces.new([bm_verts[i] for i in f_idx])

bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

# Create European 35mm Hinge Pocket Cutters (Back Face detailing)
hinge_z_positions = [0.12, HEIGHT / 2.0, HEIGHT - 0.12]
hinge_x = -half_w + 0.0225  # Standard 22.5 mm center offset from edge
hinge_radius = 0.0175       # 35 mm cup diameter
hinge_depth = 0.0125        # 12.5 mm depth

cutters_bm = bmesh.new()

for hz in hinge_z_positions:
    # Main hinge cup cylinder cutter
    matrix_cup = Matrix.Translation((hinge_x, -half_t + hinge_depth / 2.0, hz)) @ Matrix.Rotation(math.pi / 2.0, 4, 'X')
    bmesh.ops.create_cone(
        cutters_bm,
        cap_ends=True,
        cap_tris=False,
        segments=32,
        radius1=hinge_radius,
        radius2=hinge_radius,
        depth=hinge_depth + 0.002,
        matrix=matrix_cup
    )
    # Screw mounting pilot hole cutters flanking each hinge cup
    for screw_z_offset in [-0.0225, 0.0225]:
        matrix_screw = Matrix.Translation((hinge_x + 0.0095, -half_t + 0.004, hz + screw_z_offset)) @ Matrix.Rotation(math.pi / 2.0, 4, 'X')
        bmesh.ops.create_cone(
            cutters_bm,
            cap_ends=True,
            cap_tris=False,
            segments=12,
            radius1=0.0025,
            radius2=0.0025,
            depth=0.010,
            matrix=matrix_screw
        )

# Create soft rubber corner bumper pads on back face
bumper_bm = bmesh.new()
bumper_radius = 0.0045
bumper_thick = 0.0015
bumper_margin_x = 0.022
bumper_margin_z = 0.022

bumper_coords = [
    (-half_w + bumper_margin_x, -half_t - bumper_thick / 2.0, bumper_margin_z),
    ( half_w - bumper_margin_x, -half_t - bumper_thick / 2.0, bumper_margin_z),
    (-half_w + bumper_margin_x, -half_t - bumper_thick / 2.0, HEIGHT - bumper_margin_z),
    ( half_w - bumper_margin_x, -half_t - bumper_thick / 2.0, HEIGHT - bumper_margin_z),
]

for bx, by, bz in bumper_coords:
    mat_b = Matrix.Translation((bx, by, bz)) @ Matrix.Rotation(math.pi / 2.0, 4, 'X')
    bmesh.ops.create_cone(
        bumper_bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=bumper_radius,
        radius2=bumper_radius * 0.85,
        depth=bumper_thick,
        matrix=mat_b
    )

# Assign main door bmesh geometry
bm.to_mesh(mesh)
bm.free()

# Convert cutter bmesh to temp object for boolean cutout
cutter_mesh = bpy.data.meshes.new("Hinge_Cutters")
cutters_bm.to_mesh(cutter_mesh)
cutters_bm.free()

cutter_obj = bpy.data.objects.new("Hinge_Cutters", cutter_mesh)
bpy.context.collection.objects.link(cutter_obj)

# Convert bumper bmesh to temp object
bumper_mesh = bpy.data.meshes.new("Bumpers")
bumper_bm.to_mesh(bumper_mesh)
bumper_bm.free()

bumper_obj = bpy.data.objects.new("Bumpers", bumper_mesh)
bpy.context.collection.objects.link(bumper_obj)

# Execute Boolean cutout for back hinge recesses
bool_mod = door_obj.modifiers.new(name="HingeCutout", type='BOOLEAN')
bool_mod.operation = 'DIFFERENCE'
bool_mod.solver = 'FLOAT'
bool_mod.object = cutter_obj

vcount_pre = len(door_obj.data.vertices)
bpy.ops.object.modifier_apply(modifier=bool_mod.name)

# Remove cutter helper object
bpy.data.objects.remove(cutter_obj, do_unlink=True)

# Join corner bumper details into main panel object
door_obj.select_set(True)
bumper_obj.select_set(True)
bpy.context.view_layer.objects.active = door_obj
bpy.ops.object.join()

# Add Bevel Modifier for modern crisp finished edges
bevel_mod = door_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
bevel_mod.width = 0.0015     # 1.5 mm subtle corner edge radius
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(40)
bevel_mod.miter_outer = 'MITER_ARC'

bpy.ops.object.modifier_apply(modifier=bevel_mod.name)

# Shade smooth for sleek high-gloss finish
bpy.ops.object.shade_smooth()

# Center origin to door center for balanced rotation viewing
door_obj.location = Vector((0.0, 0.0, 0.0))
door_obj.data.update()
