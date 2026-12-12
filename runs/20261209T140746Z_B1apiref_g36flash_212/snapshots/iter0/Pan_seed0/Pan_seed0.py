import bpy
import bmesh
import math
from mathutils import Vector

# --------------------------------------------------------------------
# 1. SCENE CLEANUP & SETUP
# --------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# Delete any lingering objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Remove orphaned datablocks
for cat in [bpy.data.objects, bpy.data.meshes, bpy.data.materials]:
    for item in list(cat):
        cat.remove(item)

# Reset 3D cursor position
bpy.context.scene.cursor.location = (0, 0, 0)

# Set render engine to EEVEE
bpy.context.scene.render.engine = 'BLENDER_EEVEE'


# --------------------------------------------------------------------
# 2. MATERIALS SETUP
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

mat_interior = create_material("Pan_Interior_DarkBlueGray", (0.07, 0.09, 0.14, 1.0), metallic=0.1, roughness=0.35)
mat_exterior = create_material("Pan_Exterior_DarkBody", (0.03, 0.03, 0.04, 1.0), metallic=0.2, roughness=0.4)
mat_base     = create_material("Pan_Base_InductionMetal", (0.65, 0.65, 0.68, 1.0), metallic=0.85, roughness=0.25)
mat_shank    = create_material("Metal_Shank", (0.22, 0.22, 0.24, 1.0), metallic=0.9, roughness=0.25)
mat_wood     = create_material("Wood_Grip", (0.78, 0.55, 0.32, 1.0), metallic=0.0, roughness=0.45)
mat_brass    = create_material("Rivets_Brass", (0.75, 0.60, 0.30, 1.0), metallic=0.95, roughness=0.2)


# --------------------------------------------------------------------
# 3. PAN BODY GENERATION (Spinning 2D Profile with Material Indexing)
# --------------------------------------------------------------------
def build_pan_body():
    bm = bmesh.new()
    profile_points = []
    
    # Material Index 0: Dark blue-gray interior
    # Material Index 1: Dark exterior body
    # Material Index 2: Metallic induction base disc
    
    # 1. Interior cooking floor (center to inner curve start)
    N_floor = 14
    for i in range(N_floor):
        t = i / (N_floor - 1)
        r = 0.115 * t
        z = 0.003 * (t ** 2) + 0.002
        profile_points.append((r, z, 0))
        
    # 2. Inner curved flared side wall
    N_wall = 14
    for i in range(1, N_wall):
        t = i / (N_wall - 1)
        st = 3 * (t ** 2) - 2 * (t ** 3)
        r = 0.115 + (0.148 - 0.115) * st
        z = 0.005 + (0.048 - 0.005) * (t ** 1.2)
        profile_points.append((r, z, 0))
        
    # 3. Rounded top rim lip
    N_rim = 6
    for i in range(1, N_rim):
        ang = (i / (N_rim - 1)) * math.pi
        r = 0.148 + 0.003 * math.sin(ang)
        z = 0.048 + 0.003 * math.cos(ang - math.pi / 2.0)
        profile_points.append((r, z, 1))
        
    # 4. Outer curved wall down to base junction
    for i in range(1, N_wall):
        t = i / (N_wall - 1)
        st = 3 * (t ** 2) - 2 * (t ** 3)
        r = 0.151 - (0.151 - 0.122) * st
        z = 0.045 - (0.045 - 0.000) * (t ** 1.1)
        profile_points.append((r, z, 1))
        
    # 5. Outer base bottom plate to center
    for i in range(1, N_floor):
        t = 1.0 - (i / (N_floor - 1))
        r = 0.122 * t
        z = -0.0005 * (1.0 - t ** 2)
        profile_points.append((r, z, 2))
        
    # Create profile vertices and spin each segment into faces
    v_curr = bm.verts.new((profile_points[0][0], 0, profile_points[0][1]))
    
    for i in range(len(profile_points) - 1):
        p_next = profile_points[i + 1]
        mat_idx = profile_points[i][2]
        v_next = bm.verts.new((p_next[0], 0, p_next[1]))
        
        edge = bm.edges.new((v_curr, v_next))
        
        res = bmesh.ops.spin(
            bm,
            geom=[edge],
            axis=(0, 0, 1),
            cent=(0, 0, 0),
            angle=2.0 * math.pi,
            steps=64
        )
        
        for ele in res['geom']:
            if isinstance(ele, bmesh.types.BMFace):
                ele.material_index = mat_idx
                
        v_curr = v_next

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Pan_Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Pan_Body", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_interior)
    obj.data.materials.append(mat_exterior)
    obj.data.materials.append(mat_base)
    return obj


# --------------------------------------------------------------------
# 4. MOUNTING BRACKET
# --------------------------------------------------------------------
def build_bracket():
    bm = bmesh.new()
    ang_rad = math.radians(9.0)
    P0 = Vector((0.144, 0.0, 0.030))
    v_dir = Vector((math.cos(ang_rad), 0.0, math.sin(ang_rad)))
    v_up = Vector((-math.sin(ang_rad), 0.0, math.cos(ang_rad)))
    v_side = Vector((0.0, 1.0, 0.0))
    
    u_vals = [0.0, 0.010, 0.022, 0.032]
    widths = [0.038, 0.032, 0.024, 0.020]
    heights = [0.028, 0.024, 0.018, 0.014]
    
    rings = []
    for idx, u in enumerate(u_vals):
        w = widths[idx]
        h = heights[idx]
        c = P0 + u * v_dir
        ring = []
        for i in range(8):
            a = i * (2.0 * math.pi / 8.0)
            y = (w / 2.0) * math.cos(a)
            z_off = (h / 2.0) * math.sin(a)
            pt = c + y * v_side + z_off * v_up
            if u == 0.0:
                R = 0.149
                x_curv = math.sqrt(max(0.001, R**2 - y**2))
                pt.x = x_curv - 0.001
            ring.append(bm.verts.new(pt))
        rings.append(ring)
        
    for r in range(len(rings) - 1):
        r1, r2 = rings[r], rings[r + 1]
        for i in range(8):
            ni = (i + 1) % 8
            bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
            
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Bracket_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Handle_Bracket", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_shank)
    return obj


# --------------------------------------------------------------------
# 5. METAL SHANK WITH RECTANGULAR HOLE
# --------------------------------------------------------------------
def build_metal_shank():
    bm = bmesh.new()
    ang_rad = math.radians(9.0)
    P0 = Vector((0.144, 0.0, 0.030))
    v_dir = Vector((math.cos(ang_rad), 0.0, math.sin(ang_rad)))
    v_up = Vector((-math.sin(ang_rad), 0.0, math.cos(ang_rad)))
    v_side = Vector((0.0, 1.0, 0.0))
    
    thickness = 0.004
    h_half = thickness / 2.0
    
    sections_def = [
        (0.025, 0.020, 0.000),
        (0.060, 0.020, 0.000),
        (0.120, 0.020, 0.000),
        (0.170, 0.020, 0.000),
        (0.180, 0.022, 0.000),
        (0.183, 0.025, 0.010),  # Rectangular slot start
        (0.200, 0.025, 0.010),
        (0.215, 0.025, 0.010),  # Rectangular slot end
        (0.218, 0.024, 0.000),
        (0.228, 0.020, 0.000),
        (0.234, 0.008, 0.000),
    ]
    
    rings = []
    rings_win = []
    
    for u, w_out, w_in in sections_def:
        c = P0 + u * v_dir
        w_o2 = w_out / 2.0
        w_i2 = w_in / 2.0
        
        v_coords = [
            (+w_o2, +h_half),  # 0: Top Outer Right
            (+w_i2, +h_half),  # 1: Top Inner Right
            (-w_i2, +h_half),  # 2: Top Inner Left
            (-w_o2, +h_half),  # 3: Top Outer Left
            (-w_o2, -h_half),  # 4: Bot Outer Left
            (-w_i2, -h_half),  # 5: Bot Inner Left
            (+w_i2, -h_half),  # 6: Bot Inner Right
            (+w_o2, -h_half),  # 7: Bot Outer Right
        ]
        
        ring_verts = []
        for vy, vz in v_coords:
            pt = c + vy * v_side + vz * v_up
            ring_verts.append(bm.verts.new(pt))
            
        rings.append(ring_verts)
        rings_win.append(w_in)
        
    for r in range(len(rings) - 1):
        R1, R2 = rings[r], rings[r + 1]
        w_in1, w_in2 = rings_win[r], rings_win[r + 1]
        
        bm.faces.new([R1[0], R1[1], R2[1], R2[0]])
        bm.faces.new([R1[2], R1[3], R2[3], R2[2]])
        bm.faces.new([R1[3], R1[4], R2[4], R2[3]])
        bm.faces.new([R1[4], R1[5], R2[5], R2[4]])
        bm.faces.new([R1[6], R1[7], R2[7], R2[6]])
        bm.faces.new([R1[7], R1[0], R2[0], R2[7]])
        
        if w_in1 > 0.0001 or w_in2 > 0.0001:
            bm.faces.new([R1[1], R1[6], R2[6], R2[1]])
            bm.faces.new([R1[5], R1[2], R2[2], R2[5]])
            
    R0 = rings[0]
    bm.faces.new([R0[3], R0[4], R0[7], R0[0]])
    
    RE = rings[-1]
    bm.faces.new([RE[0], RE[7], RE[4], RE[3]])
    
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Shank_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Handle_Metal_Shank", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_shank)
    return obj


# --------------------------------------------------------------------
# 6. WOODEN GRIP SECTION
# --------------------------------------------------------------------
def build_wooden_grip():
    bm = bmesh.new()
    ang_rad = math.radians(9.0)
    P0 = Vector((0.144, 0.0, 0.030))
    v_dir = Vector((math.cos(ang_rad), 0.0, math.sin(ang_rad)))
    v_up = Vector((-math.sin(ang_rad), 0.0, math.cos(ang_rad)))
    v_side = Vector((0.0, 1.0, 0.0))
    
    u_start = 0.032
    u_end = 0.165
    N_u = 18
    N_ring = 16
    
    grid_rings = []
    for i in range(N_u + 1):
        t = i / N_u
        u = u_start + (u_end - u_start) * t
        
        env = math.sin(math.pi * t) ** 0.4
        w = 0.021 + 0.007 * env
        h_top = 0.007 + 0.004 * env
        h_bot = 0.007 + 0.005 * env
        
        if 0.2 < t < 0.8:
            h_bot += 0.0012 * math.sin((t - 0.2) / 0.6 * math.pi * 3.0)
            
        c = P0 + u * v_dir
        ring = []
        for j in range(N_ring):
            ang = j * (2.0 * math.pi / N_ring)
            y = (w / 2.0) * math.cos(ang)
            if math.sin(ang) >= 0:
                z_off = h_top * math.sin(ang)
            else:
                z_off = h_bot * math.sin(ang)
            pt = c + y * v_side + z_off * v_up
            ring.append(bm.verts.new(pt))
        grid_rings.append(ring)
        
    for r in range(N_u):
        r1, r2 = grid_rings[r], grid_rings[r + 1]
        for j in range(N_ring):
            nj = (j + 1) % N_ring
            bm.faces.new([r1[j], r1[nj], r2[nj], r2[j]])
            
    bm.faces.new(grid_rings[0])
    bm.faces.new(list(reversed(grid_rings[-1])))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Wood_Grip_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Wooden_Grip", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_wood)
    return obj


# --------------------------------------------------------------------
# 7. RIVET PINS
# --------------------------------------------------------------------
def build_rivets():
    bm = bmesh.new()
    ang_rad = math.radians(9.0)
    P0 = Vector((0.144, 0.0, 0.030))
    v_dir = Vector((math.cos(ang_rad), 0.0, math.sin(ang_rad)))
    v_up = Vector((-math.sin(ang_rad), 0.0, math.cos(ang_rad)))
    
    def add_cylinder(center, radius, height, axis, segments=12):
        u_ax = axis.normalized()
        if abs(u_ax.x) < 0.9:
            v_p1 = u_ax.cross(Vector((1, 0, 0))).normalized()
        else:
            v_p1 = u_ax.cross(Vector((0, 1, 0))).normalized()
        v_p2 = u_ax.cross(v_p1).normalized()
        
        top_r = []
        bot_r = []
        for i in range(segments):
            a = i * (2.0 * math.pi / segments)
            off = radius * (math.cos(a) * v_p1 + math.sin(a) * v_p2)
            pt_top = center + (height / 2.0) * u_ax + off
            pt_bot = center - (height / 2.0) * u_ax + off
            top_r.append(bm.verts.new(pt_top))
            bot_r.append(bm.verts.new(pt_bot))
            
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new([top_r[i], top_r[ni], bot_r[ni], bot_r[i]])
        bm.faces.new(top_r)
        bm.faces.new(list(reversed(bot_r)))

    # Flange attachment rivets
    for y_off in [-0.010, 0.010]:
        pos = Vector((0.146, y_off, 0.030))
        add_cylinder(pos, radius=0.003, height=0.006, axis=Vector((1, 0, 0)))

    # Wood grip fastener rivets
    for u_p in [0.052, 0.145]:
        c = P0 + u_p * v_dir
        add_cylinder(c, radius=0.0025, height=0.022, axis=v_up)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Rivets_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Rivets", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_brass)
    return obj


# --------------------------------------------------------------------
# 8. ASSEMBLY AND SMOOTH SHADING
# --------------------------------------------------------------------
pan_obj = build_pan_body()
bracket_obj = build_bracket()
shank_obj = build_metal_shank()
wood_obj = build_wooden_grip()
rivets_obj = build_rivets()

parts = [pan_obj, bracket_obj, shank_obj, wood_obj, rivets_obj]

# Apply smooth shading to all component objects
bpy.ops.object.select_all(action='DESELECT')
for part in parts:
    part.select_set(True)

bpy.context.view_layer.objects.active = pan_obj
bpy.ops.object.shade_smooth()

# Join all components into single frying pan object
bpy.ops.object.join()

frying_pan = pan_obj
frying_pan.name = "Frying_Pan"
frying_pan.location = (0, 0, 0)