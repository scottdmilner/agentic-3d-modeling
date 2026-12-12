import bpy
import bmesh
import math

# Clear existing objects, meshes, and materials
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_bowl_profile():
    """
    Generates a 2D cross-section profile of the deep serving bowl.
    Returns a list of tuples: (radius, height, material_index)
    Material Index 0: Deep Blue-Gray Interior Glaze
    Material Index 1: Dark Slate/Charcoal Exterior
    """
    pts = []
    
    # 1. Inner center floor (radius: 0.0 -> 0.8, height: 0.25 -> 0.32)
    n_bottom = 12
    for i in range(n_bottom):
        t = i / n_bottom
        r = 0.8 * t
        z = 0.25 + 0.07 * (t ** 2)
        pts.append((r, z, 0))
        
    # 2. Inner deep wall curve (radius: 0.8 -> 2.12, height: 0.32 -> 1.95)
    n_in_wall = 28
    for i in range(n_in_wall):
        t = (i + 1) / n_in_wall
        r = 0.8 + (2.12 - 0.8) * (0.4 * t + 0.6 * (t ** 1.6))
        z = 0.32 + (1.95 - 0.32) * (0.25 * t + 0.75 * (t ** 1.35))
        pts.append((r, z, 0))
        
    # 3. Wide rounded rim transition (arc curving over the lip)
    n_rim = 16
    center_r = 2.12
    center_z = 1.93
    rim_radius_r = 0.15
    rim_radius_z = 0.16
    for i in range(n_rim + 1):
        t = i / n_rim
        angle = math.radians(125 - t * 160)
        r = center_r + rim_radius_r * math.cos(angle)
        z = center_z + rim_radius_z * math.sin(angle)
        mat = 0 if t <= 0.7 else 1
        pts.append((r, z, mat))
        
    # 4. Outer smooth curved wall (radius: 2.24 -> 0.90, height: 1.83 -> 0.08)
    # Using a non-linear curvature so the exterior bulges smoothly outward like a ceramic bowl
    n_out_wall = 32
    for i in range(1, n_out_wall + 1):
        t = i / n_out_wall   # 0 at top rim, 1 at foot base
        u = 1.0 - t          # 1 at top rim, 0 at foot base
        shape = 1.3 * (u ** 0.6) - 0.3 * (u ** 1.5)
        r = 0.90 + (2.24 - 0.90) * shape
        z = 1.83 - (1.83 - 0.08) * t
        pts.append((r, z, 1))
        
    # 5. Small circular flat base (foot ring profile)
    pts.append((0.86, 0.0, 1))   # Outer foot edge drop
    pts.append((0.76, 0.0, 1))   # Flat contact ring bottom
    pts.append((0.72, 0.05, 1))  # Recessed inner foot step
    
    # 6. Recessed bottom floor to center (radius: 0.72 -> 0.0, height: 0.05 -> 0.06)
    n_recess = 10
    for i in range(1, n_recess + 1):
        t = i / n_recess
        r = 0.72 * (1.0 - t)
        z = 0.05 + 0.01 * (1.0 - t)
        pts.append((r, z, 1))
        
    return pts

# Profile parameters and rotational resolution
profile_pts = get_bowl_profile()
N_theta = 96

bm = bmesh.new()

# Create vertices ring by ring
ring_verts = []
for k, (r, z, mat) in enumerate(profile_pts):
    if abs(r) < 1e-6:
        # Central pole vertex for floor center
        v = bm.verts.new((0.0, 0.0, z))
        ring_verts.append([v])
    else:
        ring = []
        for i in range(N_theta):
            angle = 2.0 * math.pi * i / N_theta
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        ring_verts.append(ring)

bm.verts.ensure_lookup_table()

# Create quad faces between rings and triangle fans at the poles
for k in range(len(profile_pts) - 1):
    r_curr = profile_pts[k][0]
    r_next = profile_pts[k+1][0]
    mat_id = profile_pts[k][2]
    
    verts_curr = ring_verts[k]
    verts_next = ring_verts[k+1]
    
    if abs(r_curr) < 1e-6:
        v_center = verts_curr[0]
        for i in range(N_theta):
            i_next = (i + 1) % N_theta
            f = bm.faces.new((v_center, verts_next[i_next], verts_next[i]))
            f.material_index = mat_id
    elif abs(r_next) < 1e-6:
        v_center = verts_next[0]
        for i in range(N_theta):
            i_next = (i + 1) % N_theta
            f = bm.faces.new((v_center, verts_curr[i], verts_curr[i_next]))
            f.material_index = mat_id
    else:
        for i in range(N_theta):
            i_next = (i + 1) % N_theta
            v1 = verts_curr[i]
            v2 = verts_curr[i_next]
            v3 = verts_next[i_next]
            v4 = verts_next[i]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = mat_id

# Recalculate face normals for consistent orientation
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Transfer BMesh to new object
mesh = bpy.data.meshes.new("DeepServingBowlMesh")
bm.to_mesh(mesh)
bm.free()

bowl_obj = bpy.data.objects.new("DeepServingBowl", mesh)
bpy.context.scene.collection.objects.link(bowl_obj)

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for refined smooth finish
subsurf = bowl_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.render_levels = 2
subsurf.levels = 1

# Material 0: Deep Blue-Gray Interior Ceramic Glaze
mat_int = bpy.data.materials.new(name="Interior_BlueGray_Glaze")
mat_int.use_nodes = True
nodes_int = mat_int.node_tree.nodes
bsdf_int = nodes_int.get("Principled BSDF")
if bsdf_int:
    bsdf_int.inputs["Base Color"].default_value = (0.05, 0.12, 0.20, 1.0)
    bsdf_int.inputs["Roughness"].default_value = 0.16
    if "Coat Weight" in bsdf_int.inputs:
        bsdf_int.inputs["Coat Weight"].default_value = 0.4

# Material 1: Dark Slate/Charcoal Matte Exterior
mat_ext = bpy.data.materials.new(name="Exterior_Dark_Slate")
mat_ext.use_nodes = True
nodes_ext = mat_ext.node_tree.nodes
bsdf_ext = nodes_ext.get("Principled BSDF")
if bsdf_ext:
    bsdf_ext.inputs["Base Color"].default_value = (0.03, 0.032, 0.038, 1.0)
    bsdf_ext.inputs["Roughness"].default_value = 0.55

# Assign materials to bowl object
bowl_obj.data.materials.append(mat_int)
bowl_obj.data.materials.append(mat_ext)

# Set up elevated three-quarter perspective camera view
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.scene.collection.objects.link(cam_obj)

cam_obj.location = (3.8, -4.6, 3.4)
cam_obj.rotation_euler = (math.radians(56), math.radians(0), math.radians(40))
bpy.context.scene.camera = cam_obj

# Add three-point directional sun lights
key_light_data = bpy.data.lights.new(name="Key_Light", type='SUN')
key_light_data.energy = 3.5
key_light_data.color = (1.0, 0.96, 0.90)
key_light_obj = bpy.data.objects.new("Key_Light", key_light_data)
key_light_obj.location = (4.0, -3.0, 5.0)
key_light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
bpy.context.scene.collection.objects.link(key_light_obj)

fill_light_data = bpy.data.lights.new(name="Fill_Light", type='SUN')
fill_light_data.energy = 1.2
fill_light_data.color = (0.85, 0.92, 1.0)
fill_light_obj = bpy.data.objects.new("Fill_Light", fill_light_data)
fill_light_obj.location = (-4.0, -2.0, 4.0)
fill_light_obj.rotation_euler = (math.radians(50), math.radians(-30), math.radians(-40))
bpy.context.scene.collection.objects.link(fill_light_obj)

# Make bowl the active selected object
bpy.context.view_layer.objects.active = bowl_obj
bowl_obj.select_set(True)
