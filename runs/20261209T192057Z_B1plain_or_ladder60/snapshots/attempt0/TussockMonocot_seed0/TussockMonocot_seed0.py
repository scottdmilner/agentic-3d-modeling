import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector

# Reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Set random seed for reproducible organic generation
random.seed(42)

def create_material(name, color, roughness=0.4, subsurface=0.2):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = subsurface
    return mat

# Create materials
mat_vibrant = create_material("Grass_Vibrant_Green", (0.11, 0.58, 0.06, 1.0), roughness=0.35, subsurface=0.25)
mat_bright = create_material("Grass_Bright_Green", (0.24, 0.72, 0.08, 1.0), roughness=0.30, subsurface=0.30)
mat_dry = create_material("Grass_Dry_Base", (0.42, 0.36, 0.16, 1.0), roughness=0.60, subsurface=0.05)
mat_earth = create_material("Soil_Base", (0.10, 0.07, 0.04, 1.0), roughness=0.90, subsurface=0.0)

# Create mesh and object
mesh = bpy.data.meshes.new("TussockGrassMesh")
obj = bpy.data.objects.new("TussockGrassClump", mesh)
bpy.context.scene.collection.objects.link(obj)

# Add materials to object
obj.data.materials.append(mat_vibrant)  # Slot 0
obj.data.materials.append(mat_bright)   # Slot 1
obj.data.materials.append(mat_dry)      # Slot 2
obj.data.materials.append(mat_earth)    # Slot 3

bm = bmesh.new()

def add_blade(bm, base_pos, azimuth, tilt, length, width, curvature, twist, mat_idx):
    segments = 6
    
    # Forward vector along initial tilt direction
    forward = Vector((
        math.sin(tilt) * math.cos(azimuth),
        math.sin(tilt) * math.sin(azimuth),
        math.cos(tilt)
    )).normalized()

    # Radial side vector
    side = Vector((-math.sin(azimuth), math.cos(azimuth), 0.0))
    if side.length < 1e-5:
        side = Vector((1.0, 0.0, 0.0))
    else:
        side.normalize()

    # Apply twist
    if twist != 0:
        rot_t = Matrix.Rotation(twist, 4, forward)
        side = (rot_t @ side.to_3d()).normalized()

    normal = forward.cross(side)
    if normal.length < 1e-5:
        normal = Vector((0.0, 0.0, 1.0))
    else:
        normal.normalize()

    prev_verts = None
    prev_pos = base_pos.copy()

    for i in range(segments + 1):
        t = i / segments

        # Progressive bending downwards along length
        bend_angle = curvature * (t ** 1.35)
        rot_b = Matrix.Rotation(bend_angle, 4, side)
        curr_dir = (rot_b @ forward.to_3d()).normalized()

        if i == 0:
            pos = base_pos.copy()
        else:
            step_len = length / segments
            pos = prev_pos + curr_dir * step_len
        prev_pos = pos

        # Blade tapering width
        w = width * math.pow(1.0 - t * 0.93, 0.7)
        w = max(w, 0.0003)

        # Crease depth for V-shaped cross section
        c_depth = w * 0.45 * (1.0 - t * 0.85)

        if i == segments:
            # Tip single vertex
            v_tip = bm.verts.new(pos + normal * c_depth)
            curr_verts = [v_tip, v_tip, v_tip]
        else:
            # V-shape cross section: left, center crease, right
            v_l = bm.verts.new(pos - side * (w * 0.5) + normal * c_depth)
            v_c = bm.verts.new(pos - normal * (c_depth * 0.5))
            v_r = bm.verts.new(pos + side * (w * 0.5) + normal * c_depth)
            curr_verts = [v_l, v_c, v_r]

        if prev_verts is not None:
            if i == segments:
                p_l, p_c, p_r = prev_verts
                f1 = bm.faces.new((p_l, p_c, curr_verts[0]))
                f2 = bm.faces.new((p_c, p_r, curr_verts[0]))
                f1.material_index = mat_idx
                f2.material_index = mat_idx
                f1.smooth = True
                f2.smooth = True
            else:
                p_l, p_c, p_r = prev_verts
                c_l, c_c, c_r = curr_verts
                f1 = bm.faces.new((p_l, p_c, c_c, c_l))
                f2 = bm.faces.new((p_c, p_r, c_r, c_c))
                f1.material_index = mat_idx
                f2.material_index = mat_idx
                f1.smooth = True
                f2.smooth = True

        prev_verts = curr_verts

# 1. Generate Central Soil / Root Mound
rings = 6
sectors = 18
mound_grid = []
for r_idx in range(rings + 1):
    ring_v = []
    v_frac = r_idx / rings
    rad = 0.32 * math.sin(v_frac * math.pi * 0.5)
    z_pos = 0.14 * math.cos(v_frac * math.pi * 0.5) - 0.08
    for s_idx in range(sectors):
        angle = (s_idx / sectors) * 2.0 * math.pi
        jitter = (random.random() - 0.5) * 0.012
        x = (rad + jitter) * math.cos(angle)
        y = (rad + jitter) * math.sin(angle)
        v = bm.verts.new(Vector((x, y, z_pos)))
        ring_v.append(v)
    mound_grid.append(ring_v)

for r_idx in range(rings):
    for s_idx in range(sectors):
        next_s = (s_idx + 1) % sectors
        v1 = mound_grid[r_idx][s_idx]
        v2 = mound_grid[r_idx][next_s]
        v3 = mound_grid[r_idx + 1][next_s]
        v4 = mound_grid[r_idx + 1][s_idx]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 3  # Earth material
        f.smooth = True

# 2. Generate Grass Blades Clump
num_blades = 1350
max_radius = 0.30

for _ in range(num_blades):
    # Radial distribution weighted toward dense core
    r_norm = math.sqrt(random.random())
    r = r_norm * max_radius
    azimuth = random.random() * 2.0 * math.pi
    
    # Root attachment height following the mound contour
    z_base = 0.12 * (1.0 - (r / max_radius)**2) - 0.05 + random.uniform(-0.01, 0.01)
    base_pos = Vector((r * math.cos(azimuth), r * math.sin(azimuth), z_base))
    
    # Tilt angle radiates outward: steep near center, spreading/drooping at outer edges
    center_factor = r / max_radius
    tilt_deg = 8.0 + 72.0 * math.pow(center_factor, 0.85) + random.gauss(0, 6.0)
    tilt_deg = max(3.0, min(95.0, tilt_deg))
    tilt = math.radians(tilt_deg)
    
    # Blade length variation
    if center_factor < 0.4:
        length = random.uniform(0.65, 0.95)
    elif center_factor < 0.75:
        length = random.uniform(0.70, 1.05)
    else:
        length = random.uniform(0.40, 0.75)
        
    width = random.uniform(0.012, 0.022) * (1.0 - center_factor * 0.3)
    
    # Outer blades arch downwards more significantly
    curvature = random.uniform(0.3, 0.7) + center_factor * random.uniform(0.5, 1.0)
    twist = math.radians(random.uniform(-18.0, 18.0))
    
    # Material assignment distribution
    mat_rand = random.random()
    if center_factor > 0.85 and mat_rand < 0.35:
        mat_idx = 2  # Dry brown base blade at outer bottom rim
    elif mat_rand < 0.65:
        mat_idx = 0  # Lush vibrant green
    else:
        mat_idx = 1  # Bright fresh yellow-green highlight

    add_blade(bm, base_pos, azimuth, tilt, length, width, curvature, twist, mat_idx)

# Finalize mesh
bm.to_mesh(mesh)
bm.free()

# Set object active and selected
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
obj.location = (0, 0, 0)