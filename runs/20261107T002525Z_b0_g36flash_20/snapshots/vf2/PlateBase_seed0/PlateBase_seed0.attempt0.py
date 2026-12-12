import bpy
import bmesh
import math

# Clear existing scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Remove unused data blocks
for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# -----------------------------------------------------------------------------
# Create Materials
# -----------------------------------------------------------------------------
# 1. Pale blue-gray (mint-tinted) ceramic material
mat_mint = bpy.data.materials.new(name="MintPlateMaterial")
mat_mint.use_nodes = True
bsdf_mint = mat_mint.node_tree.nodes.get("Principled BSDF")
if bsdf_mint:
    # Mint-tinted pale blue-gray color (sRGB linear approximate)
    bsdf_mint.inputs["Base Color"].default_value = (0.62, 0.74, 0.72, 1.0)
    bsdf_mint.inputs["Roughness"].default_value = 0.22

# 2. Dark matte base ring material (for the foot underneath)
mat_dark = bpy.data.materials.new(name="DarkBaseRingMaterial")
mat_dark.use_nodes = True
bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
if bsdf_dark:
    bsdf_dark.inputs["Base Color"].default_value = (0.12, 0.12, 0.12, 1.0)
    bsdf_dark.inputs["Roughness"].default_value = 0.75

# -----------------------------------------------------------------------------
# Generate Dinner Plate Geometry via BMesh
# -----------------------------------------------------------------------------
# Cross-sectional profile (radius, z-height) from top center to bottom center
profile = [
    (0.000, 0.0070),   # 0: Top center
    (0.040, 0.0065),   # 1: Well floor inner
    (0.075, 0.0070),   # 2: Well floor outer
    (0.090, 0.0095),   # 3: Well-to-rim curve start
    (0.105, 0.0145),   # 4: Rim slope
    (0.120, 0.0195),   # 5: Outer rim rise
    (0.128, 0.0210),   # 6: Rim crest curve
    (0.132, 0.0190),   # 7: Lip top curve
    (0.133, 0.0150),   # 8: Outer lip apex radius
    (0.130, 0.0110),   # 9: Lip bottom curve
    (0.115, 0.0085),   # 10: Underside outer slope
    (0.082, 0.0055),   # 11: Approach to foot ring
    (0.078, 0.0020),   # 12: Base ring top outer edge
    (0.076, 0.0000),   # 13: Base ring outer bottom (touches Z=0)
    (0.070, 0.0000),   # 14: Base ring inner bottom (touches Z=0)
    (0.067, 0.0025),   # 15: Base ring inner wall
    (0.045, 0.0045),   # 16: Recessed center bottom
    (0.000, 0.0050),   # 17: Bottom center point
]

N_angular = 96  # Smooth radial resolution

bm = bmesh.new()

# Create vertices in concentric rings
rings_bmverts = []
for r, z in profile:
    if r == 0.0:
        v = bm.verts.new((0.0, 0.0, z))
        rings_bmverts.append([v])
    else:
        ring = []
        for j in range(N_angular):
            angle = 2.0 * math.pi * j / N_angular
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings_bmverts.append(ring)

bm.verts.ensure_lookup_table()

# Create quad and triangle faces between profile rings
for i in range(len(profile) - 1):
    r_curr, _ = profile[i]
    r_next, _ = profile[i + 1]
    
    # Material assignment: segments 12..14 form the dark base ring underneath
    mat_idx = 1 if (12 <= i <= 14) else 0

    if r_curr == 0.0:
        # Center triangle fan (top)
        v_center = rings_bmverts[i][0]
        ring_next = rings_bmverts[i + 1]
        for j in range(N_angular):
            j_next = (j + 1) % N_angular
            f = bm.faces.new([v_center, ring_next[j_next], ring_next[j]])
            f.material_index = mat_idx
    elif r_next == 0.0:
        # Center triangle fan (bottom)
        ring_curr = rings_bmverts[i]
        v_center = rings_bmverts[i + 1][0]
        for j in range(N_angular):
            j_next = (j + 1) % N_angular
            f = bm.faces.new([ring_curr[j], ring_curr[j_next], v_center])
            f.material_index = mat_idx
    else:
        # Quad ring
        ring_curr = rings_bmverts[i]
        ring_next = rings_bmverts[i + 1]
        for j in range(N_angular):
            j_next = (j + 1) % N_angular
            v1 = ring_curr[j]
            v2 = ring_curr[j_next]
            v3 = ring_next[j_next]
            v4 = ring_next[j]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = mat_idx

# Ensure consistent outward normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Construct Mesh & Object
mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
bm.to_mesh(mesh)
bm.free()

plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)

# Smooth shading across all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Assign Materials
plate_obj.data.materials.append(mat_mint)
plate_obj.data.materials.append(mat_dark)

# Add Subdivision Surface modifier for smooth curvature
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# Select and activate the plate object at the origin
plate_obj.select_set(True)
bpy.context.view_layer.objects.active = plate_obj