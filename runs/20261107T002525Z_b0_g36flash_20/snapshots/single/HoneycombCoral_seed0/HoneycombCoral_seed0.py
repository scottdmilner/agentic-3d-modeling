import math
import random
import bmesh
import bpy
import mathutils

# ---------------------------------------------------------
# Scene Cleanup
# ---------------------------------------------------------
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# Clean up existing mesh/material data
for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# Set random seed for reproducible organic variation
random.seed(42)

# ---------------------------------------------------------
# Step 1: Base Dome Icosphere Setup
# ---------------------------------------------------------
bm_base = bmesh.new()
# Create an icosphere with subdivision level 3 (~1280 faces, ~642 vertices)
bmesh.ops.create_icosphere(
    bm_base, subdivisions=3, radius=1.0, calc_uvs=False
)

bm_base.verts.ensure_lookup_table()
bm_base.faces.ensure_lookup_table()

# Deform icosphere into a rounded coral dome on a flattened base
for v in bm_base.verts:
    p = v.co.copy()
    norm_p = p.normalized()

    # Macro organic distortion
    noise_val = mathutils.noise.fractal(norm_p * 2.2, 0.5, 2.0, 3)
    r = 1.0 + 0.07 * noise_val

    # Dome shaping: flatten bottom, scale Z
    x = norm_p.x * r * 1.08
    y = norm_p.y * r * 0.98
    z = norm_p.z * r * 0.65 + 0.35  # Shift Z up

    # Base flattening cutoff
    if z < 0.06:
        z = 0.0

    v.co = mathutils.Vector((x, y, z))

bm_base.verts.ensure_lookup_table()
bm_base.faces.ensure_lookup_table()
bm_base.normal_update()

# Store face centroids as dual vertices
face_centers = [f.calc_center_median().copy() for f in bm_base.faces]

# ---------------------------------------------------------
# Step 2: Build Dual Voronoi Honeycomb Cells
# ---------------------------------------------------------
bm_coral = bmesh.new()

# Cache edge midpoints across cells so adjacent cells share exact seam coordinates
midpoint_cache = {}


def get_edge_midpoint(idx1, idx2, p1, p2):
    key = (min(idx1, idx2), max(idx1, idx2))
    if key not in midpoint_cache:
        midpoint_cache[key] = 0.5 * (p1 + p2)
    return midpoint_cache[key]


# Profile definition for Corallite cells (from rim to central pit)
# (r_factor, z_offset_factor, septa_amplitude_factor)
cell_profile = [
    (1.00, 0.000, 0.000),  # Ring 0: Cell boundary / Wall seam
    (0.86, 0.220, 0.035),  # Ring 1: Raised wall peak (theca ridge)
    (0.70, -0.180, 0.200),  # Ring 2: Upper calyx wall with prominent septa
    (0.50, -0.520, 0.240),  # Ring 3: Mid calyx pit with septa ridges
    (0.32, -0.720, 0.140),  # Ring 4: Lower pit wall
    (0.18, -0.820, 0.030),  # Ring 5: Columella base floor
    (0.00, -0.680, 0.000),  # Ring 6: Central columella (bumpy polyp center)
]

for v in bm_base.verts:
    # Skip vertices at or below the bottom cutoff
    if v.co.z <= 0.02:
        continue

    linked_faces = v.link_faces
    if len(linked_faces) < 3:
        continue

    # Order surrounding faces cyclically around the vertex normal
    v_norm = v.normal.normalized()
    t1 = v_norm.cross(mathutils.Vector((0, 0, 1)))
    if t1.length < 0.1:
        t1 = v_norm.cross(mathutils.Vector((1, 0, 0)))
    t1.normalize()
    t2 = v_norm.cross(t1).normalized()

    def get_angle(f):
        d = f.calc_center_median() - v.co
        return math.atan2(d.dot(t2), d.dot(t1))

    sorted_faces = sorted(linked_faces, key=get_angle)
    N = len(sorted_faces)

    # Build perimeter points with intermediate edge midpoints for septa density
    perim_pts = []
    for i in range(N):
        f1 = sorted_faces[i]
        f2 = sorted_faces[(i + 1) % N]

        idx1, idx2 = f1.index, f2.index
        p1 = face_centers[idx1]
        p2 = face_centers[idx2]

        m = get_edge_midpoint(idx1, idx2, p1, p2)
        perim_pts.append(p1)
        perim_pts.append(m)

    num_perim = len(perim_pts)  # = 2 * N

    # Cell center and local reference frame
    cell_center = mathutils.Vector((0, 0, 0))
    for pt in perim_pts:
        cell_center += pt
    cell_center /= num_perim

    # Cell normal vector
    cell_norm = mathutils.Vector((0, 0, 0))
    for i in range(num_perim):
        v_a = perim_pts[i] - cell_center
        v_b = perim_pts[(i + 1) % num_perim] - cell_center
        cell_norm += v_a.cross(v_b)
    if cell_norm.length < 1e-6:
        continue
    cell_norm.normalize()

    # Calculate average radius of this corallite cell
    r_cell = sum((pt - cell_center).length for pt in perim_pts) / num_perim

    # Generate concentric rings of vertices for the corallite structure
    ring_verts = []

    for k, (r_fact, z_fact, septa_fact) in enumerate(cell_profile):
        if k == 6:
            # Ring 6 is the central columella (single vertex)
            # Add small random bump to simulate polyp mouth cluster
            random_bump = random.uniform(-0.03, 0.05) * r_cell
            columella_pos = cell_center + cell_norm * (
                z_fact * r_cell + random_bump
            )

            # Flatten if below ground
            if columella_pos.z < 0.0:
                columella_pos.z = 0.0

            v_center = bm_coral.verts.new(columella_pos)
            ring_verts.append([v_center])
            break

        current_ring = []
        for j in range(num_perim):
            pt = perim_pts[j]
            d_vec = pt - cell_center

            # Projection perpendicular to face normal
            d_perp = d_vec - d_vec.dot(cell_norm) * cell_norm
            d_len = d_perp.length
            dir_vec = d_perp / d_len if d_len > 1e-6 else mathutils.Vector((0, 0, 0))

            # Alternating radial displacement creates radiating septa blades inside the pit
            septa_sign = 1.0 if (j % 2 == 0) else -1.0
            r_dist = (
                r_fact * d_len + septa_sign * (septa_fact * r_cell)
            )
            r_dist = max(0.02 * r_cell, r_dist)

            vert_pos = (
                cell_center
                + dir_vec * r_dist
                + cell_norm * (z_fact * r_cell)
            )

            # Flatten any points reaching ground plane
            if vert_pos.z < 0.0:
                vert_pos.z = 0.0

            v_new = bm_coral.verts.new(vert_pos)
            current_ring.append(v_new)

        ring_verts.append(current_ring)

    # Build Quad faces between concentric rings
    for k in range(5):
        r_curr = ring_verts[k]
        r_next = ring_verts[k + 1]
        for j in range(num_perim):
            j_next = (j + 1) % num_perim
            bm_coral.faces.new(
                [r_curr[j], r_curr[j_next], r_next[j_next], r_next[j]]
            )

    # Build Triangle faces connecting innermost ring (Ring 5) to Columella center (Ring 6)
    r_5 = ring_verts[5]
    v_col = ring_verts[6][0]
    for j in range(num_perim):
        j_next = (j + 1) % num_perim
        bm_coral.faces.new([r_5[j], r_5[j_next], v_col])

# Clean up base BMesh
bm_base.free()

# ---------------------------------------------------------
# Step 3: Stitch Seams, Add Surface Porosity & Flatten Base
# ---------------------------------------------------------
bm_coral.verts.ensure_lookup_table()
bm_coral.faces.ensure_lookup_table()

# Merge adjacent cell boundary vertices into a continuous mesh skin
bmesh.ops.remove_doubles(bm_coral, verts=bm_coral.verts, dist=0.0015)

bm_coral.verts.ensure_lookup_table()
bm_coral.normal_update()

# Apply fine multi-scale fractal displacement for weathered sponge/porous texture
for v in bm_coral.verts:
    p = v.co
    if p.z < 0.01:
        v.co.z = 0.0
        continue

    # Fine high-frequency pitted noise
    n_fine = mathutils.noise.fractal(p * 22.0, 0.5, 2.0, 3) * 0.006
    # Coarse organic irregularity
    n_coarse = mathutils.noise.fractal(p * 7.0, 0.5, 2.0, 2) * 0.012

    displacement = v.normal * (n_fine + n_coarse)
    v.co += displacement

    # Re-clamp base vertices
    if v.co.z < 0.005:
        v.co.z = 0.0

# Build flat solid bottom base cap
bottom_verts = [v for v in bm_coral.verts if v.co.z <= 0.001]
if len(bottom_verts) >= 3:
    # Sort boundary vertices radially
    bottom_verts.sort(key=lambda v: math.atan2(v.co.y, v.co.x))
    try:
        bmesh.ops.contextual_create(bm_coral, geom=bottom_verts)
    except Exception:
        pass  # If rim faces already exist

# Convert BMesh to Blender Object
mesh_data = bpy.data.meshes.new("Honeycomb_Coral_Mesh")
bm_coral.to_mesh(mesh_data)
bm_coral.free()

coral_obj = bpy.data.objects.new("Honeycomb_Coral", mesh_data)
bpy.context.collection.objects.link(coral_obj)
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)

# Enable smooth shading across all polygons
for poly in mesh_data.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for organic curvature
subsurf_mod = coral_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# ---------------------------------------------------------
# Step 4: Procedural Shader Material
# (Warm sandy beige with muted greenish tints in deep pits)
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="Honeycomb_Coral_Material")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

# Node 1: Material Output
node_output = nodes.new(type="ShaderNodeOutputMaterial")
node_output.location = (400, 0)

# Node 2: Principled BSDF
node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
node_bsdf.location = (100, 0)
node_bsdf.inputs["Roughness"].default_value = 0.88

# Node 3: Ambient Occlusion (Cavity/Pit detection)
node_ao = nodes.new(type="ShaderNodeAmbientOcclusion")
node_ao.location = (-500, 100)
node_ao.inputs["Samples"].default_value = 16

# Node 4: ColorRamp for pit vs wall coloring
node_ramp = nodes.new(type="ShaderNodeValToRGB")
node_ramp.location = (-250, 100)

# Position 0 (Deep pits): Muted greenish organic tint
node_ramp.color_ramp.elements[0].position = 0.22
node_ramp.color_ramp.elements[0].color = (0.32, 0.40, 0.26, 1.0)

# Position 1 (Mid walls & peaks): Warm sandy beige
node_ramp.color_ramp.elements[1].position = 0.65
node_ramp.color_ramp.elements[1].color = (0.83, 0.74, 0.59, 1.0)

# Connect material nodes
links.new(node_ao.outputs["AO"], node_ramp.inputs["Fac"])
links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])
links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

# Assign material to object
coral_obj.data.materials.append(mat)

# ---------------------------------------------------------
# Final Positioning
# ---------------------------------------------------------
coral_obj.location = (0, 0, 0)