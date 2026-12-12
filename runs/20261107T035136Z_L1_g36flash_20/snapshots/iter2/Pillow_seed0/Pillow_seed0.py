import bpy
import bmesh
import math
from mathutils import Vector
import mathutils.noise as noise

# Clear default scene objects
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# 1. Create base pillow object (rectangular cushion)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
pillow = bpy.context.active_object
pillow.name = "LavenderPillow"

# Dimensions for realistic pillow: ~65cm x 45cm x 14cm
Wx, Wy, Wz = 0.325, 0.225, 0.07
pillow.scale = (Wx, Wy, Wz)
bpy.ops.object.transform_apply(scale=True)

# 2. Build initial mesh grid density in Edit Mode
bpy.ops.object.mode_set(mode='EDIT')
bm = bmesh.from_edit_mesh(pillow.data)

# Bevel vertical edges slightly to round rectangular corners
vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.05]
bmesh.ops.bevel(bm, geom=vert_edges, offset=0.06, segments=4, profile=0.5)

# Subdivide mesh to create smooth surface grid
bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=16, use_grid_fill=True)

bmesh.update_edit_mesh(pillow.data)
bpy.ops.object.mode_set(mode='OBJECT')

# 3. Apply procedural cloth deformation, puffing, seam creation, and wrinkles
bm = bmesh.new()
bm.from_mesh(pillow.data)
bm.verts.ensure_lookup_table()
bm.normal_update()

for v in bm.verts:
    p = v.co.copy()

    # Normalized surface coordinates (-1.0 to 1.0)
    nx = p.x / Wx
    ny = p.y / Wy

    nx_c = max(-1.0, min(1.0, nx))
    ny_c = max(-1.0, min(1.0, ny))

    # Center puff factor (maximum at center, smoothly tapering off near edges)
    puff = math.cos(nx_c * math.pi * 0.48) * math.cos(ny_c * math.pi * 0.48)
    puff = max(0.0, puff)

    # Puff top and bottom surfaces outward, bottom slightly flatter for resting effect
    if p.z > 0:
        v.co.z += puff * 0.068
    else:
        v.co.z -= puff * 0.048

    # Edge pinch / seam definition near z=0
    z_dist = abs(p.z)
    if z_dist < 0.02:
        seam_pull = (1.0 - (z_dist / 0.02)) * 0.012
        edge_dist = math.sqrt(nx ** 2 + ny ** 2)
        if edge_dist > 0.4:
            v.co.x += (nx / (edge_dist + 1e-5)) * seam_pull
            v.co.y += (ny / (edge_dist + 1e-5)) * seam_pull

    # Radiating corner stress creases
    corners = [(0.82, 0.82), (-0.82, 0.82), (0.82, -0.82), (-0.82, -0.82)]
    corner_crease = 0.0
    for cx, cy in corners:
        dx = nx - cx
        dy = ny - cy
        dist = math.sqrt(dx * dx + dy * dy)
        if dist < 0.5:
            ang = math.atan2(dy, dx)
            wave = math.sin(ang * 5.0 + dist * 28.0)
            falloff = (1.0 - dist / 0.5) ** 2
            corner_crease += wave * falloff * 0.005

    # Directional cloth surface wrinkles
    w1 = math.sin(nx * 16.0 + ny * 10.0) * 0.0022
    w2 = math.cos(ny * 20.0 - nx * 9.0) * 0.0018
    w3 = math.sin(nx * 32.0 - ny * 28.0) * 0.0010

    # Organic low-frequency noise for subtle irregular resting deformation
    n_val = noise.noise(Vector((p.x * 5.0, p.y * 5.0, p.z * 5.0))) * 0.004

    total_disp = corner_crease + w1 + w2 + w3 + n_val
    v.co += v.normal * total_disp

    # Slightly compress bottom resting surface
    if v.co.z < -0.088:
        v.co.z = -0.088 + (v.co.z + 0.088) * 0.35

bm.to_mesh(pillow.data)
bm.free()
pillow.data.update()

# 4. Subdivision surface for smooth cloth geometry
subdiv = pillow.modifiers.new(name="Subdiv", type='SUBSURF')
subdiv.subdivision_type = 'CATMULL_CLARK'
subdiv.levels = 2
subdiv.render_levels = 2

# Enable smooth shading on all faces
for poly in pillow.data.polygons:
    poly.use_smooth = True

# 5. Apply Light Lavender cloth material
mat = bpy.data.materials.new(name="LightLavenderFabric")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Soft light lavender RGB color
    bsdf.inputs["Base Color"].default_value = (0.76, 0.72, 0.88, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.75  # Soft fabric matte finish

    # Add subtle fabric sheen
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.55
    elif "Sheen" in bsdf.inputs:
        bsdf.inputs["Sheen"].default_value = 0.55

pillow.data.materials.append(mat)