import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing objects in scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# Parameters for Terebra Auger Shell
total_height = 10.0
base_radius = 1.3
num_turns = 14.5
taper_exp = 0.85

Nz = 280
Ntheta = 64

verts = []
faces = []

# Apex tip vertex at top
apex_z = total_height
verts.append((0.0, 0.0, apex_z))

# Generate continuous solid surface grid from tip to base
for i in range(1, Nz + 1):
    t = i / Nz
    z_nominal = total_height * (1.0 - t)
    
    r_base = base_radius * math.pow(t, taper_exp)
    phi = num_turns * 2.0 * math.pi * t
    
    aperture_factor = max(0.0, (t - 0.82) / 0.18)
    aperture_blend = math.pow(aperture_factor, 1.5)
    
    for j in range(Ntheta):
        theta = (j / Ntheta) * 2.0 * math.pi
        
        angle_whorl = phi + theta
        whorl_phase = angle_whorl % (2.0 * math.pi)
        
        # Continuous rounded whorl profile separated by suture grooves
        whorl_profile = 1.0 + 0.11 * math.sin(whorl_phase - 0.7) - 0.045 * math.cos(2.0 * whorl_phase)
        
        # Axial costae / growth ribs
        rib_count = 18.0
        rib_phase = rib_count * theta + 2.2 * phi
        rib_shape = math.pow(max(0.0, math.cos(rib_phase)), 2.5)
        rib_fade = min(1.0, t / 0.06) * (1.0 - 0.7 * aperture_blend)
        rib_disp = 0.038 * r_base * rib_shape * rib_fade
        
        # Fine spiral cords along growth lines
        cord_disp = 0.007 * r_base * math.sin(10.0 * whorl_phase) * rib_fade
        
        r_val = r_base * whorl_profile + rib_disp + cord_disp
        z_val = z_nominal + 0.03 * r_base * math.sin(whorl_phase)
        
        # Base aperture opening & columella sculpting
        if aperture_blend > 0:
            sin_th = math.sin(theta)
            cos_th = math.cos(theta)
            
            if sin_th > 0:
                # Outer lip flares outward and extends down
                lip_flare = 0.28 * base_radius * aperture_blend * math.pow(sin_th, 0.8)
                r_val += lip_flare
                z_val -= 0.18 * aperture_blend * math.pow(sin_th, 1.2)
            else:
                # Inner lip folds inward around central columella axis
                contract = aperture_blend * math.pow(-sin_th, 0.9)
                r_columella = 0.18 * base_radius * t
                r_val = (1.0 - contract) * r_val + contract * r_columella
                z_val += 0.06 * aperture_blend * cos_th
        
        x = r_val * math.cos(theta)
        y = r_val * math.sin(theta)
        
        verts.append((x, y, z_val))

# Apex tip triangle fan
for j in range(Ntheta):
    next_j = (j + 1) % Ntheta
    faces.append([0, 1 + j, 1 + next_j])

# Continuous shell body quad faces
for i in range(1, Nz):
    ring_curr = 1 + (i - 1) * Ntheta
    ring_next = 1 + i * Ntheta
    for j in range(Ntheta):
        next_j = (j + 1) % Ntheta
        v1 = ring_curr + j
        v2 = ring_curr + next_j
        v3 = ring_next + next_j
        v4 = ring_next + j
        faces.append([v1, v2, v3, v4])

# Construct BMesh object
mesh = bpy.data.meshes.new("AugerShellMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

shell_obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(shell_obj)
bpy.context.view_layer.objects.active = shell_obj
shell_obj.select_set(True)

bpy.ops.object.shade_smooth()

# Solidify modifier to give shell realistic wall thickness and solid aperture rim
solid_mod = shell_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.035
solid_mod.offset = -1.0

# Subdivision surface modifier for smooth realistic geometry
subsurf_mod = shell_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# Orient and center object at origin for presentation
shell_obj.rotation_euler = (math.radians(20), math.radians(-30), math.radians(35))
bpy.context.view_layer.update()

bbox = [shell_obj.matrix_world @ Vector(corner) for corner in shell_obj.bound_box]
centroid = sum(bbox, Vector()) / len(bbox)
shell_obj.location = shell_obj.location - centroid