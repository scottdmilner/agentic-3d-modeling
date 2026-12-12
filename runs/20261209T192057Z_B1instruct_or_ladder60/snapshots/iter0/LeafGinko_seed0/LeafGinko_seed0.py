import bpy
import math
import mathutils

# Clear existing scene objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# PARAMETERS & GEOMETRY GENERATION
# ---------------------------------------------------------

N_stem = 20      # Rings along petiole stem
N_blade = 48     # Rings along leaf blade
N_total = N_stem + N_blade
N_theta = 72     # Angular resolution across fan width

theta_max = math.radians(64.0)  # Total fan span angle ~ 128 degrees
r_base = 0.065                 # Radius at junction between stem and blade

verts = []
verts_grid = []

for m in range(N_total + 1):
    row = []
    for j in range(N_theta + 1):
        v = j / N_theta
        theta = -theta_max + 2.0 * theta_max * v
        
        if m >= N_stem:
            # --- LEAF BLADE GEOMETRY ---
            u = (m - N_stem) / N_blade
            
            # Central notch (biloba split at theta = 0)
            d_theta = theta / 0.16
            notch = 1.0 - 0.36 * math.exp(-(d_theta ** 2))
            
            # Scalloped outer edge wave profile
            scallop = (1.0 
                       + 0.028 * math.cos(32.0 * theta) 
                       + 0.014 * math.cos(64.0 * theta) 
                       + 0.010 * math.sin(16.0 * theta))
            
            # Outer boundary radius
            R_outer = 1.0 * notch * scallop
            
            # Current radial distance
            r = r_base + u * (R_outer - r_base)
            
            # Radiating fine vein fluting / ribs
            flute_mask = 1.0 - 0.5 * math.exp(-((theta / 0.14) ** 2))
            z_flute = 0.011 * (u ** 1.2) * math.sin(48.0 * theta) * flute_mask
            
            # 3D surface curvature (arching, cupping, edge ruffle, notch dip)
            z_arch = 0.07 * u - 0.14 * (u ** 2)
            z_cup = 0.09 * (u ** 1.5) * ((theta / theta_max) ** 2)
            z_ruffle = 0.022 * (u ** 3) * math.sin(18.0 * theta + 0.4)
            z_notch_dip = -0.04 * (u ** 2) * math.exp(-((theta / 0.18) ** 2))
            
            x = r * math.sin(theta)
            y = r * math.cos(theta)
            z = z_flute + z_arch + z_cup + z_ruffle + z_notch_dip
            
        else:
            # --- PETIOLE STEM GEOMETRY ---
            t = (N_stem - m) / N_stem  # 0 at junction, 1 at stem end
            
            # Spine curve (gentle natural S-bend downwards and back)
            x_spine = 0.07 * math.sin(t * math.pi * 0.75)
            y_spine = -t * 1.45
            z_spine = -t * 0.42 - 0.14 * (t ** 1.6)
            
            # Slight stem taper towards end
            w = 1.0 - 0.45 * t
            
            # Cross-section mapping (grooved upper channel)
            x = x_spine + r_base * w * math.sin(theta)
            y = y_spine + r_base * w * math.cos(theta) * (1.0 - 0.25 * t)
            z = z_spine - 0.012 * t * math.cos(2.0 * theta)
            
        row.append((x, y, z))
    verts_grid.append(row)

# Flatten vertex list and build quads
for row in verts_grid:
    verts.extend(row)

faces = []
for m in range(N_total):
    for j in range(N_theta):
        v1 = m * (N_theta + 1) + j
        v2 = m * (N_theta + 1) + (j + 1)
        v3 = (m + 1) * (N_theta + 1) + (j + 1)
        v4 = (m + 1) * (N_theta + 1) + j
        faces.append((v1, v2, v3, v4))

# Create Mesh and Object
mesh = bpy.data.meshes.new("GinkgoLeafMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

leaf_obj = bpy.data.objects.new("GinkgoLeaf", mesh)
bpy.context.scene.collection.objects.link(leaf_obj)

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# ---------------------------------------------------------
# MODIFIERS FOR REALISTIC THICKNESS & SMOOTHNESS
# ---------------------------------------------------------

# Solidify modifier for physical leaf sheet thickness
solid_mod = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.007
solid_mod.offset = 0.0
solid_mod.use_rim = True

# Subdivision surface modifier for smooth curves and fine ridges
subsurf_mod = leaf_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 3

# ---------------------------------------------------------
# MATERIAL SETUP (Pale Yellow-Green Coloration)
# ---------------------------------------------------------

mat = bpy.data.materials.new(name="PaleYellowGreen_Ginkgo")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Pale yellow-green color
    bsdf.inputs["Base Color"].default_value = (0.72, 0.82, 0.32, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.35
    
    # Subsurface translucency for organic leaf realism in Blender 5.0
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.25
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (0.72, 0.82, 0.32)

leaf_obj.data.materials.append(mat)

# ---------------------------------------------------------
# CAMERA SETUP (Three-Quarter Perspective View)
# ---------------------------------------------------------

cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.scene.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

# Position camera for optimal 3/4 perspective view of blade and petiole curve
cam_obj.location = (1.65, -2.15, 1.25)
target_pos = mathutils.Vector((0.0, 0.25, -0.1))
direction = target_pos - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

# ---------------------------------------------------------
# LIGHTING SETUP
# ---------------------------------------------------------

# Key Light
key_light_data = bpy.data.lights.new(name="KeyLight", type='SUN')
key_light_data.energy = 3.5
key_light_data.color = (1.0, 0.98, 0.9)
key_light_obj = bpy.data.objects.new(name="KeyLight", object_data=key_light_data)
key_light_obj.location = (3.0, -2.0, 4.0)
key_light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
bpy.context.scene.collection.objects.link(key_light_obj)

# Soft Fill Light
fill_light_data = bpy.data.lights.new(name="FillLight", type='SUN')
fill_light_data.energy = 1.5
fill_light_data.color = (0.8, 0.9, 1.0)
fill_light_obj = bpy.data.objects.new(name="FillLight", object_data=fill_light_data)
fill_light_obj.location = (-3.0, -1.0, 2.0)
fill_light_obj.rotation_euler = (math.radians(60), math.radians(-30), math.radians(-45))
bpy.context.scene.collection.objects.link(fill_light_obj)

# Rim Light to highlight scalloped edge contours
rim_light_data = bpy.data.lights.new(name="RimLight", type='SUN')
rim_light_data.energy = 2.5
rim_light_data.color = (0.95, 1.0, 0.8)
rim_light_obj = bpy.data.objects.new(name="RimLight", object_data=rim_light_data)
rim_light_obj.location = (0.0, 3.0, 2.0)
rim_light_obj.rotation_euler = (math.radians(-40), math.radians(0), math.radians(180))
bpy.context.scene.collection.objects.link(rim_light_obj)

# Select the leaf object as active
leaf_obj.select_set(True)
bpy.context.view_layer.objects.active = leaf_obj
