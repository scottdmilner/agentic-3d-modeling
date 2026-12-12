import bpy
import bmesh
import math

# Clear scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# -----------------------------------------------------------------------------
# Materials
# -----------------------------------------------------------------------------
# Pale blue-gray (mint-tinted) ceramic material
mat_mint = bpy.data.materials.new(name="MintCeramic")
mat_mint.use_nodes = True
nodes_mint = mat_mint.node_tree.nodes
bsdf_mint = nodes_mint.get("Principled BSDF")
if bsdf_mint:
    bsdf_mint.inputs["Base Color"].default_value = (0.55, 0.72, 0.69, 1.0)
    bsdf_mint.inputs["Roughness"].default_value = 0.20

# Dark matte base ring material
mat_dark = bpy.data.materials.new(name="DarkBaseRing")
mat_dark.use_nodes = True
nodes_dark = mat_dark.node_tree.nodes
bsdf_dark = nodes_dark.get("Principled BSDF")
if bsdf_dark:
    bsdf_dark.inputs["Base Color"].default_value = (0.08, 0.08, 0.08, 1.0)
    bsdf_dark.inputs["Roughness"].default_value = 0.75

# -----------------------------------------------------------------------------
# Dinner Plate Lathe Geometry Creation
# -----------------------------------------------------------------------------
# Detailed cross-sectional profile from top center down around lip to bottom center
# Profile pairs: (radius, z-height)
profile = [
    (0.000, 0.0080),  # 0: Top center well
    (0.040, 0.0075),  # 1: Inner well floor
    (0.080, 0.0070),  # 2: Outer well floor
    (0.095, 0.0090),  # 3: Well curve transition
    (0.115, 0.0150),  # 4: Rim upward slope
    (0.133, 0.0210),  # 5: Rim inner crest
    (0.140, 0.0220),  # 6: Rim lip apex
    (0.144, 0.0190),  # 7: Outer rim edge
    (0.142, 0.0150),  # 8: Lip bottom turn
    (0.125, 0.0110),  # 9: Underside outer slope
    (0.095, 0.0075),  # 10: Underside to base ring
    (0.086, 0.0070),  # 11: Base ring outer top edge
    (0.085, 0.0000),  # 12: Base ring outer bottom (touches ground)
    (0.077, 0.0000),  # 13: Base ring inner bottom (touches ground)
    (0.076, 0.0065),  # 14: Base ring inner top edge
    (0.050, 0.0055),  # 15: Recessed underside center
    (0.000, 0.0050),  # 16: Bottom center point
]

N_ANGULAR = 128  # High radial resolution for smooth circular rim

bm = bmesh.new()

# Create vertex rings along profile
ring_verts = []
for r, z in profile:
    if r == 0.0:
        v = bm.verts.new((0.0, 0.0, z))
        ring_verts.append([v])
    else:
        ring = []
        for j in range(N_ANGULAR):
            angle = 2.0 * math.pi * j / N_ANGULAR
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        ring_verts.append(ring)

bm.verts.ensure_lookup_table()

# Create quad and triangle faces between rings
for i in range(len(profile) - 1):
    r_curr, _ = profile[i]
    r_next, _ = profile[i + 1]

    # Segments 11..13 form the exposed dark base ring underneath
    mat_idx = 1 if (11 <= i <= 13) else 0

    if r_curr == 0.0:
        # Top center triangle fan
        v_center = ring_verts[i][0]
        r_next_verts = ring_verts[i + 1]
        for j in range(N_ANGULAR):
            j_next = (j + 1) % N_ANGULAR
            f = bm.faces.new([v_center, r_next_verts[j], r_next_verts[j_next]])
            f.material_index = mat_idx
    elif r_next == 0.0:
        # Bottom center triangle fan
        r_curr_verts = ring_verts[i]
        v_center = ring_verts[i + 1][0]
        for j in range(N_ANGULAR):
            j_next = (j + 1) % N_ANGULAR
            f = bm.faces.new([r_curr_verts[j], r_curr_verts[j_next], v_center])
            f.material_index = mat_idx
    else:
        # Quad ring
        r_curr_verts = ring_verts[i]
        r_next_verts = ring_verts[i + 1]
        for j in range(N_ANGULAR):
            j_next = (j + 1) % N_ANGULAR
            v1 = r_curr_verts[j]
            v2 = r_curr_verts[j_next]
            v3 = r_next_verts[j_next]
            v4 = r_next_verts[j]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = mat_idx

# Recalculate face normals outward
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Build object
mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
bm.to_mesh(mesh)
bm.free()

plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)

# Smooth shading across all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Attach materials
plate_obj.data.materials.append(mat_mint)
plate_obj.data.materials.append(mat_dark)

# Add Subdivision Surface modifier for flawless curvature
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# Select plate object
plate_obj.select_set(True)
bpy.context.view_layer.objects.active = plate_obj