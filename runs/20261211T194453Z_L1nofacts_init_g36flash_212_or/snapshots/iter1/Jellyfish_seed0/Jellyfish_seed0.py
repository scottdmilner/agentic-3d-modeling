import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)

# -------------------------------------------------------------------------
# Root Assembly Object
# -------------------------------------------------------------------------
root_obj = bpy.data.objects.new("Jellyfish_Root", None)
bpy.context.collection.objects.link(root_obj)
root_obj.location = (0, 0, 0)

# -------------------------------------------------------------------------
# Material Helpers (Blender 5.0 Compatible)
# -------------------------------------------------------------------------

def create_jelly_material(name, base_color, emission_color, transmission=0.85, roughness=0.15, emission_strength=0.4):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    def set_inp(socket_name, val):
        if socket_name in bsdf.inputs:
            bsdf.inputs[socket_name].default_value = val

    set_inp('Base Color', base_color)
    set_inp('Roughness', roughness)
    set_inp('IOR', 1.333)
    
    # Compatible socket settings across versions
    set_inp('Transmission Weight', transmission)
    set_inp('Transmission', transmission)
    
    set_inp('Subsurface Weight', 0.35)
    set_inp('Subsurface', 0.35)
    set_inp('Subsurface Radius', (0.8, 0.5, 0.7))
    
    set_inp('Emission Color', emission_color)
    set_inp('Emission', emission_color)
    set_inp('Emission Strength', emission_strength)
    
    set_inp('Alpha', base_color[3])
    
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    if hasattr(mat, 'blend_method'):
        mat.blend_method = 'BLEND'
    if hasattr(mat, 'shadow_method'):
        mat.shadow_method = 'NONE'
        
    return mat

# Materials
bell_mat = create_jelly_material(
    "Jelly_Bell_Mat",
    base_color=(0.93, 0.82, 0.96, 0.78),
    emission_color=(0.28, 0.14, 0.35, 1.0),
    transmission=0.88,
    roughness=0.12,
    emission_strength=0.35
)

arm_mat = create_jelly_material(
    "Oral_Arm_Mat",
    base_color=(0.96, 0.52, 0.76, 0.85),
    emission_color=(0.45, 0.12, 0.32, 1.0),
    transmission=0.55,
    roughness=0.22,
    emission_strength=0.65
)

tentacle_mat = create_jelly_material(
    "Tentacle_Mat",
    base_color=(0.98, 0.62, 0.82, 0.92),
    emission_color=(0.55, 0.18, 0.4, 1.0),
    transmission=0.35,
    roughness=0.28,
    emission_strength=0.9
)

# -------------------------------------------------------------------------
# 1. Jellyfish Bell Dome (Faceted, Lobed Translucent Umbrella)
# -------------------------------------------------------------------------

def build_bell(parent):
    mesh = bpy.data.meshes.new("Bell_Mesh")
    obj = bpy.data.objects.new("Jellyfish_Bell", mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent

    bm = bmesh.new()
    # Create icosphere for uniform faceted base topology
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.65)

    for v in bm.verts:
        x, y, z = v.co
        r = math.sqrt(x*x + y*y)
        theta = math.atan2(y, x)

        # Deform sphere into characteristic jellyfish umbrella
        if z < -0.2:
            # Curve bottom margin inward
            v.co.z = (z + 0.2) * 0.45 - 0.12
            v.co.x *= 0.88
            v.co.y *= 0.88
        else:
            # Softly arched dome top
            v.co.z = (z + 0.2) * 1.05

        # 8 primary lobes + subtle secondary scalloped rim (lappets)
        r_current = math.sqrt(v.co.x**2 + v.co.y**2)
        z_weight = max(0.0, 1.0 - (v.co.z / 1.6)**2)
        lobe_wave = 1.0 + 0.075 * math.cos(8 * theta) * z_weight + 0.02 * math.cos(16 * theta) * z_weight
        
        v.co.x *= lobe_wave
        v.co.y *= lobe_wave

        # Faceted geometric displacement on surface
        facet_pattern = (math.sin(v.co.x * 10.0) * math.cos(v.co.y * 10.0) * math.sin(v.co.z * 10.0)) * 0.028
        v.co += v.normal * facet_pattern

    bm.to_mesh(mesh)
    bm.free()

    # Add Solidify for translucent shell depth
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = -0.07
    solid.offset = 1.0

    # Apply flat shading on faces to create subtle faceted gem-like reflections
    mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))

    obj.data.materials.append(bell_mat)
    return obj

# -------------------------------------------------------------------------
# 2. Inner Organs (Gonads) Tucked Inside Dome
# -------------------------------------------------------------------------

def build_gonads(parent):
    # 4 horseshoe-shaped inner structures
    for i in range(4):
        angle = i * (math.pi / 2) + (math.pi / 4)
        
        curve_data = bpy.data.curves.new(name=f"Gonad_Curve_{i}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.bevel_depth = 0.055
        curve_data.bevel_resolution = 4
        
        spline = curve_data.splines.new('BEZIER')
        spline.bezier_points.add(3)
        
        # Horseshoe arc control points
        pts = [
            (-0.28, -0.18, 0.0),
            (-0.32, 0.22, 0.08),
            (0.32, 0.22, 0.08),
            (0.28, -0.18, 0.0)
        ]
        
        for k, pt in enumerate(pts):
            bp = spline.bezier_points[k]
            bp.co = Vector(pt)
            bp.handle_left_type = 'AUTO'
            bp.handle_right_type = 'AUTO'
            
        gonad_obj = bpy.data.objects.new(f"Gonad_{i}", curve_data)
        bpy.context.collection.objects.link(gonad_obj)
        gonad_obj.parent = parent
        
        # Orient in 4-fold radial arrangement under upper dome
        dist = 0.52
        gonad_obj.location = Vector((math.cos(angle) * dist, math.sin(angle) * dist, 0.48))
        gonad_obj.rotation_euler = (0.25, 0.1, angle + math.pi / 2)
        gonad_obj.data.materials.append(arm_mat)

# -------------------------------------------------------------------------
# 3. Spiraling Central Ribbon Oral Arms
# -------------------------------------------------------------------------

def build_oral_arms(parent):
    num_arms = 4
    for arm_i in range(num_arms):
        mesh = bpy.data.meshes.new(f"Oral_Arm_Mesh_{arm_i}")
        arm_obj = bpy.data.objects.new(f"Oral_Arm_{arm_i}", mesh)
        bpy.context.collection.objects.link(arm_obj)
        arm_obj.parent = parent
        
        bm = bmesh.new()
        
        rows = 110
        cols = 10
        base_angle = arm_i * (2 * math.pi / num_arms)
        
        grid_verts = []
        for r in range(rows):
            t = r / (rows - 1)
            z = 0.1 - t * 4.6  # Spirals down through tentacle cascade
            
            # Spiral helix trajectory
            spiral_r = 0.12 + 0.38 * math.sin(t * math.pi) * (1.0 - 0.25 * t)
            spiral_angle = base_angle + t * math.pi * 4.5
            
            cx = math.cos(spiral_angle) * spiral_r
            cy = math.sin(spiral_angle) * spiral_r
            cz = z
            
            # Frame vectors along spiral
            tangent = Vector((-math.sin(spiral_angle), math.cos(spiral_angle), -0.75)).normalized()
            outward = Vector((math.cos(spiral_angle), math.sin(spiral_angle), 0.0)).normalized()
            binormal = tangent.cross(outward).normalized()
            
            row_verts = []
            width = 0.45 * (1.0 - 0.45 * t)
            
            for c in range(cols):
                u = (c / (cols - 1)) - 0.5
                
                # Ruffled frilled edges
                edge_factor = (abs(u) * 2.0)**2
                ruffle_freq = 24.0
                ruffle_amp = 0.14 * edge_factor * (1.0 - 0.2 * t)
                ruffle = math.sin(t * ruffle_freq + u * 8.0 + arm_i) * ruffle_amp
                
                pos = Vector((cx, cy, cz)) + binormal * (u * width) + outward * ruffle
                
                v = bm.verts.new(pos)
                row_verts.append(v)
            
            grid_verts.append(row_verts)
            
        # Create quads
        for r in range(rows - 1):
            for c in range(cols - 1):
                v1 = grid_verts[r][c]
                v2 = grid_verts[r][c+1]
                v3 = grid_verts[r+1][c+1]
                v4 = grid_verts[r+1][c]
                bm.faces.new((v1, v2, v3, v4))
                
        bm.to_mesh(mesh)
        bm.free()
        
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        arm_obj.data.materials.append(arm_mat)

# -------------------------------------------------------------------------
# 4. Long Wispy Cascading Tentacles
# -------------------------------------------------------------------------

def build_tentacles(parent, count=80):
    curve_data = bpy.data.curves.new(name="Tentacles_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0035
    curve_data.bevel_resolution = 2
    
    tentacle_obj = bpy.data.objects.new("Tentacles", curve_data)
    bpy.context.collection.objects.link(tentacle_obj)
    tentacle_obj.parent = parent
    
    random.seed(101)  # Procedural consistency
    
    bell_radius = 1.38
    segments = 48
    
    for i in range(count):
        angle = (i / count) * 2 * math.pi + random.uniform(-0.025, 0.025)
        r_start = bell_radius + random.uniform(-0.06, 0.06)
        
        spline = curve_data.splines.new('POLY')
        spline.points.add(segments - 1)
        
        # Wave frequencies and random phases for wispy tangling
        p1, p2, p3 = random.uniform(0, 12), random.uniform(0, 12), random.uniform(0, 12)
        freq1 = random.uniform(1.1, 2.1)
        freq2 = random.uniform(2.4, 3.8)
        
        max_depth = random.uniform(5.8, 7.2)
        
        curr_x = math.cos(angle) * r_start
        curr_y = math.sin(angle) * r_start
        
        for s in range(segments):
            frac = s / (segments - 1)
            z = -0.15 - frac * max_depth
            
            # Cascading flow drift
            drift_scale = (frac ** 0.85) * 0.9
            
            wave_x = (math.sin(z * freq1 + p1) * 0.14 + math.cos(z * freq2 + p2) * 0.07) * drift_scale
            wave_y = (math.cos(z * freq1 + p3) * 0.14 + math.sin(z * freq2 + p1) * 0.07) * drift_scale
            
            center_curl = math.sin(frac * math.pi * 2.2) * 0.12
            
            x = curr_x * (1.0 - frac * 0.22) + wave_x + math.cos(angle) * center_curl
            y = curr_y * (1.0 - frac * 0.22) + wave_y + math.sin(angle) * center_curl
            
            pt = spline.points[s]
            pt.co = (x, y, z, 1.0)
            
            # Taper thickness down to fine thread
            pt.radius = math.pow(1.0 - frac * 0.82, 1.3)

    tentacle_obj.data.materials.append(tentacle_mat)

# -------------------------------------------------------------------------
# 5. Soft Translucent Shadow Disc Beneath Tentacles
# -------------------------------------------------------------------------

def build_shadow_disc(parent):
    mesh = bpy.data.meshes.new("Shadow_Mesh")
    obj = bpy.data.objects.new("Shadow_Disc", mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=2.2, segments=32)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = (0, 0, -7.5)
    
    # Soft blurred dark shadow material
    mat = bpy.data.materials.new(name="Shadow_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    if 'Base Color' in bsdf.inputs:
        bsdf.inputs['Base Color'].default_value = (0.03, 0.015, 0.04, 1.0)
    if 'Alpha' in bsdf.inputs:
        bsdf.inputs['Alpha'].default_value = 0.35
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 1.0
        
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    if hasattr(mat, 'blend_method'):
        mat.blend_method = 'BLEND'
    if hasattr(mat, 'shadow_method'):
        mat.shadow_method = 'NONE'
        
    obj.data.materials.append(mat)

# -------------------------------------------------------------------------
# Build Full Assembly
# -------------------------------------------------------------------------

build_bell(root_obj)
build_gonads(root_obj)
build_oral_arms(root_obj)
build_tentacles(root_obj, count=84)
build_shadow_disc(root_obj)
