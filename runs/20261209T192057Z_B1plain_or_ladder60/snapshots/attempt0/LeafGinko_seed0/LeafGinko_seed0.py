import bpy
import bmesh
import math

# Clear existing scene objects and data
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# 1. Generate Ginkgo Leaf Blade Mesh
# ---------------------------------------------------------
num_u = 32          # Radial divisions
num_v = 96          # Angular divisions
theta_max = math.radians(76)  # Half-angle of fan spread
R_max = 0.09        # Maximum leaf radius (meters)

bm_blade = bmesh.new()
blade_verts = []

for i in range(num_u):
    u_norm = i / (num_u - 1)
    # Radii range from near petiole base to outer edge
    u = 0.035 + 0.965 * u_norm
    row = []
    
    for j in range(num_v):
        # Angle parameter v ranging from -1 to 1 across the fan
        v = -1.0 + 2.0 * j / (num_v - 1)
        
        # Characteristic central notch (biloba split at v=0)
        notch_depth = 0.40
        notch_width = 0.16
        notch = 1.0 - notch_depth * math.exp(-(v / notch_width)**2)
        
        # Dual-lobe shaping envelope
        lobe_profile = 1.0 - 0.14 * (abs(v) - 0.52)**2
        
        # Fine scalloped / wavy outer margin
        scallop_freq = 22.0
        scallop_amp = 0.022 * math.exp(-((abs(v) - 0.55) / 0.65)**2)
        scallop = 1.0 + scallop_amp * math.sin(scallop_freq * math.pi * v)
        
        # Combined polar radius
        r = R_max * notch * lobe_profile * scallop
        angle = v * theta_max
        
        # Cartesian XY coordinates
        x = u * r * math.sin(angle)
        y = u * r * math.cos(angle)
        
        # 3D Curvature and realistic leaf surface deformation
        z_cup = 0.016 * (u**1.8) * (1.0 - 2.1 * (v**2))      # Cupped center/edges
        z_wave = 0.005 * u * math.sin(2.0 * math.pi * v)       # Gently undulating lobes
        z_veins = 0.001 * (u**0.75) * math.sin(58.0 * math.pi * v) # Radiating vein ridges
        
        z = z_cup + z_wave + z_veins
        
        vert = bm_blade.verts.new((x, y, z))
        row.append(vert)
        
    blade_verts.append(row)

# Connect blade grid into quad faces
for i in range(num_u - 1):
    for j in range(num_v - 1):
        v1 = blade_verts[i][j]
        v2 = blade_verts[i+1][j]
        v3 = blade_verts[i+1][j+1]
        v4 = blade_verts[i][j+1]
        bm_blade.faces.new((v1, v2, v3, v4))

bm_blade.verts.ensure_lookup_table()
bm_blade.normal_update()

mesh_blade = bpy.data.meshes.new("GinkgoBladeMesh")
bm_blade.to_mesh(mesh_blade)
bm_blade.free()

obj_blade = bpy.data.objects.new("GinkgoBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

# Give blade geometric thickness using Solidify modifier
mod_solid = obj_blade.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0007
mod_solid.offset = 0

bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.modifier_apply(modifier="Solidify")

# ---------------------------------------------------------
# 2. Generate Long Thin Petiole (Stem) Mesh
# ---------------------------------------------------------
bm_stem = bmesh.new()
num_stem_seg = 28
num_stem_sides = 10
stem_length = 0.105

stem_rings = []
for s in range(num_stem_seg):
    t = s / (num_stem_seg - 1)
    
    # Curved path extending downwards from leaf base
    cx = 0.004 * math.sin(math.pi * t)
    cy = -stem_length * t
    cz = -0.008 * (t**1.3)
    
    # Natural stem taper (flared near blade connection, slender along shaft)
    r_stem = 0.0022 * (1.0 - 0.38 * t) + 0.0012 * ((1.0 - t)**3)
    
    ring = []
    for a in range(num_stem_sides):
        phi = 2.0 * math.pi * a / num_stem_sides
        sx = cx + r_stem * math.cos(phi)
        sy = cy
        sz = cz + r_stem * math.sin(phi)
        vert = bm_stem.verts.new((sx, sy, sz))
        ring.append(vert)
    stem_rings.append(ring)

# Connect stem rings into quad faces
for s in range(num_stem_seg - 1):
    for a in range(num_stem_sides):
        a_next = (a + 1) % num_stem_sides
        v1 = stem_rings[s][a]
        v2 = stem_rings[s+1][a]
        v3 = stem_rings[s+1][a_next]
        v4 = stem_rings[s][a_next]
        bm_stem.faces.new((v1, v2, v3, v4))

# Cap stem end
bm_stem.faces.new(reversed(stem_rings[-1]))

bm_stem.verts.ensure_lookup_table()
bm_stem.normal_update()

mesh_stem = bpy.data.meshes.new("GinkgoStemMesh")
bm_stem.to_mesh(mesh_stem)
bm_stem.free()

obj_stem = bpy.data.objects.new("GinkgoStem", mesh_stem)
bpy.context.collection.objects.link(obj_stem)

# ---------------------------------------------------------
# 3. Combine Geometry & Add Modifiers
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
obj_blade.select_set(True)
obj_stem.select_set(True)
bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

ginkgo_leaf = bpy.context.active_object
ginkgo_leaf.name = "GinkgoLeaf"

# Subdivision Surface for organic smoothness
mod_subsurf = ginkgo_leaf.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Apply smooth shading across all polygons
bpy.ops.object.shade_smooth()

# Orient object gracefully for three-quarter presentation perspective
ginkgo_leaf.rotation_euler = (math.radians(20), math.radians(-15), math.radians(25))

# ---------------------------------------------------------
# 4. Material Setup (Pale Yellow-Green Coloration)
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="Ginkgo_PaleYellowGreen")
mat.use_nodes = True
nodes = mat.node_tree.nodes

bsdf = nodes.get("Principled BSDF")
if bsdf:
    # Pale yellow-green coloration
    bsdf.inputs["Base Color"].default_value = (0.68, 0.76, 0.24, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.38

ginkgo_leaf.data.materials.append(mat)
