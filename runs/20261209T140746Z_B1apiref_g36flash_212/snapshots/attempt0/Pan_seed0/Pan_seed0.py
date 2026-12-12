import bpy
import bmesh
import math
from mathutils import Vector

# --------------------------------------------------------------------
# 1. SCENE CLEANUP & SETUP
# --------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# Delete any existing objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Remove orphaned datablocks
for cat in [bpy.data.objects, bpy.data.meshes, bpy.data.materials]:
    for item in list(cat):
        cat.remove(item)

# Reset 3D cursor position
bpy.context.scene.cursor.location = (0, 0, 0)

# Set render engine to Blender EEVEE for compatibility
bpy.context.scene.render.engine = 'BLENDER_EEVEE'


# --------------------------------------------------------------------
# 2. MATERIAL CREATION (Procedural Shader Nodes)
# --------------------------------------------------------------------
def create_material(name, color, metallic=0.0, roughness=0.4):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_body = create_material("Pan_Body_DarkBlueGray", (0.06, 0.08, 0.11, 1.0), metallic=0.15, roughness=0.35)
mat_base = create_material("Pan_Base_Disk", (0.55, 0.55, 0.58, 1.0), metallic=0.85, roughness=0.25)
mat_bracket = create_material("Metal_Bracket", (0.10, 0.10, 0.11, 1.0), metallic=0.9, roughness=0.3)
mat_shank = create_material("Metal_Shank", (0.22, 0.22, 0.24, 1.0), metallic=0.85, roughness=0.3)
mat_wood = create_material("Wood_Grip", (0.75, 0.52, 0.28, 1.0), metallic=0.0, roughness=0.45)
mat_brass = create_material("Brass_Rivets", (0.82, 0.68, 0.35, 1.0), metallic=0.95, roughness=0.2)


# --------------------------------------------------------------------
# 3. PAN BODY GENERATION
# --------------------------------------------------------------------
def build_pan_body():
    bm = bmesh.new()
    profile = []
    
    # Bottom base exterior with shallow concentric induction grooves
    N_base = 24
    r_base_max = 0.095
    for i in range(N_base + 1):
        t = i / N_base
        r = r_base_max * t
        if 0.025 < r < 0.090:
            z = -0.0006 * (0.5 + 0.5 * math.cos(r * math.pi * 80.0))
        else:
            z = 0.0
        profile.append((r, z))
        
    # Outer bottom fillet & flared outer wall
    N_wall = 24
    r_top = 0.152
    z_top = 0.048
    for i in range(1, N_wall + 1):
        t = i / N_wall
        r = r_base_max + (r_top - r_base_max) * (0.35 * t + 0.65 * (t**2))
        z = z_top * (t**1.3)
        profile.append((r, z))
        
    # Top rim lip (filleted crest)
    N_rim = 8
    for i in range(1, N_rim + 1):
        t = i / N_rim
        ang = math.pi * t
        r = 0.1495 + 0.0035 * math.cos(ang - 0.2 * math.pi)
        z = 0.0488 + 0.0016 * math.sin(ang - 0.2 * math.pi)
        profile.append((r, z))
        
    # Inner flared wall down to inner floor
    r_in_bottom = 0.090
    z_in_bottom = 0.0045
    r_in_top = 0.147
    z_in_top = 0.048
    for i in range(1, N_wall + 1):
        t = 1.0 - (i / N_wall)
        r = r_in_bottom + (r_in_top - r_in_bottom) * (0.35 * t + 0.65 * (t**2))
        z = z_in_bottom + (z_in_top - z_in_bottom) * (t**1.3)
        profile.append((r, z))
        
    # Inner floor to center
    for i in range(1, N_base + 1):
        t = 1.0 - (i / N_base)
        r = r_in_bottom * t
        z = z_in_bottom
        profile.append((r, z))
        
    # Build 2D profile edges
    verts_2d = [bm.verts.new((p[0], 0, p[1])) for p in profile]
    edges_2d = [bm.edges.new((verts_2d[i], verts_2d[i+1])) for i in range(len(verts_2d)-1)]
    
    # Spin 360 degrees around Z axis
    bmesh.ops.spin(
        bm,
        geom=verts_2d + edges_2d,
        axis=(0, 0, 1),
        cent=(0, 0, 0),
        angle=2.0 * math.pi,
        steps=64,
        dduplicate=False
    )
    
    # Merge center verts at r=0
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0008)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Pan_Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Pan_Body", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_body)
    
    # Assign induction base material to bottom exterior faces
    obj.data.materials.append(mat_base)
    base_mat_idx = 1
    
    bm_edit = bmesh.new()
    bm_edit.from_mesh(obj.data)
    for f in bm_edit.faces:
        if f.normal.z < -0.5 and f.calc_center_median().z < 0.001:
            f.material_index = base_mat_idx
    bm_edit.to_mesh(obj.data)
    bm_edit.free()
    
    return obj


# --------------------------------------------------------------------
# 4. BRACKET / MOUNTING SOCKET GENERATION
# --------------------------------------------------------------------
def build_bracket():
    bm = bmesh.new()
    angle_rad = math.radians(11.0)
    
    sections = [
        (0.138, 0.030, 0.036, 0.032),
        (0.145, 0.030 + 0.007 * math.tan(angle_rad), 0.030, 0.024),
        (0.155, 0.030 + 0.017 * math.tan(angle_rad), 0.024, 0.016),
        (0.170, 0.030 + 0.032 * math.tan(angle_rad), 0.020, 0.012),
    ]
    
    grid_rings = []
    for x, z_c, wy, hz in sections:
        ring = []
        for i in range(8):
            ang = i * (2.0 * math.pi / 8)
            y = (wy / 2.0) * math.cos(ang)
            z = z_c + (hz / 2.0) * math.sin(ang)
            x_curr = x
            if x == 0.138:
                R = 0.140
                x_curr = math.sqrt(max(0.001, R**2 - y**2))
            v = bm.verts.new((x_curr, y, z))
            ring.append(v)
        grid_rings.append(ring)
        
    for r in range(len(grid_rings) - 1):
        ring1 = grid_rings[r]
        ring2 = grid_rings[r+1]
        for i in range(8):
            ni = (i + 1) % 8
            bm.faces.new([ring1[i], ring1[ni], ring2[ni], ring2[i]])
            
    bm.faces.new(grid_rings[0])
    bm.faces.new(list(reversed(grid_rings[-1])))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Bracket_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Handle_Bracket", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_bracket)
    return obj


# --------------------------------------------------------------------
# 5. METAL HANDLE SHANK (with Rectangular Hanging Slot)
# --------------------------------------------------------------------
def build_metal_shank():
    bm = bmesh.new()
    angle_rad = math.radians(11.0)
    
    P0 = Vector((0.170, 0.0, 0.030 + 0.032 * math.tan(angle_rad)))
    v_dir = Vector((math.cos(angle_rad), 0.0, math.sin(angle_rad)))
    v_up = Vector((-math.sin(angle_rad), 0.0, math.cos(angle_rad)))
    v_side = Vector((0.0, 1.0, 0.0))
    
    thick = 0.004
    
    def loc_to_world(u, v, w):
        return P0 + u * v_dir + v * v_side + w * v_up

    u_coords = [0.0, 0.04, 0.08, 0.12, 0.160, 0.166, 0.180, 0.194, 0.200, 0.205]
    
    sections = []
    for u in u_coords:
        if u <= 0.190:
            w_u = 0.020 - (0.002 * (u / 0.190))
        else:
            rem = (u - 0.190) / 0.015
            w_u = 0.018 * math.sqrt(max(0.0, 1.0 - rem**2))
            
        v_outer = w_u / 2.0
        
        if 0.165 <= u <= 0.195:
            rel_u = (u - 0.180) / 0.012
            if abs(rel_u) <= 1.0:
                v_slot = 0.0038 * math.sqrt(max(0.0, 1.0 - rel_u**4))
            else:
                v_slot = 0.0
            sections.append(('slot', u, v_outer, v_slot))
        else:
            sections.append(('solid', u, v_outer, 0.0))
            
    vert_rings = []
    for sec in sections:
        stype, u, v_out, v_sl = sec
        ring = {}
        if stype == 'solid':
            if v_out < 0.0005:
                v_top = bm.verts.new(loc_to_world(u, 0, thick/2.0))
                v_bot = bm.verts.new(loc_to_world(u, 0, -thick/2.0))
                ring['type'] = 'point'
                ring['verts'] = [v_top, v_bot]
            else:
                v_tr = bm.verts.new(loc_to_world(u, v_out, thick/2.0))
                v_tl = bm.verts.new(loc_to_world(u, -v_out, thick/2.0))
                v_bl = bm.verts.new(loc_to_world(u, -v_out, -thick/2.0))
                v_br = bm.verts.new(loc_to_world(u, v_out, -thick/2.0))
                ring['type'] = 'box'
                ring['verts'] = [v_tr, v_tl, v_bl, v_br]
        elif stype == 'slot':
            if v_sl > 0.0005:
                tor = bm.verts.new(loc_to_world(u, v_out, thick/2.0))
                tol = bm.verts.new(loc_to_world(u, -v_out, thick/2.0))
                tsl = bm.verts.new(loc_to_world(u, -v_sl, thick/2.0))
                tsr = bm.verts.new(loc_to_world(u, v_sl, thick/2.0))
                bor = bm.verts.new(loc_to_world(u, v_out, -thick/2.0))
                bol = bm.verts.new(loc_to_world(u, -v_out, -thick/2.0))
                bsl = bm.verts.new(loc_to_world(u, -v_sl, -thick/2.0))
                bsr = bm.verts.new(loc_to_world(u, v_sl, -thick/2.0))
                ring['type'] = 'slot'
                ring['top'] = [tor, tol, tsl, tsr]
                ring['bot'] = [bor, bol, bsl, bsr]
            else:
                v_tr = bm.verts.new(loc_to_world(u, v_out, thick/2.0))
                v_tl = bm.verts.new(loc_to_world(u, -v_out, thick/2.0))
                v_bl = bm.verts.new(loc_to_world(u, -v_out, -thick/2.0))
                v_br = bm.verts.new(loc_to_world(u, v_out, -thick/2.0))
                ring['type'] = 'box'
                ring['verts'] = [v_tr, v_tl, v_bl, v_br]
        vert_rings.append(ring)
        
    for i in range(len(vert_rings) - 1):
        r1, r2 = vert_rings[i], vert_rings[i+1]
        t1, t2 = r1['type'], r2['type']
        
        if t1 == 'box' and t2 == 'box':
            v1, v2 = r1['verts'], r2['verts']
            for k in range(4):
                nk = (k + 1) % 4
                bm.faces.new([v1[k], v1[nk], v2[nk], v2[k]])
                
        elif t1 == 'box' and t2 == 'slot':
            v1 = r1['verts']
            t2_top, t2_bot = r2['top'], r2['bot']
            bm.faces.new([v1[0], v1[3], t2_bot[0], t2_top[0]])
            bm.faces.new([v1[1], t2_top[1], t2_bot[1], v1[2]])
            bm.faces.new([v1[0], t2_top[0], t2_top[3]])
            bm.faces.new([v1[0], t2_top[3], t2_top[2], v1[1]])
            bm.faces.new([v1[1], t2_top[2], t2_top[1]])
            bm.faces.new([v1[3], t2_bot[3], t2_bot[0]])
            bm.faces.new([v1[3], v1[2], t2_bot[2], t2_bot[3]])
            bm.faces.new([v1[2], t2_bot[1], t2_bot[2]])
            
        elif t1 == 'slot' and t2 == 'slot':
            t1_top, t1_bot = r1['top'], r1['bot']
            t2_top, t2_bot = r2['top'], r2['bot']
            bm.faces.new([t1_top[0], t1_bot[0], t2_bot[0], t2_top[0]])
            bm.faces.new([t1_top[1], t2_top[1], t2_bot[1], t1_bot[1]])
            bm.faces.new([t1_top[3], t2_top[3], t2_bot[3], t1_bot[3]])
            bm.faces.new([t1_top[2], t1_bot[2], t2_bot[2], t2_top[2]])
            bm.faces.new([t1_top[0], t2_top[0], t2_top[3], t1_top[3]])
            bm.faces.new([t1_top[1], t1_top[2], t2_top[2], t2_top[1]])
            bm.faces.new([t1_bot[0], t1_bot[3], t2_bot[3], t2_bot[0]])
            bm.faces.new([t1_bot[1], t2_bot[1], t2_bot[2], t1_bot[2]])
            
        elif t1 == 'slot' and t2 == 'box':
            t1_top, t1_bot = r1['top'], r1['bot']
            v2 = r2['verts']
            bm.faces.new([t1_top[0], t1_bot[0], v2[3], v2[0]])
            bm.faces.new([t1_top[1], v2[1], v2[2], t1_bot[1]])
            bm.faces.new([t1_top[0], t1_top[3], v2[0]])
            bm.faces.new([t1_top[3], t1_top[2], v2[1], v2[0]])
            bm.faces.new([t1_top[2], t1_top[1], v2[1]])
            bm.faces.new([t1_bot[0], v2[3], t1_bot[3]])
            bm.faces.new([t1_bot[3], t1_bot[2], v2[2], v2[3]])
            bm.faces.new([t1_bot[2], t1_bot[1], v2[2]])
            
        elif t1 == 'box' and t2 == 'point':
            v1 = r1['verts']
            v2_top, v2_bot = r2['verts']
            bm.faces.new([v1[0], v1[1], v2_top])
            bm.faces.new([v1[3], v2_bot, v1[2]])
            bm.faces.new([v1[0], v2_top, v2_bot, v1[3]])
            bm.faces.new([v1[1], v1[2], v2_bot, v2_top])

    if vert_rings[0]['type'] == 'box':
        bm.faces.new(list(reversed(vert_rings[0]['verts'])))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Shank_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Handle_Metal_Shank", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_shank)
    return obj


# --------------------------------------------------------------------
# 6. WOODEN GRIP SECTION GENERATION
# --------------------------------------------------------------------
def build_wooden_grip():
    bm = bmesh.new()
    angle_rad = math.radians(11.0)
    
    P0 = Vector((0.170, 0.0, 0.030 + 0.032 * math.tan(angle_rad)))
    v_dir = Vector((math.cos(angle_rad), 0.0, math.sin(angle_rad)))
    v_up = Vector((-math.sin(angle_rad), 0.0, math.cos(angle_rad)))
    v_side = Vector((0.0, 1.0, 0.0))
    
    def loc_to_world(u, v, w):
        return P0 + u * v_dir + v * v_side + w * v_up

    u_start = 0.020
    u_end = 0.150
    L_wood = u_end - u_start
    
    N_u = 24
    N_around = 16
    
    grid_rings = []
    for i in range(N_u + 1):
        t = i / N_u
        u = u_start + L_wood * t
        
        env = math.sin(math.pi * t) ** 0.35
        width = 0.020 + 0.008 * env
        thick_top = 0.002 + 0.007 * env
        thick_bot = 0.002 + 0.0085 * env
        
        if 0.15 < t < 0.85:
            wave = 0.0012 * math.sin((t - 0.15) / 0.70 * math.pi * 3.0)
            thick_bot += wave
            
        ring = []
        for j in range(N_around):
            ang = j * (2.0 * math.pi / N_around)
            v = (width / 2.0) * math.cos(ang)
            if math.sin(ang) >= 0:
                w = thick_top * math.sin(ang)
            else:
                w = thick_bot * math.sin(ang)
                
            v_mesh = bm.verts.new(loc_to_world(u, v, w))
            ring.append(v_mesh)
        grid_rings.append(ring)
        
    for r in range(N_u):
        ring1 = grid_rings[r]
        ring2 = grid_rings[r+1]
        for j in range(N_around):
            nj = (j + 1) % N_around
            bm.faces.new([ring1[j], ring1[nj], ring2[nj], ring2[j]])
            
    bm.faces.new(grid_rings[0])
    bm.faces.new(list(reversed(grid_rings[-1])))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Wood_Grip_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Wooden_Grip", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_wood)
    
    # Subdivision modifier for smooth grip
    subd = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 2
    subd.render_levels = 2
    
    return obj


# --------------------------------------------------------------------
# 7. RIVET PINS GENERATION
# --------------------------------------------------------------------
def build_rivets():
    bm = bmesh.new()
    angle_rad = math.radians(11.0)
    
    P0 = Vector((0.170, 0.0, 0.030 + 0.032 * math.tan(angle_rad)))
    v_dir = Vector((math.cos(angle_rad), 0.0, math.sin(angle_rad)))
    v_up = Vector((-math.sin(angle_rad), 0.0, math.cos(angle_rad)))
    
    def add_cylinder(center, radius, height, axis, segments=16):
        u_axis = axis.normalized()
        if abs(u_axis.x) < 0.9:
            v_perp1 = u_axis.cross(Vector((1, 0, 0))).normalized()
        else:
            v_perp1 = u_axis.cross(Vector((0, 1, 0))).normalized()
        v_perp2 = u_axis.cross(v_perp1).normalized()
        
        top_ring = []
        bot_ring = []
        for i in range(segments):
            ang = i * (2.0 * math.pi / segments)
            off = radius * (math.cos(ang) * v_perp1 + math.sin(ang) * v_perp2)
            p_top = center + (height / 2.0) * u_axis + off
            p_bot = center - (height / 2.0) * u_axis + off
            top_ring.append(bm.verts.new(p_top))
            bot_ring.append(bm.verts.new(p_bot))
            
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new([top_ring[i], top_ring[ni], bot_ring[ni], bot_ring[i]])
            
        bm.faces.new(top_ring)
        bm.faces.new(list(reversed(bot_ring)))

    # Bracket rivets
    for pos in [Vector((0.137, -0.010, 0.030)), Vector((0.137, 0.010, 0.030))]:
        add_cylinder(pos, radius=0.003, height=0.007, axis=Vector((1, 0, 0)))
        
    # Wood grip pins
    for u_p in [0.045, 0.125]:
        add_cylinder(P0 + u_p * v_dir, radius=0.0025, height=0.020, axis=v_up)
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Rivets_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Rivets", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_brass)
    return obj


# --------------------------------------------------------------------
# 8. ASSEMBLY AND JOINING
# --------------------------------------------------------------------
pan_obj = build_pan_body()
bracket_obj = build_bracket()
shank_obj = build_metal_shank()
wood_obj = build_wooden_grip()
rivets_obj = build_rivets()

parts = [pan_obj, bracket_obj, shank_obj, wood_obj, rivets_obj]

# Apply subdivision surface on wood object before joining
bpy.context.view_layer.objects.active = wood_obj
wood_obj.select_set(True)
for mod in list(wood_obj.modifiers):
    if mod.type == 'SUBSURF':
        bpy.ops.object.modifier_apply(modifier=mod.name)

# Apply smooth shading to all parts
for part in parts:
    bpy.context.view_layer.objects.active = part
    part.select_set(True)
    bpy.ops.object.shade_smooth()

# Select all and join into master object
bpy.ops.object.select_all(action='DESELECT')
for part in parts:
    part.select_set(True)

bpy.context.view_layer.objects.active = pan_obj
bpy.ops.object.join()

frying_pan = pan_obj
frying_pan.name = "Frying_Pan"
frying_pan.location = (0, 0, 0)