import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# Material helper compatible with Blender 4.x / 5.0 Principled BSDF
def create_material(name, color, metallic=0.0, roughness=0.5, transmission=0.0, ior=1.45, alpha=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = transmission
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = transmission
            
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = ior
            
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
            
    return mat

# Define Materials
mat_frame = create_material("Navy_Metallic_Frame", (0.012, 0.03, 0.08, 1.0), metallic=0.92, roughness=0.22)
mat_glass = create_material("Dark_Tinted_Glass", (0.03, 0.07, 0.09, 1.0), metallic=0.0, roughness=0.03, transmission=0.88, ior=1.52, alpha=0.6)
mat_pot = create_material("Terracotta_Pot", (0.48, 0.22, 0.11, 1.0), roughness=0.78)
mat_cactus = create_material("Cactus_Green", (0.05, 0.32, 0.11, 1.0), roughness=0.45)
mat_spine = create_material("Cactus_Spine", (0.85, 0.80, 0.60, 1.0), roughness=0.6)
mat_substrate = create_material("Substrate_Sand", (0.12, 0.13, 0.14, 1.0), roughness=0.88)
mat_rock = create_material("Slate_Rock", (0.18, 0.20, 0.22, 1.0), roughness=0.7)

# Tank Dimensions
W, D, H = 1.4, 0.7, 0.8
t = 0.032    # Frame beam thickness
gt = 0.012   # Glass panel thickness

# 1. BUILD METALLIC FRAME
def build_frame():
    beams = []
    
    # 4 Vertical corner posts
    for x_sign in (-1, 1):
        for y_sign in (-1, 1):
            px = x_sign * (W/2 - t/2)
            py = y_sign * (D/2 - t/2)
            bpy.ops.mesh.primitive_cube_add(size=1, location=(px, py, H/2))
            post = bpy.context.active_object
            post.scale = (t, t, H)
            beams.append(post)
            
    # 4 Bottom rails
    for y_sign in (-1, 1):
        py = y_sign * (D/2 - t/2)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, py, t/2))
        rail = bpy.context.active_object
        rail.scale = (W, t, t)
        beams.append(rail)
    for x_sign in (-1, 1):
        px = x_sign * (W/2 - t/2)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(px, 0, t/2))
        rail = bpy.context.active_object
        rail.scale = (t, D - 2*t, t)
        beams.append(rail)
        
    # 4 Top rails
    for y_sign in (-1, 1):
        py = y_sign * (D/2 - t/2)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, py, H - t/2))
        rail = bpy.context.active_object
        rail.scale = (W, t, t)
        beams.append(rail)
    for x_sign in (-1, 1):
        px = x_sign * (W/2 - t/2)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(px, 0, H - t/2))
        rail = bpy.context.active_object
        rail.scale = (t, D - 2*t, t)
        beams.append(rail)

    # Corner brackets for mechanical trim
    cb_size = t * 1.35
    for x_sign in (-1, 1):
        for y_sign in (-1, 1):
            for z_pos in (t*0.6, H - t*0.6):
                px = x_sign * (W/2 - t/2)
                py = y_sign * (D/2 - t/2)
                bpy.ops.mesh.primitive_cube_add(size=1, location=(px, py, z_pos))
                cap = bpy.context.active_object
                cap.scale = (cb_size, cb_size, cb_size * 0.8)
                beams.append(cap)

    bpy.ops.object.select_all(action='DESELECT')
    for b in beams:
        b.select_set(True)
    bpy.context.view_layer.objects.active = beams[0]
    bpy.ops.object.join()
    
    frame_obj = bpy.context.active_object
    frame_obj.name = "Aquarium_Frame"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    
    bevel = frame_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.003
    bevel.segments = 3
    
    frame_obj.data.materials.append(mat_frame)
    return frame_obj

# 2. BUILD GLASS PANELS
def build_glass_panels():
    panels = []
    
    # Bottom glass panel
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, t + gt/2))
    p_bot = bpy.context.active_object
    p_bot.scale = (W - 2*t, D - 2*t, gt)
    panels.append(p_bot)
    
    # Front glass panel
    py_front = -D/2 + t/2
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, py_front, H/2))
    p_front = bpy.context.active_object
    p_front.scale = (W - 2*t, gt, H - 2*t)
    panels.append(p_front)
    
    # Back glass panel
    py_back = D/2 - t/2
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, py_back, H/2))
    p_back = bpy.context.active_object
    p_back.scale = (W - 2*t, gt, H - 2*t)
    panels.append(p_back)

    # Left glass panel
    px_left = -W/2 + t/2
    bpy.ops.mesh.primitive_cube_add(size=1, location=(px_left, 0, H/2))
    p_left = bpy.context.active_object
    p_left.scale = (gt, D - 2*t, H - 2*t)
    panels.append(p_left)

    # Right glass panel
    px_right = W/2 - t/2
    bpy.ops.mesh.primitive_cube_add(size=1, location=(px_right, 0, H/2))
    p_right = bpy.context.active_object
    p_right.scale = (gt, D - 2*t, H - 2*t)
    panels.append(p_right)

    bpy.ops.object.select_all(action='DESELECT')
    for p in panels:
        p.select_set(True)
    bpy.context.view_layer.objects.active = panels[0]
    bpy.ops.object.join()
    
    glass_obj = bpy.context.active_object
    glass_obj.name = "Aquarium_Glass"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    glass_obj.data.materials.append(mat_glass)
    return glass_obj

# 3. BUILD SUBSTRATE
def build_substrate():
    sub_height = 0.045
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, t + gt + sub_height/2))
    sub = bpy.context.active_object
    sub.name = "Substrate"
    sub.scale = (W - 2*t - 0.004, D - 2*t - 0.004, sub_height)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    sub.data.materials.append(mat_substrate)
    return sub

# 4. BUILD TERRACOTTA POT
def build_pot(location):
    bm = bmesh.new()
    r_base, r_top, r_rim = 0.10, 0.13, 0.142
    h_body, h_rim = 0.16, 0.04
    segments = 24
    
    z0, z1, z2 = 0.0, h_body, h_body + h_rim
    
    def add_ring(r, z):
        return [bm.verts.new((r * math.cos(2*math.pi*i/segments), r * math.sin(2*math.pi*i/segments), z)) for i in range(segments)]
        
    v_bot = bm.verts.new((0, 0, z0))
    r0_verts = add_ring(r_base, z0)
    r1_verts = add_ring(r_top, z1)
    r2_verts = add_ring(r_rim, z1)
    r3_verts = add_ring(r_rim, z2)
    r4_verts = add_ring(r_top * 0.92, z2)
    
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new([v_bot, r0_verts[i_next], r0_verts[i]])
        
    for r_a, r_b in [(r0_verts, r1_verts), (r1_verts, r2_verts), (r2_verts, r3_verts), (r3_verts, r4_verts)]:
        for i in range(segments):
            i_next = (i + 1) % segments
            bm.faces.new([r_a[i], r_a[i_next], r_b[i_next], r_b[i]])
            
    r_soil = add_ring(r_top * 0.9, z1 + 0.02)
    v_soil_center = bm.verts.new((0, 0, z1 + 0.02))
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new([v_soil_center, r_soil[i], r_soil[i_next]])
        bm.faces.new([r4_verts[i], r4_verts[i_next], r_soil[i_next], r_soil[i]])

    bm.normal_update()
    me = bpy.data.meshes.new("Terracotta_Pot")
    bm.to_mesh(me)
    bm.free()
    
    pot_obj = bpy.data.objects.new("Terracotta_Pot", me)
    bpy.context.collection.objects.link(pot_obj)
    pot_obj.location = location
    pot_obj.data.materials.append(mat_pot)
    return pot_obj

# 5. BUILD PROCEDURAL CACTUS
def create_cactus_body(name, location, radius_outer=0.07, radius_inner=0.05, height=0.36, num_ribs=10, segments=20):
    bm = bmesh.new()
    layers = []
    num_points = num_ribs * 2
    
    for i in range(segments + 1):
        t_val = i / segments
        if t_val < 0.08:
            scale = math.sin((t_val / 0.08) * (math.pi / 2)) * 0.75 + 0.25
        elif t_val > 0.8:
            scale = math.cos(((t_val - 0.8) / 0.2) * (math.pi / 2))
        else:
            scale = 1.0
            
        z = t_val * height
        r_out = radius_outer * scale
        r_in = radius_inner * scale
        
        layer_verts = []
        for j in range(num_points):
            angle = (j / num_points) * 2 * math.pi
            r = r_out if (j % 2 == 0) else r_in
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            layer_verts.append(v)
        layers.append(layer_verts)
        
    v_bot = bm.verts.new((0, 0, 0))
    for j in range(num_points):
        j_next = (j + 1) % num_points
        bm.faces.new([v_bot, layers[0][j_next], layers[0][j]])
        
    for i in range(segments):
        l1, l2 = layers[i], layers[i+1]
        for j in range(num_points):
            j_next = (j + 1) % num_points
            bm.faces.new([l1[j], l1[j_next], l2[j_next], l2[j]])
            
    v_top = bm.verts.new((0, 0, height))
    l_last = layers[-1]
    for j in range(num_points):
        j_next = (j + 1) % num_points
        bm.faces.new([v_top, l_last[j], l_last[j_next]])
        
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.data.materials.append(mat_cactus)
    
    for poly in obj.data.polygons:
        poly.use_smooth = True
        
    return obj

def create_cactus_arm(name, location, is_left=False):
    bm = bmesh.new()
    radius_outer, radius_inner = 0.038, 0.026
    num_ribs, segments = 8, 14
    num_points = num_ribs * 2
    r_bend = 0.07
    
    layers = []
    for i in range(segments + 1):
        t_val = i / segments
        curve_angle = (t_val ** 1.3) * (math.pi / 2)
        
        dx = (-r_bend * math.sin(curve_angle) - t_val * 0.03) if is_left else (r_bend * math.sin(curve_angle) + t_val * 0.03)
        dz = r_bend * (1.0 - math.cos(curve_angle)) + t_val * 0.10
        
        scale = 1.0 if t_val < 0.75 else math.cos(((t_val - 0.75) / 0.25) * (math.pi / 2))
        r_out = radius_outer * scale
        r_in = radius_inner * scale
        
        layer_verts = []
        for j in range(num_points):
            a = (j / num_points) * 2 * math.pi
            r = r_out if (j % 2 == 0) else r_in
            lx = r * math.cos(a)
            ly = r * math.sin(a)
            
            if is_left:
                vx = dx + lx * math.cos(-curve_angle)
                vy = ly
                vz = dz + lx * math.sin(-curve_angle)
            else:
                vx = dx + lx * math.cos(curve_angle)
                vy = ly
                vz = dz - lx * math.sin(curve_angle)
                
            v = bm.verts.new((vx, vy, vz))
            layer_verts.append(v)
        layers.append(layer_verts)
        
    for i in range(segments):
        l1, l2 = layers[i], layers[i+1]
        for j in range(num_points):
            j_next = (j + 1) % num_points
            bm.faces.new([l1[j], l1[j_next], l2[j_next], l2[j]])
            
    center_top = Vector((layers[-1][0].co + layers[-1][num_points//2].co)) * 0.5
    vt = bm.verts.new(center_top)
    for j in range(num_points):
        j_next = (j + 1) % num_points
        bm.faces.new([vt, layers[-1][j], layers[-1][j_next]])

    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    
    arm = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(arm)
    arm.location = location
    arm.data.materials.append(mat_cactus)
    for poly in arm.data.polygons:
        poly.use_smooth = True
    return arm

def add_spines_to_cactus(cactus_obj, r_out=0.07, height=0.36, num_ribs=10):
    bm = bmesh.new()
    spine_len = 0.014
    spine_r = 0.0015
    rib_points = 6
    
    for h_idx in range(rib_points):
        z_frac = 0.18 + (h_idx / (rib_points - 1)) * 0.72
        z_pos = z_frac * height
        r_scale = math.cos(((z_frac - 0.8) / 0.2) * (math.pi / 2)) if z_frac > 0.8 else 1.0
        r_curr = r_out * r_scale
        
        for rib in range(num_ribs):
            angle = (rib / num_ribs) * 2 * math.pi
            base_pt = Vector((r_curr * math.cos(angle), r_curr * math.sin(angle), z_pos))
            
            for i in range(3):
                ang_offset = (i - 1) * 0.35
                dir_vec = Vector((math.cos(angle)*math.cos(ang_offset), math.sin(angle)*math.cos(ang_offset), math.sin(ang_offset)*0.5 + 0.3)).normalized()
                
                v_tip = bm.verts.new(base_pt + dir_vec * spine_len)
                c_verts = []
                c_seg = 4
                for s in range(c_seg):
                    sa = 2 * math.pi * s / c_seg
                    perp1 = Vector((-math.sin(angle), math.cos(angle), 0))
                    perp2 = dir_vec.cross(perp1).normalized()
                    sv = base_pt + (perp1 * math.cos(sa) + perp2 * math.sin(sa)) * spine_r
                    c_verts.append(bm.verts.new(sv))
                
                for s in range(c_seg):
                    s_next = (s + 1) % c_seg
                    bm.faces.new([c_verts[s], c_verts[s_next], v_tip])

    bm.normal_update()
    me_spines = bpy.data.meshes.new("Cactus_Spines")
    bm.to_mesh(me_spines)
    bm.free()
    
    spines_obj = bpy.data.objects.new("Cactus_Spines", me_spines)
    spines_obj.location = cactus_obj.location
    bpy.context.collection.objects.link(spines_obj)
    spines_obj.data.materials.append(mat_spine)
    return spines_obj

def build_barrel_cactus(location):
    bm = bmesh.new()
    r_out, r_in = 0.075, 0.058
    height = 0.13
    num_ribs = 12
    num_points = num_ribs * 2
    segments = 14
    
    layers = []
    for i in range(segments + 1):
        t_val = i / segments
        scale = math.sin(t_val * math.pi) ** 0.65
        z = t_val * height
        
        layer_verts = []
        for j in range(num_points):
            a = (j / num_points) * 2 * math.pi
            r = (r_out if (j % 2 == 0) else r_in) * scale
            x = r * math.cos(a)
            y = r * math.sin(a)
            v = bm.verts.new((x, y, z))
            layer_verts.append(v)
        layers.append(layer_verts)
        
    v_bot = bm.verts.new((0, 0, 0))
    v_top = bm.verts.new((0, 0, height))
    for j in range(num_points):
        j_n = (j + 1) % num_points
        bm.faces.new([v_bot, layers[0][j_n], layers[0][j]])
        bm.faces.new([v_top, layers[-1][j], layers[-1][j_n]])
        
    for i in range(segments):
        l1, l2 = layers[i], layers[i+1]
        for j in range(num_points):
            j_n = (j + 1) % num_points
            bm.faces.new([l1[j], l1[j_n], l2[j_n], l2[j]])
            
    bm.normal_update()
    me = bpy.data.meshes.new("BarrelCactus")
    bm.to_mesh(me)
    bm.free()
    
    bc = bpy.data.objects.new("BarrelCactus", me)
    bpy.context.collection.objects.link(bc)
    bc.location = location
    bc.data.materials.append(mat_cactus)
    for poly in bc.data.polygons:
        poly.use_smooth = True
    return bc

# 6. BUILD ROCKS AND LANDSCAPE ACCENTS (Targeted strictly on the left side)
def build_rocks(z_base):
    rock_positions = [
        Vector((-0.52, -0.12, z_base)),
        Vector((-0.48,  0.14, z_base)),
        Vector((-0.28, -0.15, z_base)),
        Vector((-0.18, -0.06, z_base)),
        Vector((-0.32,  0.16, z_base)),
    ]
    rock_scales = [
        Vector((0.045, 0.038, 0.025)),
        Vector((0.065, 0.048, 0.032)),
        Vector((0.038, 0.032, 0.022)),
        Vector((0.055, 0.042, 0.028)),
        Vector((0.042, 0.036, 0.022)),
    ]
    
    random.seed(42)
    for i, (pos, scale) in enumerate(zip(rock_positions, rock_scales)):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=pos)
        rock = bpy.context.active_object
        rock.name = f"Rock_{i+1}"
        rock.scale = scale
        rock.rotation_euler = Euler((random.uniform(0, 0.5), random.uniform(0, 0.5), random.uniform(0, 3.14)), 'XYZ')
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        rock.data.materials.append(mat_rock)
        for poly in rock.data.polygons:
            poly.use_smooth = True

# CONSTRUCT ALL COMPONENTS
frame = build_frame()
glass = build_glass_panels()
substrate = build_substrate()

# Heights & Substrate Base Position
z_sub_top = t + gt + 0.045

# Position Cactus Setup cleanly on the Left Side of the Tank Floor (-X region)
pot_loc = Vector((-0.40, -0.02, z_sub_top))
pot = build_pot(pot_loc)

cactus_loc = pot_loc + Vector((0, 0, 0.18))
main_cactus = create_cactus_body("Main_Cactus", cactus_loc, radius_outer=0.07, height=0.36, num_ribs=10)

arm_right = create_cactus_arm("Cactus_Arm_Right", cactus_loc + Vector((0.04, 0.0, 0.14)), is_left=False)
arm_left = create_cactus_arm("Cactus_Arm_Left", cactus_loc + Vector((-0.04, 0.0, 0.10)), is_left=True)

add_spines_to_cactus(main_cactus, r_out=0.07, height=0.36, num_ribs=10)

barrel_loc = Vector((-0.20, 0.10, z_sub_top))
barrel_cactus = build_barrel_cactus(barrel_loc)

build_rocks(z_sub_top)

# Clear active selection and keep scene clean
bpy.ops.object.select_all(action='DESELECT')
frame.select_set(True)
bpy.context.view_layer.objects.active = frame