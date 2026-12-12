import bpy
import bmesh
import math

# --- Clear Scene ---
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# --- Helper Material Generator ---
def create_material(name, color, roughness=0.3, metallic=0.0, transmission=0.0, ior=1.45):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = metallic
        if transmission > 0:
            if 'Transmission Weight' in bsdf.inputs:
                bsdf.inputs['Transmission Weight'].default_value = transmission
            elif 'Transmission' in bsdf.inputs:
                bsdf.inputs['Transmission'].default_value = transmission
            if 'IOR' in bsdf.inputs:
                bsdf.inputs['IOR'].default_value = ior
    return mat

# Create color palette for bottle, cap, and label pattern
mat_glass  = create_material("Glass_Body", (0.04, 0.18, 0.10, 1.0), roughness=0.05, transmission=0.88, ior=1.52)
mat_cap    = create_material("Cap_Crimson", (0.85, 0.12, 0.15, 1.0), roughness=0.22, metallic=0.1)
mat_gold   = create_material("Label_Gold", (0.88, 0.70, 0.18, 1.0), roughness=0.20, metallic=0.75)
mat_cream  = create_material("Label_Cream", (0.94, 0.92, 0.86, 1.0), roughness=0.40)
mat_cyan   = create_material("Pattern_Cyan", (0.05, 0.62, 0.65, 1.0), roughness=0.35)
mat_coral  = create_material("Pattern_Coral", (0.90, 0.30, 0.25, 1.0), roughness=0.35)
mat_navy   = create_material("Pattern_Navy", (0.08, 0.12, 0.40, 1.0), roughness=0.35)
mat_orange = create_material("Pattern_Orange", (0.95, 0.55, 0.10, 1.0), roughness=0.35)


# --- 1. Main Bottle Geometry ---
# Profile points defining the tapered conical body, shoulder, narrow neck, and inner wall
bottle_profile = [
    (0.0, 0.0),        # Bottom punt center
    (0.12, 0.08),      # Concave punt peak
    (0.35, 0.02),      # Inner base ring
    (0.42, 0.0),       # Heel contact ring
    (0.46, 0.04),      # Heel fillet radius
    (0.46, 0.50),      # Lower cylindrical body
    (0.35, 1.40),      # Tapered conical mid-section
    (0.30, 1.70),      # Upper cone section
    (0.23, 1.95),      # Shoulder curve
    (0.135, 2.25),     # Neck base start
    (0.13, 2.30),      # Collar lower groove
    (0.145, 2.33),     # Neck collar ring
    (0.13, 2.36),      # Collar upper groove
    (0.125, 2.70),     # Narrow neck top
    (0.133, 2.73),     # Lip lower thread ridge
    (0.133, 2.76),     # Lip upper thread ridge
    (0.125, 2.78),     # Outer top rim
    (0.105, 2.78),     # Inner top rim
    (0.105, 2.65),     # Inner neck wall downward
]

bm_b = bmesh.new()
verts_b = [bm_b.verts.new((pt[0], 0, pt[1])) for pt in bottle_profile]
edges_b = [bm_b.edges.new((verts_b[i], verts_b[i+1])) for i in range(len(verts_b)-1)]

bmesh.ops.spin(
    bm_b,
    geom=verts_b + edges_b,
    angle=math.radians(360),
    steps=64,
    axis=(0, 0, 1),
    cent=(0, 0, 0)
)

bmesh.ops.remove_doubles(bm_b, verts=bm_b.verts, dist=0.0005)
bmesh.ops.reorient_faces(bm_b, faces=bm_b.faces)

mesh_b = bpy.data.meshes.new("Bottle_Mesh")
bm_b.to_mesh(mesh_b)
bm_b.free()

obj_bottle = bpy.data.objects.new("Bottle", mesh_b)
bpy.context.collection.objects.link(obj_bottle)
obj_bottle.data.materials.append(mat_glass)

for poly in obj_bottle.data.polygons:
    poly.use_smooth = True

mod_sub = obj_bottle.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2


# --- 2. Decorative Label Band ---
# Sleeve wrapping around the mid tapered conical section (Z = 0.55 to 1.35)
z_min, z_max = 0.55, 1.35
n_z, n_phi = 20, 64

bm_l = bmesh.new()
grid_verts = []

def get_bottle_radius(z):
    # Linear interpolation along the conical body taper
    t = (z - 0.50) / (1.40 - 0.50)
    return (0.46 + t * (0.35 - 0.46)) + 0.0025

for i in range(n_z + 1):
    z = z_min + (z_max - z_min) * (i / n_z)
    r = get_bottle_radius(z)
    row = []
    for j in range(n_phi):
        angle = (2 * math.pi * j) / n_phi
        row.append(bm_l.verts.new((r * math.cos(angle), r * math.sin(angle), z)))
    grid_verts.append(row)

for i in range(n_z):
    for j in range(n_phi):
        v1 = grid_verts[i][j]
        v2 = grid_verts[i][(j + 1) % n_phi]
        v3 = grid_verts[i + 1][(j + 1) % n_phi]
        v4 = grid_verts[i + 1][j]
        face = bm_l.faces.new((v1, v2, v3, v4))
        
        # Printed geometric pattern indexing
        if i == 0 or i == n_z - 1:
            face.material_index = 0  # Gold outer trim
        elif i == 1 or i == n_z - 2:
            face.material_index = 1  # Cream border
        elif i == 2 or i == n_z - 3:
            face.material_index = 0  # Gold inner ring
        else:
            row_in_center = i - 3
            col_shift = abs(((row_in_center * 2) % 12) - 6)
            pat_idx = (j + col_shift) % 4
            face.material_index = 2 + pat_idx  # 2:Cyan, 3:Coral, 4:Navy, 5:Orange

bmesh.ops.reorient_faces(bm_l, faces=bm_l.faces)

mesh_l = bpy.data.meshes.new("Label_Mesh")
bm_l.to_mesh(mesh_l)
bm_l.free()

obj_label = bpy.data.objects.new("Label_Band", mesh_l)
bpy.context.collection.objects.link(obj_label)

# Attach material palette slots in corresponding order
for m in [mat_gold, mat_cream, mat_cyan, mat_coral, mat_navy, mat_orange]:
    obj_label.data.materials.append(m)

for poly in obj_label.data.polygons:
    poly.use_smooth = True

mod_l_solid = obj_label.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_l_solid.thickness = 0.002
mod_l_solid.offset = 1.0


# --- 3. Bottle Cap (Small Rounded Cap with Ribs) ---
bm_c = bmesh.new()
n_cap_pts = 64
r_cap_base = 0.136
r_cap_rib = 0.141
z_cap_bot, z_cap_top = 2.68, 2.85

bot_v, top_v = [], []
for j in range(n_cap_pts):
    angle = (2 * math.pi * j) / n_cap_pts
    # Vertical rib profile variation
    r = r_cap_rib if (j % 2 == 0) else r_cap_base
    x, y = r * math.cos(angle), r * math.sin(angle)
    bot_v.append(bm_c.verts.new((x, y, z_cap_bot)))
    top_v.append(bm_c.verts.new((x, y, z_cap_top)))

# Side ribbed walls
for j in range(n_cap_pts):
    v1, v2 = bot_v[j], bot_v[(j + 1) % n_cap_pts]
    v3, v4 = top_v[(j + 1) % n_cap_pts], top_v[j]
    bm_c.faces.new((v1, v2, v3, v4))

# Beveled top shoulder and dome top
top_inner_v = []
for j in range(n_cap_pts):
    angle = (2 * math.pi * j) / n_cap_pts
    r = r_cap_base * 0.85
    top_inner_v.append(bm_c.verts.new((r * math.cos(angle), r * math.sin(angle), z_cap_top + 0.012)))

for j in range(n_cap_pts):
    v1, v2 = top_v[j], top_v[(j + 1) % n_cap_pts]
    v3, v4 = top_inner_v[(j + 1) % n_cap_pts], top_inner_v[j]
    bm_c.faces.new((v1, v2, v3, v4))

center_v = bm_c.verts.new((0, 0, z_cap_top + 0.016))
for j in range(n_cap_pts):
    v1, v2 = top_inner_v[j], top_inner_v[(j + 1) % n_cap_pts]
    bm_c.faces.new((v1, v2, center_v))

bmesh.ops.reorient_faces(bm_c, faces=bm_c.faces)

mesh_c = bpy.data.meshes.new("Cap_Mesh")
bm_c.to_mesh(mesh_c)
bm_c.free()

obj_cap = bpy.data.objects.new("Bottle_Cap", mesh_c)
bpy.context.collection.objects.link(obj_cap)
obj_cap.data.materials.append(mat_cap)

for poly in obj_cap.data.polygons:
    poly.use_smooth = True

mod_cap_bevel = obj_cap.modifiers.new(name="Bevel", type='BEVEL')
mod_cap_bevel.width = 0.002
mod_cap_bevel.segments = 2


# --- 4. Tamper-Evident Safety Ring ---
bm_r = bmesh.new()
r_ring = 0.136
z_r_bot, z_r_top = 2.62, 2.66
r_verts_bot = [bm_r.verts.new((r_ring * math.cos(2*math.pi*j/64), r_ring * math.sin(2*math.pi*j/64), z_r_bot)) for j in range(64)]
r_verts_top = [bm_r.verts.new((r_ring * math.cos(2*math.pi*j/64), r_ring * math.sin(2*math.pi*j/64), z_r_top)) for j in range(64)]

for j in range(64):
    bm_r.faces.new((r_verts_bot[j], r_verts_bot[(j+1)%64], r_verts_top[(j+1)%64], r_verts_top[j]))

bmesh.ops.reorient_faces(bm_r, faces=bm_r.faces)

mesh_r = bpy.data.meshes.new("Safety_Ring_Mesh")
bm_r.to_mesh(mesh_r)
bm_r.free()

obj_ring = bpy.data.objects.new("Safety_Ring", mesh_r)
bpy.context.collection.objects.link(obj_ring)
obj_ring.data.materials.append(mat_cap)

for poly in obj_ring.data.polygons:
    poly.use_smooth = True

mod_r_solid = obj_ring.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_r_solid.thickness = 0.003
mod_r_solid.offset = 1.0


# --- Hierarchy Assembly ---
obj_label.parent = obj_bottle
obj_cap.parent = obj_bottle
obj_ring.parent = obj_bottle
