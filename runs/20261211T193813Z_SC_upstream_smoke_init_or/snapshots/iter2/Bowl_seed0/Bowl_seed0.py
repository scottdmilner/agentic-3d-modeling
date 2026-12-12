import bpy
import bmesh
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

def generate_bowl_profile():
    """
    Generates a 2D cross-section profile for a deep serving bowl.
    Returns list of tuples: (radius, height, material_index)
    Material 0: Deep Blue-Gray Interior
    Material 1: Dark Slate/Charcoal Exterior
    """
    profile = []
    
    # 1. Interior floor center to inner wall edge
    n_int_floor = 10
    for i in range(n_int_floor):
        t = i / n_int_floor
        r = 0.65 * t
        z = 0.18 + 0.04 * (t ** 2)
        profile.append((r, z, 0))
        
    # 2. Deep curved inner wall
    n_int_wall = 24
    for i in range(1, n_int_wall + 1):
        t = i / n_int_wall
        r = 0.65 + (2.0 - 0.65) * (t ** 0.85)
        z = 0.22 + (1.45 - 0.22) * (t ** 1.6)
        profile.append((r, z, 0))
        
    # 3. Smooth rounded rim transition
    n_rim = 12
    rim_center_r = 2.05
    rim_center_z = 1.45
    rim_radius = 0.08
    for i in range(n_rim + 1):
        angle = math.pi * (1.0 - i / n_rim)
        r = rim_center_r + rim_radius * math.cos(angle)
        z = rim_center_z + rim_radius * math.sin(angle)
        # Transition material exactly at apex of the rim
        mat = 0 if i <= n_rim // 2 else 1
        profile.append((r, z, mat))
        
    # 4. Curved smooth exterior wall (bowed outward)
    n_ext_wall = 28
    for i in range(1, n_ext_wall + 1):
        t = i / n_ext_wall
        # Linear interpolation plus outward parabolic bulge
        r_line = 2.0 - (2.0 - 0.75) * t
        bulge = 0.18 * math.sin(t * math.pi)
        r = r_line + bulge
        z = 1.45 - (1.45 - 0.06) * t
        profile.append((r, z, 1))
        
    # 5. Base foot ring and flat bottom
    profile.append((0.75, 0.0, 1))   # Outer foot edge
    profile.append((0.68, 0.0, 1))   # Flat contact ring bottom
    profile.append((0.62, 0.04, 1))  # Inner foot recess step
    
    # 6. Recessed base bottom to center
    n_base = 8
    for i in range(1, n_base + 1):
        t = i / n_base
        r = 0.62 * (1.0 - t)
        z = 0.04 + 0.01 * (1.0 - t)
        profile.append((r, z, 1))
        
    return profile

# Reconstruct 3D Lathe Geometry
profile_pts = generate_bowl_profile()
N_theta = 96

bm = bmesh.new()
ring_verts = []

for r, z, mat in profile_pts:
    if abs(r) < 1e-5:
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

# Create quad mesh faces
for k in range(len(profile_pts) - 1):
    r_curr = profile_pts[k][0]
    r_next = profile_pts[k+1][0]
    mat_id = profile_pts[k][2]
    
    v_curr = ring_verts[k]
    v_next = ring_verts[k+1]
    
    if abs(r_curr) < 1e-5:
        v_center = v_curr[0]
        for i in range(N_theta):
            i_n = (i + 1) % N_theta
            f = bm.faces.new((v_center, v_next[i_n], v_next[i]))
            f.material_index = mat_id
    elif abs(r_next) < 1e-5:
        v_center = v_next[0]
        for i in range(N_theta):
            i_n = (i + 1) % N_theta
            f = bm.faces.new((v_center, v_curr[i], v_curr[i_n]))
            f.material_index = mat_id
    else:
        for i in range(N_theta):
            i_n = (i + 1) % N_theta
            f = bm.faces.new((v_curr[i], v_curr[i_n], v_next[i_n], v_next[i]))
            f.material_index = mat_id

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Transfer to Blender mesh
mesh = bpy.data.meshes.new("BowlMesh")
bm.to_mesh(mesh)
bm.free()

bowl_obj = bpy.data.objects.new("DeepServingBowl", mesh)
bpy.context.scene.collection.objects.link(bowl_obj)

# Smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add subdivision surface modifier
subsurf = bowl_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.render_levels = 2
subsurf.levels = 1

# Material 0: Deep Blue-Gray Interior Glaze
mat_int = bpy.data.materials.new(name="Interior_BlueGray_Glaze")
mat_int.use_nodes = True
nodes_int = mat_int.node_tree.nodes
bsdf_int = nodes_int.get("Principled BSDF")
if bsdf_int:
    bsdf_int.inputs["Base Color"].default_value = (0.04, 0.10, 0.17, 1.0)
    bsdf_int.inputs["Roughness"].default_value = 0.12
    if "Coat Weight" in bsdf_int.inputs:
        bsdf_int.inputs["Coat Weight"].default_value = 0.5

# Material 1: Dark Slate / Charcoal Exterior
mat_ext = bpy.data.materials.new(name="Exterior_Dark_Slate")
mat_ext.use_nodes = True
nodes_ext = mat_ext.node_tree.nodes
bsdf_ext = nodes_ext.get("Principled BSDF")
if bsdf_ext:
    bsdf_ext.inputs["Base Color"].default_value = (0.025, 0.027, 0.030, 1.0)
    bsdf_ext.inputs["Roughness"].default_value = 0.65

bowl_obj.data.materials.append(mat_int)
bowl_obj.data.materials.append(mat_ext)

# Set up camera view
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.scene.collection.objects.link(cam_obj)
cam_obj.location = (3.8, -4.6, 3.2)
cam_obj.rotation_euler = (math.radians(58), math.radians(0), math.radians(40))
bpy.context.scene.camera = cam_obj

# Set up lighting
key_light = bpy.data.lights.new(name="Key_Light", type='SUN')
key_light.energy = 3.5
key_light.color = (1.0, 0.96, 0.90)
key_obj = bpy.data.objects.new("Key_Light", key_light)
key_obj.location = (4.0, -3.0, 5.0)
key_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
bpy.context.scene.collection.objects.link(key_obj)

fill_light = bpy.data.lights.new(name="Fill_Light", type='SUN')
fill_light.energy = 1.2
fill_light.color = (0.85, 0.92, 1.0)
fill_obj = bpy.data.objects.new("Fill_Light", fill_light)
fill_obj.location = (-4.0, -2.0, 4.0)
fill_obj.rotation_euler = (math.radians(50), math.radians(-30), math.radians(-40))
bpy.context.scene.collection.objects.link(fill_obj)

bpy.context.view_layer.objects.active = bowl_obj
bowl_obj.select_set(True)