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

def create_floret_template():
    """Builds a single detailed disc floret template with 6 sides and a flared rim."""
    bm = bmesh.new()
    sides = 6
    r_base, r_mid, r_top = 0.022, 0.026, 0.036
    h_base, h_mid, h_top = 0.0, 0.12, 0.18
    
    v_bot = [bm.verts.new((r_base * math.cos(i*2*math.pi/sides), r_base * math.sin(i*2*math.pi/sides), h_base)) for i in range(sides)]
    v_mid = [bm.verts.new((r_mid * math.cos(i*2*math.pi/sides), r_mid * math.sin(i*2*math.pi/sides), h_mid)) for i in range(sides)]
    v_top = [bm.verts.new((r_top * math.cos((i+0.5)*2*math.pi/sides), r_top * math.sin((i+0.5)*2*math.pi/sides), h_top)) for i in range(sides)]
    v_center = bm.verts.new((0, 0, h_mid * 1.05))

    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new([v_bot[i], v_bot[ni], v_mid[ni], v_mid[i]])
        bm.faces.new([v_mid[i], v_mid[ni], v_top[ni], v_top[i]])
        bm.faces.new([v_top[i], v_top[ni], v_center])

    return bm

bm_disk = bmesh.new()

# Underlying dome geometry
r_segments = 24
rings = 14
R_DISK = 1.30
H_DOME = 0.42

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

# Pack disc florets using Fibonacci spiral (Phyllotaxis)
floret_tmpl = create_floret_template()
tmpl_verts = [v.co.copy() for v in floret_tmpl.verts]
tmpl_faces = [[v.index for v in f.verts] for f in floret_tmpl.faces]

N_FLORETS = 1150
GOLDEN_ANGLE = 2.39996323

for i in range(N_FLORETS):
    frac = (i + 0.5) / N_FLORETS
    r = R_DISK * 0.97 * math.sqrt(frac)
    theta = i * GOLDEN_ANGLE

    x = r * math.cos(theta)
    y = r * math.sin(theta)
    z = H_DOME * (1.0 - (r / R_DISK)**2.0)

    # Align floret orientation to surface normal of the dome
    dzdr = -2.0 * H_DOME * r / (R_DISK ** 2.0)
    norm = Vector((-dzdr * math.cos(theta), -dzdr * math.sin(theta), 1.0)).normalized()

    rot = norm.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    rot_z = Matrix.Rotation(random.uniform(0, math.pi * 2), 4, 'Z')

    # Scale profile: slightly larger toward edge, smaller in center
    s_r = (0.65 + 0.45 * (r / R_DISK)) * random.uniform(0.9, 1.1)
    s_z = (0.70 + 0.40 * (r / R_DISK)) * random.uniform(0.9, 1.1)
    mat_scale = Matrix.Scale(s_r, 4, (1,0,0)) @ Matrix.Scale(s_r, 4, (0,1,0)) @ Matrix.Scale(s_z, 4, (0,0,1))

    transform = Matrix.Translation((x, y, z)) @ rot @ rot_z @ mat_scale

    v_start = len(bm_disk.verts)
    for vco in tmpl_verts:
        bm_disk.verts.new(transform @ vco)
    bm_disk.verts.ensure_lookup_table()

    for f_indices in tmpl_faces:
        bm_disk.faces.new([bm_disk.verts[v_start + idx] for idx in f_indices])

floret_tmpl.free()

mesh_disk = bpy.data.meshes.new("Disk_Mesh")
bm_disk.to_mesh(mesh_disk)
bm_disk.free()

obj_disk = bpy.data.objects.new("Central_Disk", mesh_disk)
bpy.context.collection.objects.link(obj_disk)
obj_disk.data.materials.append(mat_tan)


# --- 2. Create Flat Elongated White Petals ---

def create_petal_mesh(nu=9, nv=22, length=3.5, max_width=0.48):
    """Generates an elongated petal mesh with longitudinal ripples and edge curve."""
    bm = bmesh.new()
    grid = []
    
    for j in range(nv):
        v_frac = j / (nv - 1)
        row = []
        
        # Contour width profile
        if v_frac < 0.12:
            w_factor = 0.2 + 0.8 * (v_frac / 0.12)
        elif v_frac < 0.70:
            w_factor = 1.0 - 0.12 * ((v_frac - 0.12) / 0.58)
        else:
            w_factor = 0.88 * ((1.0 - v_frac) / 0.30) ** 0.85
        
        w = max_width * max(w_factor, 0.01)
        
        # Longitudinal bending/droop
        z_curve = -0.15 * (v_frac ** 2.0) + 0.10 * math.sin(v_frac * math.pi)
        
        for i in range(nu):
            u_frac = (i / (nu - 1)) * 2.0 - 1.0  # Range -1 to 1
            x = u_frac * (w / 2.0)
            y = v_frac * length
            
            # Surface ripples (subtle longitudinal striations)
            z_ribs = 0.012 * math.cos(u_frac * math.pi * 3.0) * (1.0 - 0.4 * v_frac)
            z_arch = -0.02 * (u_frac ** 2.0)
            z = z_curve + z_ribs + z_arch
            
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for j in range(nv - 1):
        for i in range(nu - 1):
            bm.faces.new([grid[j][i], grid[j+1][i], grid[j+1][i+1], grid[j][i+1]])

    return bm

bm_petals = bmesh.new()

petal_tmpl = create_petal_mesh(nu=9, nv=22, length=3.4, max_width=0.46)
p_verts = [v.co.copy() for v in petal_tmpl.verts]
p_faces = [[v.index for v in f.verts] for f in petal_tmpl.faces]

# Layers of overlapping radiating petals
petal_layers = [
    {'count': 26, 'r_offset': 1.18, 'z_offset': 0.08, 'tilt': 0.14, 'scale': (0.95, 0.92, 1.0)},
    {'count': 30, 'r_offset': 1.08, 'z_offset': 0.01, 'tilt': 0.05, 'scale': (1.00, 1.00, 1.0)},
    {'count': 32, 'r_offset': 0.98, 'z_offset': -0.06, 'tilt': -0.04, 'scale': (1.05, 1.06, 1.0)},
]

for layer_idx, layer in enumerate(petal_layers):
    count = layer['count']
    r_off = layer['r_offset']
    z_off = layer['z_offset']
    tilt_base = layer['tilt']
    sc_x, sc_y, sc_z = layer['scale']
    
    angle_step = 2.0 * math.pi / count
    phase = (layer_idx * 0.5) * angle_step

    for p in range(count):
        angle = p * angle_step + phase + random.uniform(-0.03, 0.03)
        
        x_pos = r_off * math.cos(angle)
        y_pos = r_off * math.sin(angle)
        z_pos = z_off + random.uniform(-0.015, 0.015)

        rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_base + random.uniform(-0.03, 0.03), 4, 'X')
        rot_y = Matrix.Rotation(random.uniform(-0.05, 0.05), 4, 'Y')

        sx = sc_x * random.uniform(0.92, 1.08)
        sy = sc_y * random.uniform(0.92, 1.08)
        sz = sc_z * random.uniform(0.85, 1.15)
        mat_s = Matrix.Scale(sx, 4, (1,0,0)) @ Matrix.Scale(sy, 4, (0,1,0)) @ Matrix.Scale(sz, 4, (0,0,1))

        transform = Matrix.Translation((x_pos, y_pos, z_pos)) @ rot_z @ rot_x @ rot_y @ mat_s

        v_start = len(bm_petals.verts)
        for vco in p_verts:
            bm_petals.verts.new(transform @ vco)
        bm_petals.verts.ensure_lookup_table()

        for f_indices in p_faces:
            bm_petals.faces.new([bm_petals.verts[v_start + idx] for idx in f_indices])

petal_tmpl.free()

mesh_petals = bpy.data.meshes.new("Petals_Mesh")
bm_petals.to_mesh(mesh_petals)
bm_petals.free()

obj_petals = bpy.data.objects.new("Petals", mesh_petals)
bpy.context.collection.objects.link(obj_petals)
obj_petals.data.materials.append(mat_white)

# Give petals physical thickness via modifier
mod_solid = obj_petals.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.024
mod_solid.offset = 0.0


# --- 3. Create Stem and Underbody Calyx ---

bm_base = bmesh.new()

r_receptacle = 1.25
h_receptacle = 0.45
sides = 32
rec_rings = 5

# Receptacle cup
for r_i in range(rec_rings + 1):
    f = r_i / rec_rings
    r_curr = r_receptacle * (1.0 - 0.72 * (f**1.4))
    z_curr = -h_receptacle * f
    
    row = [bm_base.verts.new((r_curr * math.cos(i * 2 * math.pi / sides), r_curr * math.sin(i * 2 * math.pi / sides), z_curr)) for i in range(sides)]
    if r_i > 0:
        prev_row = [bm_base.verts[v_idx] for v_idx in range((r_i-1)*sides, r_i*sides)]
        for i in range(sides):
            ni = (i + 1) % sides
            bm_base.faces.new([prev_row[i], prev_row[ni], row[ni], row[i]])

# Stem extension downward
r_stem = 0.22
len_stem = 2.2
stem_segs = 10
for s_i in range(stem_segs + 1):
    f = s_i / stem_segs
    z_curr = -h_receptacle - f * len_stem
    row = [bm_base.verts.new((r_stem * math.cos(i * 2 * math.pi / sides), r_stem * math.sin(i * 2 * math.pi / sides), z_curr)) for i in range(sides)]
    if s_i > 0 or rec_rings > 0:
        prev_row = [bm_base.verts[v_idx] for v_idx in range(len(bm_base.verts) - 2*sides, len(bm_base.verts) - sides)]
        for i in range(sides):
            ni = (i + 1) % sides
            bm_base.faces.new([prev_row[i], prev_row[ni], row[ni], row[i]])

mesh_base = bpy.data.meshes.new("Base_Mesh")
bm_base.to_mesh(mesh_base)
bm_base.free()

obj_base = bpy.data.objects.new("Stem_And_Base", mesh_base)
bpy.context.collection.objects.link(obj_base)
obj_base.data.materials.append(mat_green)


# --- 4. Final Assembly into Single Object ---

# Apply solidify modifier on petals before joining
bpy.context.view_layer.objects.active = obj_petals
bpy.ops.object.modifier_apply(modifier="Solidify")

# Select all parts and join into one unified flower object
bpy.ops.object.select_all(action='DESELECT')
for obj in [obj_disk, obj_petals, obj_base]:
    obj.select_set(True)

bpy.context.view_layer.objects.active = obj_disk
bpy.ops.object.join()

flower_obj = bpy.context.active_object
flower_obj.name = "Flower"

# Set smooth shading for all faces
for poly in flower_obj.data.polygons:
    poly.use_smooth = True

flower_obj.location = (0, 0, 0)
bpy.ops.object.select_all(action='DESELECT')
flower_obj.select_set(True)
