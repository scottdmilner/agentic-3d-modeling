import math
import bmesh
import bpy
import mathutils

# ---------------------------------------------------------
# 1. Clear Scene & Setup Environment
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# 2. Parametric Heart Leaf Blade Generation
# ---------------------------------------------------------
def heart_boundary(v):
    """
    Returns (x_b, y_b) boundary coordinates for a parameter v in [0, 1].
    v = 0 corresponds to the bottom tip, v = 1 corresponds to the top notch.
    """
    t = (1.0 - v) * math.pi
    sin_t = math.sin(t)
    # Broad heart shape parametrization
    x_b = 1.35 * (sin_t ** 3)
    y_b = (0.95 * math.cos(t) 
           - 0.38 * math.cos(2.0 * t) 
           - 0.14 * math.cos(3.0 * t) 
           - 0.05 * math.cos(4.0 * t))
    return x_b, y_b

Nu = 81  # Resolution across leaf width (odd so u=0 is exact midrib)
Nv = 91  # Resolution along leaf length

mesh_data = bpy.data.meshes.new("HeartLeafBladeMesh")
leaf_obj = bpy.data.objects.new("HeartLeafBlade", mesh_data)
bpy.context.collection.objects.link(leaf_obj)

bm = bmesh.new()

verts_grid = []
N_veins = 12

for i in range(Nv):
    v = i / (Nv - 1)
    x_b, y_b = heart_boundary(v)
    
    y_tip = -1.22
    y_notch = 0.38
    y_midrib = y_tip + v * (y_notch - y_tip)

    row = []
    for j in range(Nu):
        u = -1.0 + 2.0 * j / (Nu - 1)
        u_abs = abs(u)

        # Map grid to heart silhouette
        x = u * x_b
        y = y_midrib + (y_b - y_midrib) * (u_abs ** 0.88)

        # 3D Surface Sculpting & Vein Micro-geometry
        # 1. Central V-fold crease
        z_crease = 0.095 * (u_abs ** 0.72)

        # 2. Central midrib trough right along u=0
        z_midrib_trough = -0.022 * math.exp(-((u / 0.035) ** 2))

        # 3. Longitudinal arch (gentle curve along leaf length)
        z_arch = 0.22 * (math.sin(math.pi * v) ** 1.15) - 0.10 * ((1.0 - v) ** 2)

        # 4. Top lobes cupping / rounded volume
        z_lobe = 0.065 * (v ** 2) * (1.0 - u_abs ** 2)

        # 5. Subtle margin waviness
        z_margin = 0.010 * math.sin(14.0 * v) * (u_abs ** 3)

        # 6. Branching lateral veins (faint surface ridges curving upwards)
        z_veins = 0.0
        for k in range(N_veins):
            vk = 0.08 + 0.82 * (k / N_veins)
            v_vein_path = vk + 0.16 * (u_abs ** 1.2)
            dv = abs(v - v_vein_path)
            # Gaussian profile along vein lines
            z_veins += 0.0065 * math.exp(-((dv / 0.016) ** 2)) * (1.0 - 0.45 * u_abs)

        z = z_crease + z_midrib_trough + z_arch + z_lobe + z_margin + z_veins

        vert = bm.verts.new((x, y, z))
        row.append(vert)
    verts_grid.append(row)

# Create quad faces
for i in range(Nv - 1):
    for j in range(Nu - 1):
        v1 = verts_grid[i][j]
        v2 = verts_grid[i + 1][j]
        v3 = verts_grid[i + 1][j + 1]
        v4 = verts_grid[i][j + 1]
        bm.faces.new((v1, v2, v3, v4))

# Clean up coincident vertices at tip and notch
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

bm.to_mesh(mesh_data)
bm.free()

# ---------------------------------------------------------
# 3. Petiole Stem & Underside Midrib Construction
# ---------------------------------------------------------
bm_stem = bmesh.new()

N_spine = 50
spine_pts = []
radii = []

for s in range(N_spine):
    t_s = s / (N_spine - 1)
    if t_s <= 0.65:
        # Midrib along underside of leaf blade
        v_leaf = 0.04 + (t_s / 0.65) * 0.96
        x_b, y_b = heart_boundary(v_leaf)
        y_tip = -1.22
        y_notch = 0.38
        y_m = y_tip + v_leaf * (y_notch - y_tip)
        z_m = 0.22 * (math.sin(math.pi * v_leaf) ** 1.15) - 0.10 * ((1.0 - v_leaf) ** 2)
        pt = (0.0, y_m, z_m - 0.014)
        r = 0.004 + 0.022 * (t_s / 0.65)
    else:
        # Petiole stem extending past top notch, curving backward/downward
        t_ext = (t_s - 0.65) / 0.35
        y_notch = 0.38
        y_stem = y_notch + 0.38 * t_ext + 0.18 * (t_ext ** 2)
        z_stem = -0.015 - 0.38 * (t_ext ** 1.35)
        pt = (0.0, y_stem, z_stem)
        r = 0.026 - 0.004 * t_ext  # Slight taper towards stem end

    spine_pts.append(pt)
    radii.append(r)

# Generate lofted quad tube along spine path
ring_segments = 12
rings = []

for idx, (pt, r) in enumerate(zip(spine_pts, radii)):
    if idx < len(spine_pts) - 1:
        fwd = mathutils.Vector(spine_pts[idx + 1]) - mathutils.Vector(pt)
    else:
        fwd = mathutils.Vector(pt) - mathutils.Vector(spine_pts[idx - 1])
    fwd.normalize()

    up = mathutils.Vector((0, 0, 1))
    if abs(fwd.dot(up)) > 0.9:
        up = mathutils.Vector((1, 0, 0))
    right = fwd.cross(up).normalized()
    up = right.cross(fwd).normalized()

    ring_verts = []
    for a in range(ring_segments):
        angle = 2.0 * math.pi * a / ring_segments
        offset = (right * math.cos(angle) + up * math.sin(angle)) * r
        v_co = mathutils.Vector(pt) + offset
        ring_verts.append(bm_stem.verts.new(v_co))
    rings.append(ring_verts)

for idx in range(len(rings) - 1):
    r1 = rings[idx]
    r2 = rings[idx + 1]
    for a in range(ring_segments):
        a_next = (a + 1) % ring_segments
        bm_stem.faces.new((r1[a], r1[a_next], r2[a_next], r2[a]))

# Cap pipe ends
bm_stem.faces.new(rings[0][::-1])
bm_stem.faces.new(rings[-1])

bmesh.ops.recalc_face_normals(bm_stem, faces=bm_stem.faces)

stem_mesh = bpy.data.meshes.new("LeafStemMesh")
bm_stem.to_mesh(stem_mesh)
bm_stem.free()

stem_obj = bpy.data.objects.new("LeafStem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

# ---------------------------------------------------------
# 4. Modifiers & Mesh Assembly
# ---------------------------------------------------------
# Solidify leaf blade for subtle physical thickness
solid_mod = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.008
solid_mod.offset = -1.0

# Subdivision surface for silky smooth organic curvature
subsurf_leaf = leaf_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_leaf.levels = 2
subsurf_leaf.render_levels = 2

subsurf_stem = stem_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_stem.levels = 1
subsurf_stem.render_levels = 1

# Join blade and stem into a single high-detail object
bpy.ops.object.select_all(action='DESELECT')
leaf_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = leaf_obj
bpy.ops.object.join()

final_leaf = bpy.context.active_object
final_leaf.name = "HeartLeaf"

# Enable smooth shading
bpy.ops.object.shade_smooth()

# ---------------------------------------------------------
# 5. Pale Soft Green Material Setup
# ---------------------------------------------------------
leaf_mat = bpy.data.materials.new(name="PaleSoftGreenLeafMat")
nodes = leaf_mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Pale soft green hue
    bsdf.inputs["Base Color"].default_value = (0.44, 0.68, 0.36, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.32
    
    # Subsurface scattering properties (Blender 5.0 API)
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.22
    if "Subsurface Color" in bsdf.inputs:
        bsdf.inputs["Subsurface Color"].default_value = (0.52, 0.76, 0.40, 1.0)
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.04

final_leaf.data.materials.append(leaf_mat)

# Slightly tilt for an elegant elevated viewing angle presentation
final_leaf.rotation_euler = (math.radians(12.0), math.radians(-5.0), math.radians(0.0))
final_leaf.location = (0.0, -0.1, 0.0)