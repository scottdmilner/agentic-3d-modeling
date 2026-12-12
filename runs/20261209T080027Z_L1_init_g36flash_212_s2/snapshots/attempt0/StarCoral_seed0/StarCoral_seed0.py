import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# ==============================================================================
# CLEAR EXISTING SCENE
# ==============================================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Clear existing meshes and materials from memory
for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# Set random seed for reproducible organic variation
random.seed(42)

# ==============================================================================
# STAR POLYP MESH GENERATION (BMESH)
# ==============================================================================
def build_star_polyp_bmesh(num_rays=12, outer_radius=0.10, height=0.04):
    """
    Constructs a detailed starburst / chrysanthemum polyp mesh.
    - Central depression (mouth/cup)
    - Elevated calyx ring
    - Radiating primary star rays and secondary sub-rays
    - Smooth outer blending wall
    """
    bm = bmesh.new()
    
    n_radial = num_rays * 4  # Radial resolution for smooth star features
    n_rings = 8
    
    radii = [0.0, 0.015, 0.035, 0.055, 0.075, 0.090, 0.105, outer_radius]
    base_z = [-height * 0.6, -height * 0.4, height * 0.6, height * 1.0, height * 0.5, height * 0.2, height * 0.05, 0.0]
    
    ring_verts = []
    
    for r_idx in range(n_rings):
        r_base = radii[r_idx]
        z_base = base_z[r_idx]
        ring = []
        
        if r_idx == 0:
            v = bm.verts.new((0, 0, z_base))
            ring_verts.append([v])
            continue
            
        for i in range(n_radial):
            angle = 2.0 * math.pi * i / n_radial
            
            # Chrysanthemum starburst pattern: primary rays + secondary sub-rays
            star_mod = (0.60 * math.cos(num_rays * angle) + 
                        0.30 * math.cos(num_rays * 2 * angle) +
                        0.10 * math.sin(num_rays * 3 * angle))
            
            # Apply star modulation to intermediate rings (calyx & radiating septa)
            if 2 <= r_idx <= 5:
                r_eff = r_base * (1.0 + 0.32 * star_mod)
                z_eff = z_base + (height * 0.35) * star_mod
            elif r_idx == 6:
                r_eff = r_base * (1.0 + 0.15 * star_mod)
                z_eff = z_base + (height * 0.15) * star_mod
            else:
                r_eff = r_base
                z_eff = z_base
                
            x = r_eff * math.cos(angle)
            y = r_eff * math.sin(angle)
            v = bm.verts.new((x, y, z_eff))
            ring.append(v)
            
        ring_verts.append(ring)
        
    # Build central fan (center vertex to inner ring)
    center_v = ring_verts[0][0]
    for i in range(n_radial):
        i_next = (i + 1) % n_radial
        bm.faces.new([center_v, ring_verts[1][i], ring_verts[1][i_next]])
        
    # Build quad rings between concentric circles
    for r_idx in range(1, n_rings - 1):
        r1 = ring_verts[r_idx]
        r2 = ring_verts[r_idx + 1]
        for i in range(n_radial):
            i_next = (i + 1) % n_radial
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
            
    bm.normal_update()
    return bm

# Create 3 polyp variants for natural organic heterogeneity
polyp_prototypes = [
    build_star_polyp_bmesh(num_rays=12, outer_radius=0.11, height=0.042),
    build_star_polyp_bmesh(num_rays=14, outer_radius=0.10, height=0.038),
    build_star_polyp_bmesh(num_rays=10, outer_radius=0.115, height=0.045),
]

# ==============================================================================
# BASE BOULDER DOME MESH GENERATION
# ==============================================================================
def organic_noise(v):
    """Procedural 3D noise for organic boulder surface contours."""
    x, y, z = v.x * 1.1, v.y * 1.1, v.z * 1.1
    n1 = (math.sin(x * 1.4 + y * 0.9) + math.cos(y * 1.2 - z * 1.1) + math.sin(z * 1.6 + x * 0.8)) * 0.14
    n2 = (math.sin(x * 2.8 - y * 2.2) + math.cos(y * 2.5 + z * 3.1)) * 0.05
    n3 = (math.sin(x * 5.2 + z * 4.1)) * 0.02
    return n1 + n2 + n3

# Create high-density base icosphere
bm_dome = bmesh.new()
bmesh.ops.create_icosphere(bm_dome, subdivisions=5, radius=1.0)

# Scale into a massive rounded boulder shape: wide dome, flat base
rx, ry, rz = 1.65, 1.50, 1.15

for v in bm_dome.verts:
    # Scale axes
    v.co.x *= rx
    v.co.y *= ry
    v.co.z *= rz
    
    # Lift origin so base rests at z = 0
    v.co.z += rz * 0.85

    # Apply organic noise displacement
    disp = organic_noise(v.co)
    v.co += v.co.normalized() * disp

    # Flatten the base (firm flat ground contact at Z = 0)
    if v.co.z < 0.12:
        blend = max(0.0, v.co.z / 0.12)
        v.co.z = mix_val(0.0, v.co.z, blend ** 2)

bm_dome.normal_update()

def mix_val(a, b, t):
    return a + (b - a) * t

# Convert dome BMesh to temp mesh object for surface raycasting / sampling
dome_mesh_data = bpy.data.meshes.new("DomeTempMesh")
bm_dome.to_mesh(dome_mesh_data)
dome_obj = bpy.data.objects.new("DomeTempObj", dome_mesh_data)
bpy.context.scene.collection.objects.link(dome_obj)
bpy.context.view_layer.update()

# ==============================================================================
# POISSON-LIKE SURFACE SAMPLING & POLYP PLACEMENT
# ==============================================================================
candidates = 650
min_distance = 0.17  # Tight tiling of star polyps
polyp_transforms = []
placed_positions = []

for i in range(candidates):
    # Fibonacci spiral distribution over upper dome hemisphere
    phi = math.acos(1.0 - 0.82 * (i + 0.5) / candidates)
    theta = math.pi * (1.0 + 5.0**0.5) * i
    
    dir_x = math.sin(phi) * math.cos(theta)
    dir_y = math.sin(phi) * math.sin(theta)
    dir_z = math.cos(phi)
    
    ray_origin = Vector((dir_x * 4.0, dir_y * 4.0, dir_z * 4.0 + 0.5))
    ray_target = Vector((0.0, 0.0, 0.4))
    ray_dir = (ray_target - ray_origin).normalized()
    
    # Raycast onto dome surface
    hit, loc, normal, face_idx = dome_obj.ray_cast(ray_origin, ray_dir)
    
    if hit and loc.z > 0.08 and normal.z > 0.05:
        # Distance check to maintain dense, uniform spacing
        too_close = False
        for p in placed_positions:
            if (loc - p).length < min_distance:
                too_close = True
                break
        if not too_close:
            placed_positions.append(loc)
            
            # Align polyp local Z with dome surface normal
            up = Vector((0.0, 0.0, 1.0))
            rot_q = up.rotation_difference(normal)
            
            # Add random rotation around normal
            yaw_q = Quaternion(normal, random.uniform(0.0, 2.0 * math.pi))
            final_rot = yaw_q @ rot_q
            
            # Random scale variation (0.88x to 1.12x)
            s = random.uniform(0.88, 1.12)
            scale_vec = Vector((s, s, s))
            
            proto_idx = random.randint(0, len(polyp_prototypes) - 1)
            polyp_transforms.append((loc, final_rot, scale_vec, proto_idx))

# Clean up temp raycast object
bpy.data.objects.remove(dome_obj)

# ==============================================================================
# COMBINE DOME & POLYPS INTO SINGLE MASTER BMESH
# ==============================================================================
master_bm = bmesh.new()

# Add fine micro-granulation to dome surface between polyps (coenosteum detail)
for v in bm_dome.verts:
    # Micro noise bump on dome tissue
    micro = (math.sin(v.co.x * 35.0) * math.cos(v.co.y * 35.0) + math.sin(v.co.z * 40.0)) * 0.003
    v.co += v.normal * micro

master_bm.from_mesh(dome_mesh_data)

# Transform and merge polyp instances into master BMesh
for loc, rot, scale, proto_idx in polyp_transforms:
    proto_bm = polyp_prototypes[proto_idx]
    
    # Construct transformation matrix
    mat_loc = Matrix.Translation(loc)
    mat_rot = rot.to_matrix().to_4x4()
    mat_scale = Matrix.Scale(scale.x, 4, (1, 0, 0)) @ Matrix.Scale(scale.y, 4, (0, 1, 0)) @ Matrix.Scale(scale.z, 4, (0, 0, 1))
    
    transform_mat = mat_loc @ mat_rot @ mat_scale
    
    # Copy prototype vertices into master BMesh
    v_map = {}
    for v in proto_bm.verts:
        world_co = transform_mat @ v.co
        new_v = master_bm.verts.new(world_co)
        v_map[v] = new_v
        
    for f in proto_bm.faces:
        try:
            new_faces = [v_map[v] for v in f.verts]
            master_bm.faces.new(new_faces)
        except ValueError:
            pass  # Face already exists

# Clean up prototype BMeshes
for proto in polyp_prototypes:
    proto.free()
bm_dome.free()

# Finalize master mesh geometry
master_bm.normal_update()
final_mesh = bpy.data.meshes.new("StarCoralMesh")
master_bm.to_mesh(final_mesh)
master_bm.free()

# Set smooth shading on all faces
for poly in final_mesh.polygons:
    poly.use_smooth = True

# Create final object in Blender scene
star_coral_obj = bpy.data.objects.new("Star_Coral", final_mesh)
bpy.context.scene.collection.objects.link(star_coral_obj)
bpy.context.view_layer.objects.active = star_coral_obj
star_coral_obj.select_set(True)

# Set object origin to exact center of base at Z=0
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
star_coral_obj.location.z -= star_coral_obj.location.z

# ==============================================================================
# PROCEDURAL STAR CORAL MATERIAL DEFINITION
# ==============================================================================
mat = bpy.data.materials.new(name="StarCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

# Create material nodes
node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_mapping = nodes.new(type='ShaderNodeMapping')

# Noise for organic color mottling
node_noise_color = nodes.new(type='ShaderNodeTexNoise')
node_noise_color.inputs['Scale'].default_value = 14.0
node_noise_color.inputs['Detail'].default_value = 6.0
node_noise_color.inputs['Roughness'].default_value = 0.65

# Pointiness / Ridge highlight via Geometry node
node_geom = nodes.new(type='ShaderNodeNewGeometry')

# Color Ramp 1: Gradient from deep brown base to warm sandy beige body
node_ramp_base = nodes.new(type='ShaderNodeValToRGB')
node_ramp_base.color_ramp.elements[0].position = 0.25
node_ramp_base.color_ramp.elements[0].color = (0.35, 0.24, 0.16, 1.0)  # Darker tan base beneath polyps
node_ramp_base.color_ramp.elements[1].position = 0.75
node_ramp_base.color_ramp.elements[1].color = (0.82, 0.71, 0.56, 1.0)  # Warm sandy beige

# Color Ramp 2: Highlight polyp star tips with pale cream / off-white
node_ramp_tips = nodes.new(type='ShaderNodeValToRGB')
node_ramp_tips.color_ramp.elements[0].position = 0.42
node_ramp_tips.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
node_ramp_tips.color_ramp.elements[1].position = 0.62
node_ramp_tips.color_ramp.elements[1].color = (0.96, 0.94, 0.88, 1.0)  # White/cream polyp tips

# Color Mix: Layer pale polyp tips over sandy beige body base
node_mix_color = nodes.new(type='ShaderNodeMix')
node_mix_color.data_type = 'RGBA'
node_mix_color.blend_type = 'ADD'
node_mix_color.inputs['Factor'].default_value = 0.75

# Fine calcified porosity bump map
node_noise_bump = nodes.new(type='ShaderNodeTexNoise')
node_noise_bump.inputs['Scale'].default_value = 48.0
node_noise_bump.inputs['Detail'].default_value = 8.0
node_noise_bump.inputs['Roughness'].default_value = 0.75

node_bump = nodes.new(type='ShaderNodeBump')
node_bump.inputs['Strength'].default_value = 0.14
node_bump.inputs['Distance'].default_value = 0.015

# Connect material graph
links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])
links.new(node_mapping.outputs['Vector'], node_noise_color.inputs['Vector'])
links.new(node_mapping.outputs['Vector'], node_noise_bump.inputs['Vector'])

links.new(node_noise_color.outputs['Fac'], node_ramp_base.inputs['Fac'])
links.new(node_geom.outputs['Pointiness'], node_ramp_tips.inputs['Fac'])

links.new(node_ramp_base.outputs['Color'], node_mix_color.inputs[6])   # A socket
links.new(node_ramp_tips.outputs['Color'], node_mix_color.inputs[7])   # B socket

# Principled BSDF attributes
links.new(node_mix_color.outputs[2], node_bsdf.inputs['Base Color'])

# Roughness & Subsurface scattering for living calcified tissue look
if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.72

if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.06
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.06

if 'Subsurface Color' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Color'].default_value = (0.85, 0.72, 0.58, 1.0)

# Connect fine bump
links.new(node_noise_bump.outputs['Fac'], node_bump.inputs['Height'])
links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

# Connect BSDF to Output
links.new(node_bsdf.outputs['Shader'], node_output.inputs['Surface'])

# Assign material to Star Coral object
star_coral_obj.data.materials.append(mat)
star_coral_obj.select_set(False)
