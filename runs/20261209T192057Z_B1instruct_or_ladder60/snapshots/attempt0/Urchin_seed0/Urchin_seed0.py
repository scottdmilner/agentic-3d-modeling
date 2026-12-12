import bpy
import bmesh
import math
import random
from mathutils import Vector, Quaternion

# Set seed for reproducible organic variation
random.seed(42)

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

clear_scene()

# Create main mesh and bmesh container
mesh = bpy.data.meshes.new("SeaUrchinMesh")
bm = bmesh.new()
color_layer = bm.loops.layers.color.new("Color")

def add_quad(bm, color_layer, v1, v2, v3, v4, c1, c2, c3, c4, smooth=True):
    face = bm.faces.new((v1, v2, v3, v4))
    face.smooth = smooth
    for loop in face.loops:
        if loop.vert == v1: loop[color_layer] = c1
        elif loop.vert == v2: loop[color_layer] = c2
        elif loop.vert == v3: loop[color_layer] = c3
        elif loop.vert == v4: loop[color_layer] = c4
    return face

def add_tri(bm, color_layer, v1, v2, v3, c1, c2, c3, smooth=True):
    face = bm.faces.new((v1, v2, v3))
    face.smooth = smooth
    for loop in face.loops:
        if loop.vert == v1: loop[color_layer] = c1
        elif loop.vert == v2: loop[color_layer] = c2
        elif loop.vert == v3: loop[color_layer] = c3
    return face

def build_spine(bm, color_layer, origin, direction, length, r_base, r_tip, num_sides=8, num_rings=9, curvature=0.06, is_secondary=False):
    dir_norm = direction.normalized()
    if abs(dir_norm.z) < 0.95:
        x_axis = dir_norm.cross(Vector((0, 0, 1))).normalized()
    else:
        x_axis = dir_norm.cross(Vector((1, 0, 0))).normalized()
    y_axis = dir_norm.cross(x_axis).normalized()
    
    curve_angle = random.uniform(0, 2 * math.pi)
    curve_dir = x_axis * math.cos(curve_angle) + y_axis * math.sin(curve_angle)
    
    rings = []
    
    for ring_i in range(num_rings):
        t = ring_i / (num_rings - 1)
        
        # Profile shape: base socket collar -> tapering body -> sharp tip
        if t < 0.08:
            r = r_base * (0.85 + (t / 0.08) * 0.35)
        elif t < 0.16:
            r = r_base * (1.20 - ((t - 0.08) / 0.08) * 0.25)
        else:
            t_shaft = (t - 0.16) / 0.84
            r = r_base * (0.95 * ((1.0 - t_shaft) ** 0.85)) + r_tip * t_shaft
            
        if t == 1.0:
            r = 0.001
            
        curve_offset = curve_dir * (math.sin(t * math.pi) * curvature * length)
        center = origin + dir_norm * (t * length) + curve_offset
        
        # Color gradient: dark core at base -> deep reddish-purple at sharp tip
        if is_secondary:
            if t < 0.5:
                f = t / 0.5
                c = (0.04 + f * 0.10, 0.015 + f * 0.01, 0.04 + f * 0.05, 1.0)
            else:
                f = (t - 0.5) / 0.5
                c = (0.14 + f * 0.32, 0.025 + f * 0.01, 0.09 + f * 0.12, 1.0)
        else:
            if t < 0.3:
                f = t / 0.3
                c = (0.05 + f * 0.11, 0.018 + f * 0.008, 0.05 + f * 0.05, 1.0)
            elif t < 0.72:
                f = (t - 0.3) / 0.42
                c = (0.16 + f * 0.24, 0.026 + f * 0.01, 0.10 + f * 0.07, 1.0)
            else:
                f = (t - 0.72) / 0.28
                c = (0.40 + f * 0.26, 0.035 - f * 0.01, 0.17 + f * 0.10, 1.0)
                
        ring_verts = []
        for s in range(num_sides):
            angle = (2.0 * math.pi * s) / num_sides
            rib = 1.12 if (s % 2 == 1) else 0.88
            r_s = r * rib
            
            vx = math.cos(angle) * r_s
            vy = math.sin(angle) * r_s
            pos = center + x_axis * vx + y_axis * vy
            v = bm.verts.new(pos)
            ring_verts.append((v, c))
            
        rings.append(ring_verts)
        
    for ring_i in range(num_rings - 1):
        r1 = rings[ring_i]
        r2 = rings[ring_i + 1]
        for s in range(num_sides):
            sn = (s + 1) % num_sides
            v1, c1 = r1[s]
            v2, c2 = r1[sn]
            v3, c3 = r2[sn]
            v4, c4 = r2[s]
            add_quad(bm, color_layer, v1, v2, v3, v4, c1, c2, c3, c4)
            
    r0 = rings[0]
    v_base_center = bm.verts.new(origin)
    c_base = (0.04, 0.015, 0.045, 1.0)
    for s in range(num_sides):
        sn = (s + 1) % num_sides
        v1, c1 = r0[s]
        v2, c2 = r0[sn]
        add_tri(bm, color_layer, v2, v1, v_base_center, c2, c1, c_base)
        
    r_last = rings[-1]
    tip_pos = origin + dir_norm * length + curve_dir * (math.sin(math.pi) * curvature * length)
    v_tip_center = bm.verts.new(tip_pos)
    c_tip = (0.68, 0.04, 0.28, 1.0) if not is_secondary else (0.50, 0.035, 0.22, 1.0)
    for s in range(num_sides):
        sn = (s + 1) % num_sides
        v1, c1 = r_last[s]
        v2, c2 = r_last[sn]
        add_tri(bm, color_layer, v1, v2, v_tip_center, c1, c2, c_tip)

def build_shell(bm, color_layer):
    n_lat = 26
    n_lon = 40
    r_eq = 1.25
    r_z = 0.82
    
    grid = []
    
    for i in range(n_lat + 1):
        v_fac = i / n_lat
        lat = -math.pi / 2.0 + 0.12 + v_fac * (math.pi - 0.24)
        row = []
        for j in range(n_lon):
            u_fac = j / n_lon
            lon = u_fac * 2.0 * math.pi
            
            sym5 = math.cos(5.0 * lon)
            r_mod = 1.0 + 0.04 * sym5
            
            tub = 0.0
            if math.cos(10.0 * lon) > 0.45 and math.sin(10.0 * lat) > 0.35:
                tub = 0.038
                
            rx = r_eq * r_mod + tub
            ry = r_eq * r_mod + tub
            rz = r_z * r_mod + tub * 0.7
            
            x = rx * math.cos(lat) * math.cos(lon)
            y = ry * math.cos(lat) * math.sin(lon)
            z = rz * math.sin(lat)
            
            col = (0.045 + tub * 1.5, 0.018 + tub * 0.3, 0.05 + tub * 1.0, 1.0)
            v = bm.verts.new((x, y, z))
            row.append((v, col))
        grid.append(row)
        
    for i in range(n_lat):
        for j in range(n_lon):
            jn = (j + 1) % n_lon
            v1, c1 = grid[i][j]
            v2, c2 = grid[i][jn]
            v3, c3 = grid[i+1][jn]
            v4, c4 = grid[i+1][j]
            add_quad(bm, color_layer, v1, v2, v3, v4, c1, c2, c3, c4)
            
    top_row = grid[-1]
    v_top = bm.verts.new((0, 0, r_z * 0.98))
    c_top = (0.06, 0.02, 0.07, 1.0)
    for j in range(n_lon):
        jn = (j + 1) % n_lon
        v1, c1 = top_row[j]
        v2, c2 = top_row[jn]
        add_tri(bm, color_layer, v1, v2, v_top, c1, c2, c_top)
        
    bot_row = grid[0]
    v_bot = bm.verts.new((0, 0, -r_z * 0.95))
    c_bot = (0.03, 0.015, 0.03, 1.0)
    for j in range(n_lon):
        jn = (j + 1) % n_lon
        v1, c1 = bot_row[jn]
        v2, c2 = bot_row[j]
        add_tri(bm, color_layer, v1, v2, v_bot, c1, c2, c_bot)

def generate_primary_spines(bm, color_layer):
    n_lat_bands = 14
    n_spines_per_band = 16
    r_eq = 1.25
    r_z = 0.82
    
    for i in range(n_lat_bands):
        v_fac = (i + 0.5) / n_lat_bands
        lat = -math.pi / 2.0 + 0.20 + v_fac * (math.pi - 0.40)
        
        cos_lat = math.cos(lat)
        length_factor = 0.5 + 0.5 * cos_lat
        band_offset = (i % 2) * (math.pi / n_spines_per_band)
        
        for j in range(n_spines_per_band):
            lon = (j / n_spines_per_band) * 2.0 * math.pi + band_offset + random.uniform(-0.08, 0.08)
            lat_j = lat + random.uniform(-0.04, 0.04)
            
            sym5 = math.cos(5.0 * lon)
            r_mod = 1.0 + 0.04 * sym5
            
            px = r_eq * r_mod * math.cos(lat_j) * math.cos(lon)
            py = r_eq * r_mod * math.cos(lat_j) * math.sin(lon)
            pz = r_z * r_mod * math.sin(lat_j)
            origin = Vector((px, py, pz))
            
            nx = px / (r_eq * r_eq)
            ny = py / (r_eq * r_eq)
            nz = pz / (r_z * r_z)
            normal = Vector((nx, ny, nz)).normalized()
            
            tilt_axis = normal.cross(Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))).normalized()
            tilt_angle = random.uniform(0.02, 0.18)
            rot = Quaternion(tilt_axis, tilt_angle)
            direction = rot @ normal
            
            spine_len = random.uniform(2.5, 3.4) * length_factor + random.uniform(-0.15, 0.15)
            r_base = random.uniform(0.052, 0.068) * (0.7 + 0.3 * length_factor)
            r_tip = 0.003
            
            build_spine(bm, color_layer, origin, direction, spine_len, r_base, r_tip, num_sides=8, num_rings=9, curvature=random.uniform(0.03, 0.08), is_secondary=False)

def generate_secondary_spines(bm, color_layer):
    n_spines = 480
    r_eq = 1.25
    r_z = 0.82
    
    for k in range(n_spines):
        z_norm = (1.0 - (2.0 * k + 1.0) / n_spines) * 0.88
        lat = math.asin(z_norm)
        lon = k * math.pi * (3.0 - math.sqrt(5.0))
        
        cos_lat = math.cos(lat)
        sym5 = math.cos(5.0 * lon)
        r_mod = 1.0 + 0.04 * sym5
        
        px = r_eq * r_mod * cos_lat * math.cos(lon)
        py = r_eq * r_mod * cos_lat * math.sin(lon)
        pz = r_z * r_mod * math.sin(lat)
        origin = Vector((px, py, pz))
        
        nx = px / (r_eq * r_eq)
        ny = py / (r_eq * r_eq)
        nz = pz / (r_z * r_z)
        normal = Vector((nx, ny, nz)).normalized()
        
        tilt_axis = normal.cross(Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))).normalized()
        tilt_angle = random.uniform(0.05, 0.35)
        rot = Quaternion(tilt_axis, tilt_angle)
        direction = rot @ normal
        
        length_factor = 0.5 + 0.5 * cos_lat
        spine_len = random.uniform(0.45, 0.95) * length_factor
        r_base = random.uniform(0.024, 0.034)
        r_tip = 0.002
        
        build_spine(bm, color_layer, origin, direction, spine_len, r_base, r_tip, num_sides=6, num_rings=6, curvature=random.uniform(0.02, 0.10), is_secondary=True)

def generate_tube_feet(bm, color_layer):
    n_feet = 120
    r_eq = 1.25
    r_z = 0.82
    
    for k in range(n_feet):
        zone = random.randint(0, 4)
        base_lon = zone * (2.0 * math.pi / 5.0) + random.uniform(-0.25, 0.25)
        lat = random.uniform(-math.pi / 2.0 + 0.3, math.pi / 2.0 - 0.3)
        
        cos_lat = math.cos(lat)
        px = r_eq * cos_lat * math.cos(base_lon)
        py = r_eq * cos_lat * math.sin(base_lon)
        pz = r_z * math.sin(lat)
        origin = Vector((px, py, pz))
        
        nx = px / (r_eq * r_eq)
        ny = py / (r_eq * r_eq)
        nz = pz / (r_z * r_z)
        normal = Vector((nx, ny, nz)).normalized()
        
        tilt_axis = normal.cross(Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))).normalized()
        rot = Quaternion(tilt_axis, random.uniform(0.1, 0.45))
        direction = rot @ normal
        
        foot_len = random.uniform(0.7, 1.25) * (0.6 + 0.4 * cos_lat)
        num_seg = 6
        num_sides = 5
        r_tube = 0.013
        
        c_foot = (0.28, 0.05, 0.20, 1.0)
        c_disc = (0.45, 0.08, 0.28, 1.0)
        
        z_axis = direction.normalized()
        if abs(z_axis.z) < 0.95:
            x_axis = z_axis.cross(Vector((0, 0, 1))).normalized()
        else:
            x_axis = z_axis.cross(Vector((1, 0, 0))).normalized()
        y_axis = z_axis.cross(x_axis).normalized()
        
        curve_dir = (x_axis * random.uniform(-1, 1) + y_axis * random.uniform(-1, 1)).normalized()
        
        rings = []
        for seg_i in range(num_seg):
            t = seg_i / (num_seg - 1)
            offset = curve_dir * (math.sin(t * math.pi) * 0.15 * foot_len)
            pos = origin + z_axis * (t * foot_len) + offset
            
            r_curr = r_tube if t < 0.88 else r_tube * 2.2
            c_curr = c_foot if t < 0.88 else c_disc
            
            ring_verts = []
            for s in range(num_sides):
                angle = (2.0 * math.pi * s) / num_sides
                vx = math.cos(angle) * r_curr
                vy = math.sin(angle) * r_curr
                v_pos = pos + x_axis * vx + y_axis * vy
                v = bm.verts.new(v_pos)
                ring_verts.append((v, c_curr))
            rings.append(ring_verts)
            
        for seg_i in range(num_seg - 1):
            r1 = rings[seg_i]
            r2 = rings[seg_i + 1]
            for s in range(num_sides):
                sn = (s + 1) % num_sides
                v1, c1 = r1[s]
                v2, c2 = r1[sn]
                v3, c3 = r2[sn]
                v4, c4 = r2[s]
                add_quad(bm, color_layer, v1, v2, v3, v4, c1, c2, c3, c4)

# Execute model construction
build_shell(bm, color_layer)
generate_primary_spines(bm, color_layer)
generate_secondary_spines(bm, color_layer)
generate_tube_feet(bm, color_layer)

bm.to_mesh(mesh)
bm.free()

mesh.update()

obj = bpy.data.objects.new("SeaUrchin", mesh)
bpy.context.collection.objects.link(obj)

# Create material utilizing vertex colors
mat = bpy.data.materials.new(name="UrchinMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

attr_node = nodes.new(type='ShaderNodeAttribute')
attr_node.attribute_name = "Color"

bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
bsdf_node.inputs['Roughness'].default_value = 0.35

out_node = nodes.new(type='ShaderNodeOutputMaterial')

links.new(attr_node.outputs['Color'], bsdf_node.inputs['Base Color'])
links.new(bsdf_node.outputs['BSDF'], out_node.inputs['Surface'])

obj.data.materials.append(mat)

# Scene Camera setup for top-down perspective view
cam_data = bpy.data.cameras.new("TopDownCamera")
cam_obj = bpy.data.objects.new("TopDownCamera", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (0.0, -0.2, 9.2)
cam_obj.rotation_euler = (math.radians(2.0), 0.0, 0.0)
bpy.context.scene.camera = cam_obj

# Lighting setup for highlighting dense spine structure and tips
light_data_sun = bpy.data.lights.new(name="TopSun", type='SUN')
light_data_sun.energy = 3.5
light_sun_obj = bpy.data.objects.new(name="TopSun", object_data=light_data_sun)
bpy.context.collection.objects.link(light_sun_obj)
light_sun_obj.location = (2.0, -2.0, 8.0)
light_sun_obj.rotation_euler = (math.radians(20.0), math.radians(15.0), 0.0)

light_data_rim = bpy.data.lights.new(name="CenterHighlight", type='POINT')
light_data_rim.energy = 250.0
light_rim_obj = bpy.data.objects.new(name="CenterHighlight", object_data=light_data_rim)
bpy.context.collection.objects.link(light_rim_obj)
light_rim_obj.location = (0.0, 0.0, 5.0)
