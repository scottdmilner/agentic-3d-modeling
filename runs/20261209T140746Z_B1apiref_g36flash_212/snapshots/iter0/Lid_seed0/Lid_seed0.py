import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ---------------------------------------------------------
# 1. Scene Setup & Clearing
# ---------------------------------------------------------
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m, do_unlink=True)

bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# 2. Materials Setup (Blender 5.0 Compliant)
# ---------------------------------------------------------
def create_mat(name, color, metallic=0.0, roughness=0.3):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

mat_pink_beige = create_mat("Lid_PinkBeige", (0.91, 0.82, 0.77, 1.0), metallic=0.0, roughness=0.22)
mat_rim_metal  = create_mat("Rim_Metal",     (0.85, 0.86, 0.88, 1.0), metallic=0.95, roughness=0.15)
mat_knob_pink  = create_mat("Knob_Pink",     (0.92, 0.42, 0.54, 1.0), metallic=0.0, roughness=0.25)
mat_knob_blue  = create_mat("Knob_DarkBlue", (0.06, 0.10, 0.32, 1.0), metallic=0.0, roughness=0.25)

# ---------------------------------------------------------
# 3. Object & Mesh Initialization
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("PotLidMesh")
obj = bpy.data.objects.new("PotLid", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Assign materials to slots (Indices: 0=PinkBeige, 1=Metal, 2=KnobPink, 3=KnobBlue)
mesh.materials.append(mat_pink_beige)
mesh.materials.append(mat_rim_metal)
mesh.materials.append(mat_knob_pink)
mesh.materials.append(mat_knob_blue)

bm = bmesh.new()

# Helper function to compute face center point
def get_face_center(face):
    return sum((v.co for v in face.verts), Vector((0.0, 0.0, 0.0))) / len(face.verts)

# Helper function to revolve a 2D profile around Z axis
def spin_profile(bm_target, profile_pts, steps=64):
    verts = []
    for r, z in profile_pts:
        v = bm_target.verts.new((r, 0.0, z))
        verts.append(v)
    
    edges = []
    for i in range(len(verts) - 1):
        if abs(profile_pts[i][0]) < 1e-5 and abs(profile_pts[i+1][0]) < 1e-5:
            continue
        e = bm_target.edges.new((verts[i], verts[i+1]))
        edges.append(e)
    
    bmesh.ops.spin(
        bm_target,
        geom=edges + verts,
        angle=2.0 * math.pi,
        steps=steps,
        axis=(0.0, 0.0, 1.0),
        cent=(0.0, 0.0, 0.0)
    )

# ---------------------------------------------------------
# 4. Generate Main Lid Profile & Geometry
# ---------------------------------------------------------
lid_profile = []
N_dome = 24
R_dome = 0.136
H_dome = 0.020

# Top domed surface curve
for i in range(N_dome + 1):
    u = i / N_dome
    r = R_dome * u
    z = H_dome * (1.0 - u**1.6)
    lid_profile.append((r, z))

# Stainless steel outer rim wrap profile
lid_profile.extend([
    (0.137, 0.018),
    (0.139, 0.014),
    (0.142, 0.005),
    (0.145, -0.004),
    (0.148, -0.006),
    (0.150, -0.002),
    (0.150, 0.003),
    (0.148, 0.007),
    (0.144, 0.009),
    (0.139, 0.010),
])

# Inner underside dome curve (3mm uniform shell thickness)
for i in range(N_dome, -1, -1):
    u = i / N_dome
    r = R_dome * u
    z = H_dome * (1.0 - u**1.6) - 0.003
    lid_profile.append((r, z))

spin_profile(bm, lid_profile, steps=64)

# ---------------------------------------------------------
# 5. Generate Knob Handle Profile & Geometry
# ---------------------------------------------------------
knob_profile = [
    (0.000, 0.0200),  # Base washer center
    (0.017, 0.0200),  # Washer bottom outer edge
    (0.017, 0.0235),  # Washer top outer edge
    (0.011, 0.0235),  # Stem base inset
    (0.010, 0.0270),  # Stem narrow neck
    (0.014, 0.0330),  # Stem upper flare
    (0.019, 0.0340),  # Dark blue accent ring bottom step
    (0.019, 0.0380),  # Dark blue accent ring top step
    (0.023, 0.0390),  # Pink knob body bottom flare
    (0.025, 0.0480),  # Pink knob mid body
    (0.025, 0.0560),  # Pink knob upper body
    (0.023, 0.0600),  # Rounded top shoulder
    (0.018, 0.0620),  # Top surface outer ring
    (0.014, 0.0620),  # Top inset rim drop start
    (0.014, 0.0605),  # Top inset floor outer radius
    (0.000, 0.0605),  # Top inset center apex
]

spin_profile(bm, knob_profile, steps=64)

# ---------------------------------------------------------
# 6. Generate Steam Vent Grommet
# ---------------------------------------------------------
vent_r = 0.08
u_v = vent_r / R_dome
vent_z = H_dome * (1.0 - u_v**1.6)
vent_center = Vector((vent_r, 0.0, vent_z))
slope = -H_dome * 1.6 * (u_v**0.6) / R_dome
tilt_angle = math.atan(slope)

rot_m = Matrix.Rotation(tilt_angle, 3, 'Y')

grommet_profile = [
    (0.0022, -0.002),
    (0.0045, -0.002),
    (0.0048, -0.001),
    (0.0048,  0.002),
    (0.0042,  0.003),
    (0.0022,  0.003),
    (0.0022, -0.002)
]

grommet_verts = []
for r_loc, z_loc in grommet_profile:
    loc_pos = Vector((r_loc, 0.0, z_loc))
    world_pos = vent_center + rot_m @ loc_pos
    v = bm.verts.new(world_pos)
    grommet_verts.append(v)

grommet_edges = []
for i in range(len(grommet_verts) - 1):
    e = bm.edges.new((grommet_verts[i], grommet_verts[i+1]))
    grommet_edges.append(e)

vent_axis = rot_m @ Vector((0.0, 0.0, 1.0))

bmesh.ops.spin(
    bm,
    geom=grommet_edges + grommet_verts,
    angle=2.0 * math.pi,
    steps=32,
    axis=vent_axis,
    cent=vent_center
)

# ---------------------------------------------------------
# 7. Clean Mesh Topology & Assign Face Materials
# ---------------------------------------------------------
# Weld apex / coincident vertices
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0006)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Precise face material assignment using geometric height and radial bounds
for f in bm.faces:
    center = get_face_center(f)
    cx, cy, cz = center.x, center.y, center.z
    cr = math.sqrt(cx*cx + cy*cy)

    dist_vent = (center - vent_center).length
    if dist_vent < 0.010:
        f.material_index = 1  # Rim_Metal (grommet)
    elif cz > 0.0245:
        if cz > 0.060:
            if cr < 0.016:
                f.material_index = 3  # Knob_DarkBlue (top cap inset)
            else:
                f.material_index = 2  # Knob_Pink (top shoulder)
        elif cz > 0.0385:
            f.material_index = 2  # Knob_Pink (main knob body)
        else:
            f.material_index = 3  # Knob_DarkBlue (stem & accent band)
    elif cz > 0.019 and cr <= 0.018 and dist_vent > 0.02:
        f.material_index = 1  # Rim_Metal (knob base washer)
    elif cr > 0.136:
        f.material_index = 1  # Rim_Metal (outer rim of lid)
    else:
        f.material_index = 0  # Lid_PinkBeige (main domed disc)

# Set smooth shading
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()
mesh.update()

bpy.ops.object.shade_smooth()
