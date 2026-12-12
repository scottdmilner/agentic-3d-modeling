import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# -----------------------------------------------------------------------------
# 1. SCENE CLEANUP
# -----------------------------------------------------------------------------
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.lights):
        for item in collection:
            collection.remove(item)

clear_scene()
scene_collection = bpy.context.scene.collection

# -----------------------------------------------------------------------------
# 2. MATERIAL CREATION (Robust Blender 5.0 Node Handling)
# -----------------------------------------------------------------------------
def create_material(name, color=(0.1, 0.1, 0.1, 1.0), metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        for inp in bsdf.inputs:
            if inp.name in ("Base Color", "BaseColor"):
                inp.default_value = color
            elif inp.name == "Metallic":
                inp.default_value = metallic
            elif inp.name == "Roughness":
                inp.default_value = roughness
    return mat

# Modern Palette
mat_navy = create_material("Navy_Blue_Lacquer", color=(0.012, 0.025, 0.08, 1.0), metallic=0.05, roughness=0.20)
mat_dark_steel = create_material("Dark_Steel", color=(0.04, 0.04, 0.05, 1.0), metallic=0.9, roughness=0.35)
mat_stainless = create_material("Brushed_Stainless", color=(0.72, 0.74, 0.76, 1.0), metallic=0.95, roughness=0.18)
mat_glass = create_material("Tempered_Glass", color=(0.92, 0.96, 0.98, 1.0), metallic=0.0, roughness=0.05)

# -----------------------------------------------------------------------------
# 3. MESH HELPER FUNCTIONS
# -----------------------------------------------------------------------------
def create_cube_mesh(name, size_x, size_y, size_z):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    matrix = Matrix.Scale(size_x, 4, (1, 0, 0)) @ Matrix.Scale(size_y, 4, (0, 1, 0)) @ Matrix.Scale(size_z, 4, (0, 0, 1))
    bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_cylinder_mesh(name, radius, depth, segments=24, axis='Z'):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_triangles=False, segments=segments,
        radius1=radius, radius2=radius, depth=depth
    )
    if axis == 'X':
        rot = Matrix.Rotation(math.radians(90), 4, 'Y')
        bmesh.ops.transform(bm, matrix=rot, verts=bm.verts)
    elif axis == 'Y':
        rot = Matrix.Rotation(math.radians(-90), 4, 'X')
        bmesh.ops.transform(bm, matrix=rot, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

# -----------------------------------------------------------------------------
# 4. STAIRCASE PARAMETERS
# -----------------------------------------------------------------------------
NUM_STEPS = 15
STEP_WIDTH = 1.20       # Cantilever tread length (X)
STEP_DEPTH = 0.30       # Tread depth (Y)
STEP_THICKNESS = 0.09   # Step thickness (Z)
STEP_RISE = 0.18        # Rise per step
STEP_RUN = 0.27         # Run per step

WALL_SIDE_X = -STEP_WIDTH / 2.0
OUTER_SIDE_X = STEP_WIDTH / 2.0

# Shared Meshes
step_mesh_data = create_cube_mesh("Step_Mesh", STEP_WIDTH, STEP_DEPTH, STEP_THICKNESS)
bracket_mesh_data = create_cube_mesh("Wall_Bracket_Mesh", 0.08, STEP_DEPTH * 0.75, STEP_THICKNESS * 1.2)
pin_mesh_data = create_cylinder_mesh("Standoff_Pin_Mesh", radius=0.02, depth=0.045, segments=24, axis='X')

# -----------------------------------------------------------------------------
# 5. STEP & WALL ANCHOR INSTANTIATION
# -----------------------------------------------------------------------------
for i in range(NUM_STEPS):
    y_pos = i * STEP_RUN
    z_pos = i * STEP_RISE

    # Floating Step Object (Dark Navy Blue)
    step_obj = bpy.data.objects.new(f"Step_{i+1:02d}", step_mesh_data)
    step_obj.location = (0, y_pos, z_pos)
    step_obj.data.materials.append(mat_navy)

    # Bevel Modifier for sleek chamfered edges
    bevel_mod = step_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.004
    bevel_mod.segments = 3

    scene_collection.objects.link(step_obj)

    # Embedded Steel Wall Anchor Bracket
    anchor_obj = bpy.data.objects.new(f"Wall_Anchor_{i+1:02d}", bracket_mesh_data)
    anchor_obj.location = (WALL_SIDE_X - 0.03, y_pos, z_pos)
    anchor_obj.data.materials.append(mat_dark_steel)
    scene_collection.objects.link(anchor_obj)

    # Glass Standoff Pins (Outer floating side)
    for y_offset in [-STEP_DEPTH * 0.25, STEP_DEPTH * 0.25]:
        pin_obj = bpy.data.objects.new(f"Glass_Pin_{i+1:02d}", pin_mesh_data)
        pin_obj.location = (OUTER_SIDE_X + 0.02, y_pos + y_offset, z_pos)
        pin_obj.data.materials.append(mat_stainless)
        scene_collection.objects.link(pin_obj)

# -----------------------------------------------------------------------------
# 6. HIDDEN STRUCTURAL STRINGERS (WALL-SIDE SUPPORT)
# -----------------------------------------------------------------------------
start_y = -STEP_DEPTH / 2.0
end_y = (NUM_STEPS - 1) * STEP_RUN + STEP_DEPTH / 2.0
start_z = -STEP_THICKNESS
end_z = (NUM_STEPS - 1) * STEP_RISE + STEP_THICKNESS

span_y = end_y - start_y
span_z = end_z - start_z
stringer_len = math.sqrt(span_y**2 + span_z**2) + 0.20
stringer_angle = math.atan2(span_z, span_y)

stringer_mesh = create_cube_mesh("Stringer_Mesh", 0.06, stringer_len, 0.30)
stringer_obj = bpy.data.objects.new("Wall_Structural_Stringer", stringer_mesh)
stringer_obj.location = (WALL_SIDE_X - 0.07, (start_y + end_y) / 2.0, (start_z + end_z) / 2.0)
stringer_obj.rotation_euler = (stringer_angle, 0, 0)
stringer_obj.data.materials.append(mat_dark_steel)
scene_collection.objects.link(stringer_obj)

# -----------------------------------------------------------------------------
# 7. GLASS GUARDRAIL (FLOATING SIDE)
# -----------------------------------------------------------------------------
GLASS_OFFSET_X = OUTER_SIDE_X + 0.045
GLASS_HEIGHT = 1.05
GLASS_THICKNESS = 0.015

mesh_glass = bpy.data.meshes.new("Glass_Panel_Mesh")
bm_g = bmesh.new()

gx = GLASS_THICKNESS / 2.0
p1_y, p1_z = start_y, start_z
p2_y, p2_z = end_y, end_z

# Glass panel vertices
v_g1 = bm_g.verts.new((-gx, p1_y, p1_z))
v_g2 = bm_g.verts.new(( gx, p1_y, p1_z))
v_g3 = bm_g.verts.new(( gx, p2_y, p2_z))
v_g4 = bm_g.verts.new((-gx, p2_y, p2_z))

v_g5 = bm_g.verts.new((-gx, p1_y, p1_z + GLASS_HEIGHT))
v_g6 = bm_g.verts.new(( gx, p1_y, p1_z + GLASS_HEIGHT))
v_g7 = bm_g.verts.new(( gx, p2_y, p2_z + GLASS_HEIGHT))
v_g8 = bm_g.verts.new((-gx, p2_y, p2_z + GLASS_HEIGHT))

bm_g.faces.new((v_g1, v_g4, v_g3, v_g2)) # Bottom
bm_g.faces.new((v_g5, v_g6, v_g7, v_g8)) # Top
bm_g.faces.new((v_g1, v_g2, v_g6, v_g5)) # Front
bm_g.faces.new((v_g2, v_g3, v_g7, v_g6)) # Outer
bm_g.faces.new((v_g3, v_g4, v_g8, v_g7)) # Back
bm_g.faces.new((v_g4, v_g1, v_g5, v_g8)) # Inner

bm_g.to_mesh(mesh_glass)
bm_g.free()

glass_obj = bpy.data.objects.new("Glass_Railing_Panel", mesh_glass)
glass_obj.location = (GLASS_OFFSET_X, 0, 0)
glass_obj.data.materials.append(mat_glass)

glass_bevel = glass_obj.modifiers.new(name="Bevel", type='BEVEL')
glass_bevel.width = 0.002
glass_bevel.segments = 2

scene_collection.objects.link(glass_obj)

# -----------------------------------------------------------------------------
# 8. STAINLESS STEEL HANDRAIL
# -----------------------------------------------------------------------------
rail_len = math.sqrt(span_y**2 + span_z**2) + 0.10
handrail_mesh = create_cylinder_mesh("Handrail_Mesh", radius=0.022, depth=rail_len, segments=24, axis='Y')

handrail_obj = bpy.data.objects.new("Stainless_Handrail", handrail_mesh)
handrail_obj.location = (GLASS_OFFSET_X, (p1_y + p2_y) / 2.0, (p1_z + p2_z) / 2.0 + GLASS_HEIGHT)
handrail_obj.rotation_euler = (stringer_angle, 0, 0)
handrail_obj.data.materials.append(mat_stainless)
scene_collection.objects.link(handrail_obj)

# Clean selection state
bpy.ops.object.select_all(action='DESELECT')
