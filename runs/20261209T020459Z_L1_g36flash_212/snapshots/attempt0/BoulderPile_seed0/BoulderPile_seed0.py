import bpy
import bmesh
import mathutils
import random
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# Set seed for reproducible procedural generation
random.seed(101)

def create_material(name, color, roughness=0.75, metallic=0.04):
    """Creates a basic material with specified PBR properties."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

# Create color palette: Pale white-gray on one side, Dark near-black on the other
mat_white_1 = create_material("Rock_White_Primary", (0.88, 0.87, 0.85, 1.0), roughness=0.82, metallic=0.02)
mat_white_2 = create_material("Rock_White_Secondary", (0.74, 0.75, 0.73, 1.0), roughness=0.78, metallic=0.02)
mat_dark_1  = create_material("Rock_Dark_Primary", (0.04, 0.04, 0.05, 1.0), roughness=0.55, metallic=0.08)
mat_dark_2  = create_material("Rock_Dark_Secondary", (0.08, 0.08, 0.09, 1.0), roughness=0.65, metallic=0.05)

white_mats = [mat_white_1, mat_white_2]
dark_mats  = [mat_dark_1, mat_dark_2]

def create_angular_rock(name, size, aspect_ratio, cuts=12):
    """Procedurally generates an angular rock mesh by iteratively bisecting a bounding volume."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    # Scale initial box to desired non-uniform dimensions
    sx, sy, sz = aspect_ratio
    for v in bm.verts:
        v.co.x *= sx * size
        v.co.y *= sy * size
        v.co.z *= sz * size
        
    max_dim = max(aspect_ratio) * size
    
    # Perform random planar cuts to slice off sharp facets
    for _ in range(cuts):
        nx = random.uniform(-1.0, 1.0)
        ny = random.uniform(-1.0, 1.0)
        nz = random.uniform(-1.0, 1.0)
        norm = mathutils.Vector((nx, ny, nz)).normalized()
        
        # Distance of cut plane from local origin
        dist = random.uniform(0.32, 0.56) * max_dim
        pt = norm * dist
        
        bmesh.ops.bisect(
            bm,
            geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
            plane_co=pt,
            plane_no=norm,
            clear_outer=True
        )
        
    # Micro-jitter vertices for subtle surface roughness
    noise_scale = size * 0.035
    for v in bm.verts:
        v.co += mathutils.Vector((
            random.uniform(-noise_scale, noise_scale),
            random.uniform(-noise_scale, noise_scale),
            random.uniform(-noise_scale, noise_scale)
        ))
        
    bmesh.ops.reorient_faces(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    
    # Set flat shading to accentuate sharp geometric facets
    for f in mesh.polygons:
        f.use_smooth = False
        
    return obj

# Root assembly container
assembly = bpy.data.objects.new("Scattered_Rock_Pile", None)
bpy.context.collection.objects.link(assembly)

# Parameters for rock scatter distribution
num_rocks = 85

for i in range(num_rocks):
    # Determine size class: key anchor boulders, medium rocks, small chips
    if i < 8:
        size = random.uniform(0.50, 0.90)
        cuts = random.randint(14, 20)
    elif i < 35:
        size = random.uniform(0.22, 0.45)
        cuts = random.randint(9, 15)
    else:
        size = random.uniform(0.06, 0.20)
        cuts = random.randint(6, 10)
        
    aspect = (
        random.uniform(0.65, 1.45),
        random.uniform(0.65, 1.45),
        random.uniform(0.40, 0.95)
    )
    
    rock_obj = create_angular_rock(f"Rock_{i:03d}", size, aspect, cuts)
    
    # Apply arbitrary 3D rotation for organic variance
    rock_obj.rotation_euler = (
        random.uniform(0, 2 * math.pi),
        random.uniform(0, 2 * math.pi),
        random.uniform(0, 2 * math.pi)
    )
    bpy.context.view_layer.update()
    
    # Radial distribution with slight elliptical spread
    radius = math.sqrt(random.uniform(0.05, 1.0)) * 2.4
    angle = random.uniform(0, 2 * math.pi)
    
    x_pos = radius * math.cos(angle) * 1.25
    y_pos = radius * math.sin(angle) * 0.85
    
    # Mound height profile (tapered towards edges to form a loose pile)
    dist_center = math.hypot(x_pos, y_pos)
    mound_z = max(0.0, (2.0 - dist_center) * 0.18) if dist_center < 2.0 else 0.0
    
    rock_obj.location = mathutils.Vector((x_pos, y_pos, mound_z))
    bpy.context.view_layer.update()
    
    # Ground alignment: align lowest vertex to ground level (z = mound_z)
    matrix_world = rock_obj.matrix_world
    min_z = min((matrix_world @ v.co).z for v in rock_obj.data.vertices)
    target_z = mound_z + random.uniform(0.0, 0.02)
    rock_obj.location.z += (target_z - min_z)
    
    # Color split logic along the X-axis:
    # Negative X: Pale White-Gray | Positive X: Dark Near-Black
    split_margin = 0.12
    if x_pos < -split_margin:
        selected_mat = random.choice(white_mats)
    elif x_pos > split_margin:
        selected_mat = random.choice(dark_mats)
    else:
        # Natural transition zone mixing near X = 0
        p_dark = (x_pos + split_margin) / (2.0 * split_margin)
        selected_mat = random.choice(dark_mats) if random.random() < p_dark else random.choice(white_mats)
        
    rock_obj.data.materials.append(selected_mat)
    rock_obj.parent = assembly
