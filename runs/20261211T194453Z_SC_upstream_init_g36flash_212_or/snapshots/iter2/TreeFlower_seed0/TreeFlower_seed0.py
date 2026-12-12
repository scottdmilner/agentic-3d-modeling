import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing objects in scene
bpy.ops.object.select_all(action='DESELECT')
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Deterministic seed for reproducible organic variation
random.seed(101)

# Helper function to create standard materials
def create_material(name, color, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_tan = create_material("Tan_Center", (0.76, 0.52, 0.22, 1.0), roughness=0.65)
mat_white = create_material("White_Petal", (0.95, 0.95, 0.93, 1.0), roughness=0.35)
mat_green = create_material("Green_Stem", (0.18, 0.35, 0.12, 1.0), roughness=0.5)


# --- 1. Create Central Disk (Dome Base + Densely Packed Cylindrical Florets) ---

bm_disk = bmesh.new()

# Underlying dome surface geometry
R_DISK = 1.28
H_DOME = 0.40
r_segments = 32
rings = 16

dome_grid = []
for ring in range(rings + 1):
    r_frac = ring / rings
    r = R_DISK * r_frac
    z = H_DOME * (1.0 - (r_frac ** 2.0))
    
    if ring == 0:
        v = bm_disk.verts.new((0, 0, z))
        dome_grid.append([v])
    else:
        row = []
        for seg in range(r_segments):
            angle = seg * 2 * math.pi / r_segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm_disk.verts.new((x, y, z))
            row.append(v)
        dome_grid.append(row)

for seg in range(r_segments):
    ni = (seg + 1) % r_segments
    bm_disk.faces.new([dome_grid[0][0], dome_grid[1][seg], dome_grid[1][ni]])

for ring in range(1, rings):
    for seg in range(r_segments):
        ni = (seg + 1) % r_segments
        bm_disk.faces.new([dome_grid[ring][seg], dome_grid[ring+1][seg], dome_grid[ring+1][ni], dome_grid[ring][ni]])

def add_floret(bm, transform, radius=0.026, height=0.14, sides=6):
    """Directly constructs a single flared cylindrical floret into the target bmesh."""
    top_r = radius * 1.15
    bot_r = radius * 0.75
    top_center = transform @ Vector((0, 0, height))
    
    bot_verts = []
    top_verts = []
    for i in range(sides):
        angle = i * 2.0 * math.pi / sides
        ca, sa = math.cos(angle), math.sin(angle)
        
        p_bot = transform @ Vector((bot_r * ca, bot_r * sa, 0.0))
        p_top = transform @ Vector((top_r * ca, top_r * sa, height * 0.88))
        
        bot_verts.append(bm.verts.new(p_bot))
        top_verts.append(bm.verts.new(p_top))
        
    v_top_c = bm.verts.new(top_center)
    
    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
        bm.faces.new([top_verts[i], top_verts[ni], v_top_c])

# Pack disc florets using Fibonacci spiral (Phyllotaxis)
N_FLORETS = 900
GOLDEN_ANGLE = 2.39996323

for i in range(N_FLORETS):
    frac = (i + 0.5) / N_FLORETS
    r = R_DISK * 0.98 * math.sqrt(frac)
    theta = i * GOLDEN_ANGLE

    x = r * math.cos(theta)
    y = r * math.sin(theta)
    z = H_DOME * (1.0 - (r / R_DISK)**2.0)

    # Align floret orientation to surface normal of the dome
    dzdr = -2.0 * H_DOME * r / (R_DISK ** 2.0)
    norm = Vector((-dzdr * math.cos(theta), -dzdr * math.sin(theta), 1.0)).normalized()

    rot_align = norm.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    rot_z = Matrix.Rotation(random.uniform(0, math.pi * 2), 4, 'Z')

    s_r = (0.70 + 0.40 * math.sqrt(frac)) * random.uniform(0.9, 1.1)
    s_z = (0.75 + 0.35 * math.sqrt(frac)) * random.uniform(0.9, 1.1)
    mat_scale = Matrix.Scale(s_r, 4, (1,0,0)) @ Matrix.Scale(s_r, 4, (0,1,0)) @ Matrix.Scale(s_z, 4, (0,0,1))

    transform = Matrix.Translation((x, y, z)) @ rot_align @ rot_z @ mat_scale
    add_floret(bm_disk, transform)

mesh_disk = bpy.data.meshes.new("Disk_Mesh")
bm_disk.to_mesh(mesh_disk)
bm_disk.free()

obj_disk = bpy.data.objects.new("Central_Disk", mesh_disk)
bpy.context.collection.objects.link(obj_disk)
obj_disk.data.materials.append(mat_tan)


# --- 2. Create Flat Elongated White Petals ---

bm_petals = bmesh.new()

def add_petal(bm, transform, length=3.3, max_width=0.45, nu=7, nv=16):
    """Generates an elongated petal directly into the bmesh grid with ripples and longitudinal curvature."""
    grid = []
    for j in range(nv):
        v_frac = j / (nv - 1)
        
        # Width contour profile along length
        if v_frac < 0.15:
            w_factor = 0.25 + 0.75 * (v_frac / 0.15)
        elif v_frac < 0.65:
            w_factor = 1.0 - 0.15 * ((v_frac - 0.15) / 0.50)
        else:
            w_factor = 0.85 * (max(0.0, 1.0 - v_frac) / 0.35) ** 0.8
        
        w = max_width * max(w_factor, 0.02)
        y = v_frac * length
        
        # Longitudinal droop and central crease shape
        z_droop = -0.16 * (v_frac ** 1.8) + 0.08 * math.sin(v_frac * math.pi)
        
        row = []
        for i in range(nu):
            u_frac = (i / (nu - 1)) * 2.0 - 1.0  # -1.0 to 1.0
            x = u_frac * (w / 2.0)
            
            # Subtle transverse ribbing across width
            z_crease = 0.015 * math.cos(u_frac * math.pi * 2.0)
            z = z_droop + z_crease
            
            local_pos = Vector((x, y, z))
            row.append(bm.verts.new(transform @ local_pos))
        grid.append(row)
        
    for j in range(nv - 1):
        for i in range(nu - 1):
            bm.faces.new([grid[j][i], grid[j+1][i], grid[j+1][i+1], grid[j][i+1]])

# Layered arrangement of overlapping radiating petals
petal_layers = [
    {'count': 26, 'r_offset': 1.15, 'z_offset': 0.08, 'tilt': 0.12, 'len': 3.2, 'width': 0.44},
    {'count': 30, 'r_offset': 1.05, 'z_offset': 0.02, 'tilt': 0.04, 'len': 3.4, 'width': 0.46},
    {'count': 34, 'r_offset': 0.95, 'z_offset': -0.05, 'tilt': -0.04, 'len': 3.5, 'width': 0.42},
]

for layer_idx, layer in enumerate(petal_layers):
    count = layer['count']
    r_off = layer['r_offset']
    z_off = layer['z_offset']
    tilt_base = layer['tilt']
    p_len = layer['len']
    p_w = layer['width']
    
    angle_step = 2.0 * math.pi / count
    phase = (layer_idx * 0.5) * angle_step

    for p in range(count):
        angle = p * angle_step + phase + random.uniform(-0.02, 0.02)
        
        x_pos = r_off * math.cos(angle)
        y_pos = r_off * math.sin(angle)
        z_pos = z_off + random.uniform(-0.01, 0.01)

        rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_base + random.uniform(-0.03, 0.03), 4, 'X')
        rot_y = Matrix.Rotation(random.uniform(-0.04, 0.04), 4, 'Y')

        cur_len = p_len * random.uniform(0.93, 1.07)
        cur_w = p_w * random.uniform(0.92, 1.08)

        transform = Matrix.Translation((x_pos, y_pos, z_pos)) @ rot_z @ rot_x @ rot_y
        add_petal(bm_petals, transform, length=cur_len, max_width=cur_w)

mesh_petals = bpy.data.meshes.new("Petals_Mesh")
bm_petals.to_mesh(mesh_petals)
bm_petals.free()

obj_petals = bpy.data.objects.new("Petals", mesh_petals)
bpy.context.collection.objects.link(obj_petals)
obj_petals.data.materials.append(mat_white)

# Give petals thickness
mod_solid = obj_petals.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.024
mod_solid.offset = 0.0


# --- 3. Create Stem and Receptacle Calyx ---

bm_base = bmesh.new()

r_receptacle = 1.20
h_receptacle = 0.40
sides = 32
rec_rings = 5

prev_row = None
for r_i in range(rec_rings + 1):
    f = r_i / rec_rings
    r_curr = r_receptacle * (1.0 - 0.75 * (f**1.3))
    z_curr = -h_receptacle * f
    
    curr_row = [bm_base.verts.new((r_curr * math.cos(i * 2 * math.pi / sides), r_curr * math.sin(i * 2 * math.pi / sides), z_curr)) for i in range(sides)]
    if prev_row:
        for i in range(sides):
            ni = (i + 1) % sides
            bm_base.faces.new([prev_row[i], prev_row[ni], curr_row[ni], curr_row[i]])
    prev_row = curr_row

# Stem cylinder
r_stem = 0.20
len_stem = 2.0
stem_segs = 8

for s_i in range(1, stem_segs + 1):
    f = s_i / stem_segs
    z_curr = -h_receptacle - f * len_stem
    curr_row = [bm_base.verts.new((r_stem * math.cos(i * 2 * math.pi / sides), r_stem * math.sin(i * 2 * math.pi / sides), z_curr)) for i in range(sides)]
    for i in range(sides):
        ni = (i + 1) % sides
        bm_base.faces.new([prev_row[i], prev_row[ni], curr_row[ni], curr_row[i]])
    prev_row = curr_row

mesh_base = bpy.data.meshes.new("Base_Mesh")
bm_base.to_mesh(mesh_base)
bm_base.free()

obj_base = bpy.data.objects.new("Stem_And_Base", mesh_base)
bpy.context.collection.objects.link(obj_base)
obj_base.data.materials.append(mat_green)


# --- 4. Final Assembly into Single Object ---

bpy.ops.object.select_all(action='DESELECT')
obj_petals.select_set(True)
bpy.context.view_layer.objects.active = obj_petals
bpy.ops.object.modifier_apply(modifier="Solidify")

bpy.ops.object.select_all(action='DESELECT')
for obj in [obj_disk, obj_petals, obj_base]:
    obj.select_set(True)

bpy.context.view_layer.objects.active = obj_disk
bpy.ops.object.join()

flower_obj = bpy.context.active_object
flower_obj.name = "Flower"

for poly in flower_obj.data.polygons:
    poly.use_smooth = True

flower_obj.location = (0, 0, 0)
bpy.ops.object.select_all(action='DESELECT')
flower_obj.select_set(True)
