import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def reset_scene():
    """Clear default scene objects and reset cursor."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.curves):
        bpy.data.curves.remove(block)
    for block in list(bpy.data.materials):
        bpy.data.materials.remove(block)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_screw_head(bm, pos, radius=0.004, depth=0.003):
    """Adds a small bevelled mounting screw head to a bmesh."""
    m = Matrix.Translation(pos) @ Matrix.Rotation(math.pi/2, 4, 'X')
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=12,
        radius1=radius, radius2=radius, depth=depth, matrix=m
    )
    # Add cross slot on screw face
    slot_m1 = Matrix.Translation(pos + Vector((0, depth/2, 0)))
    res1 = bmesh.ops.create_cube(bm, size=1.0, matrix=slot_m1)
    bmesh.ops.scale(bm, vec=Vector((radius * 1.4, depth * 0.5, radius * 0.25)), verts=res1['verts'])
    
    slot_m2 = Matrix.Translation(pos + Vector((0, depth/2, 0))) @ Matrix.Rotation(math.pi/2, 4, 'Y')
    res2 = bmesh.ops.create_cube(bm, size=1.0, matrix=slot_m2)
    bmesh.ops.scale(bm, vec=Vector((radius * 1.4, depth * 0.5, radius * 0.25)), verts=res2['verts'])

def build_rack_backplate(width=0.76, height=0.16, depth=0.018):
    """Builds the main wall-mounted backplate panel with frame border and corner bolts."""
    bm = bmesh.new()
    
    # Base backplate panel
    res_base = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((width, depth, height)), verts=res_base['verts'])
    bmesh.ops.translate(bm, vec=Vector((0, depth/2, 0)), verts=res_base['verts'])
    
    # Raised outer frame border (4 border bars around edge)
    fw = 0.016  # frame border width
    fd = 0.006  # frame protrusion depth
    
    # Top border
    m_top = Matrix.Translation(Vector((0, depth + fd/2, height/2 - fw/2)))
    r_top = bmesh.ops.create_cube(bm, size=1.0, matrix=m_top)
    bmesh.ops.scale(bm, vec=Vector((width, fd, fw)), verts=r_top['verts'])
    
    # Bottom border
    m_bot = Matrix.Translation(Vector((0, depth + fd/2, -height/2 + fw/2)))
    r_bot = bmesh.ops.create_cube(bm, size=1.0, matrix=m_bot)
    bmesh.ops.scale(bm, vec=Vector((width, fd, fw)), verts=r_bot['verts'])
    
    # Left border
    m_left = Matrix.Translation(Vector((-width/2 + fw/2, depth + fd/2, 0)))
    r_left = bmesh.ops.create_cube(bm, size=1.0, matrix=m_left)
    bmesh.ops.scale(bm, vec=Vector((fw, fd, height - 2*fw)), verts=r_left['verts'])
    
    # Right border
    m_right = Matrix.Translation(Vector((width/2 - fw/2, depth + fd/2, 0)))
    r_right = bmesh.ops.create_cube(bm, size=1.0, matrix=m_right)
    bmesh.ops.scale(bm, vec=Vector((fw, fd, height - 2*fw)), verts=r_right['verts'])
    
    # Bevel sharp outer edges
    edges_to_bevel = [e for e in bm.edges if e.calc_face_angle() > 0.4]
    if edges_to_bevel:
        bmesh.ops.bevel(bm, geom=edges_to_bevel, offset=0.002, segments=2)
        
    # Mounting screws in 4 corners
    bx = width/2 - 0.032
    bz = height/2 - 0.032
    for sx in (-bx, bx):
        for sz in (-bz, bz):
            create_screw_head(bm, Vector((sx, depth + fd, sz)), radius=0.0045, depth=0.003)
            
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Rack_Backplate_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Rack_Backplate", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def build_hook(name, x_pos, backplate_y=0.024):
    """Builds a curved J-hook with mounting base plate."""
    bm = bmesh.new()
    
    # Mount base plate
    mw, mh, md = 0.022, 0.040, 0.006
    m_base = Matrix.Translation(Vector((x_pos, backplate_y + md/2, -0.01)))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m_base)
    bmesh.ops.scale(bm, vec=Vector((mw, md, mh)), verts=res['verts'])
    
    # Screw heads on mount plate
    create_screw_head(bm, Vector((x_pos, backplate_y + md, -0.01 + mh*0.3)), radius=0.0025, depth=0.002)
    create_screw_head(bm, Vector((x_pos, backplate_y + md, -0.01 - mh*0.3)), radius=0.0025, depth=0.002)
    
    # Curved J-hook stem constructed along parametric arc path
    r_stem = 0.0045
    num_pts = 18
    pts = []
    
    # Straight forward section then curve up
    cy = backplate_y + md + 0.015
    cz = -0.025
    arc_radius = 0.024
    
    for i in range(num_pts):
        t = i / (num_pts - 1)
        if t < 0.3:
            # Extension out from backplate
            fac = t / 0.3
            y = backplate_y + md + fac * 0.015
            z = -0.025 - fac * 0.018
        else:
            # Curved hook cradle (down and back up)
            t_arc = (t - 0.3) / 0.7
            angle = t_arc * math.radians(190)
            y = cy + arc_radius * math.sin(angle)
            z = (cz - 0.018) - arc_radius * math.cos(angle) + arc_radius
        pts.append(Vector((x_pos, y, z)))
        
    for i, pt in enumerate(pts):
        m_sph = Matrix.Translation(pt)
        bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=10, radius=r_stem, matrix=m_sph)
        if i < len(pts) - 1:
            p1 = pt
            p2 = pts[i+1]
            vec = p2 - p1
            length = vec.length
            if length > 1e-6:
                mid = (p1 + p2) * 0.5
                rot = Vector((0, 0, 1)).rotation_difference(vec.normalized()).to_matrix().to_4x4()
                mat = Matrix.Translation(mid) @ rot
                bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=r_stem, radius2=r_stem, depth=length, matrix=mat)
                
    # Decorative ball cap on hook tip
    tip_pt = pts[-1]
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=12, radius=r_stem * 1.3, matrix=Matrix.Translation(tip_pt))
    
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def build_handle_with_hole(bm, width=0.022, thick=0.014, length=0.15, hole_r=0.0065, hole_z=-0.022, num_pts=16):
    """Parametric construction of a handle featuring a clean integrated hanging hole."""
    inner_verts = []
    for i in range(num_pts):
        ang = 2 * math.pi * i / num_pts
        x = hole_r * math.cos(ang)
        z = hole_z + hole_r * math.sin(ang)
        inner_verts.append((x, z))
        
    outer_verts = []
    w_top = width
    w_bot = width * 0.8
    z_top = 0.0
    z_bot = -length
    
    for i in range(num_pts):
        ang = 2 * math.pi * i / num_pts
        if ang <= math.pi:
            x = (w_top / 2) * math.cos(ang)
            z = z_top + (w_top / 2) * math.sin(ang)
        else:
            t = (ang - math.pi) / math.pi
            if ang < 1.5 * math.pi:
                factor = (ang - math.pi) / (0.5 * math.pi)
                x = -(w_top / 2) * (1 - factor) - (w_bot / 2) * factor
            else:
                factor = (ang - 1.5 * math.pi) / (0.5 * math.pi)
                x = (w_bot / 2) * (1 - factor) + (w_top / 2) * factor
            z = z_top * (1 - t) + z_bot * t
        outer_verts.append((x, z))
        
    bm_v_in = [bm.verts.new((x, -thick/2, z)) for x, z in inner_verts]
    bm_v_out = [bm.verts.new((x, -thick/2, z)) for x, z in outer_verts]
    
    faces_2d = []
    for i in range(num_pts):
        i_next = (i + 1) % num_pts
        f = bm.faces.new((bm_v_out[i], bm_v_out[i_next], bm_v_in[i_next], bm_v_in[i]))
        faces_2d.append(f)
        
    res = bmesh.ops.extrude_face_region(bm, geom=faces_2d)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, thick, 0)), verts=extruded_verts)
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

def build_slotted_blade_mesh(bm, width=0.076, length=0.11, thick=0.0025, num_slots=3, slot_margin_x=0.010, angle_x=16):
    """Builds a slotted spatula blade head with clean vertical slot channels."""
    m_x = slot_margin_x
    inner_w = width - 2 * m_x
    w_slot = 0.009
    w_bar = (inner_w - num_slots * w_slot) / max(1, num_slots - 1)
    
    x_coords = [-width/2, -width/2 + m_x]
    curr_x = -width/2 + m_x
    for i in range(num_slots):
        curr_x += w_slot
        x_coords.append(curr_x)
        if i < num_slots - 1:
            curr_x += w_bar
            x_coords.append(curr_x)
    x_coords.append(width/2)
    
    z_coords = [0.0, -0.015, -length + 0.02, -length]
    
    faces_2d = []
    for iz in range(len(z_coords) - 1):
        for ix in range(len(x_coords) - 1):
            is_slot = (iz == 1) and (ix % 2 == 1)
            if not is_slot:
                v0 = bm.verts.new((x_coords[ix], 0.0, z_coords[iz]))
                v1 = bm.verts.new((x_coords[ix+1], 0.0, z_coords[iz]))
                v2 = bm.verts.new((x_coords[ix+1], 0.0, z_coords[iz+1]))
                v3 = bm.verts.new((x_coords[ix], 0.0, z_coords[iz+1]))
                f = bm.faces.new((v0, v1, v2, v3))
                faces_2d.append(f)
                
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    
    res = bmesh.ops.extrude_face_region(bm, geom=faces_2d)
    extr_v = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, thick, 0)), verts=extr_v)
    
    # Taper blade tip lip
    tip_verts = [v for v in bm.verts if v.co.z < -length + 0.005]
    if tip_verts:
        bmesh.ops.scale(bm, vec=Vector((1.0, 0.4, 1.0)), verts=tip_verts)
        
    rot = Matrix.Rotation(math.radians(angle_x), 4, 'X')
    bmesh.ops.transform(bm, matrix=rot, verts=bm.verts)

# --- Spatula 1: Classic Slotted Turner ---
def build_spatula_slotted_turner():
    bm = bmesh.new()
    build_handle_with_hole(bm, width=0.022, thick=0.014, length=0.15, hole_r=0.0065, hole_z=-0.022)
    
    # Neck shaft
    m_neck = Matrix.Translation(Vector((0, 0.008, -0.19)))
    res_n = bmesh.ops.create_cube(bm, size=1.0, matrix=m_neck)
    bmesh.ops.scale(bm, vec=Vector((0.012, 0.004, 0.08)), verts=res_n['verts'])
    
    # Slotted Head Blade
    bm_blade = bmesh.new()
    build_slotted_blade_mesh(bm_blade, width=0.076, length=0.11, thick=0.0025, num_slots=3, angle_x=16)
    bmesh.ops.translate(bm_blade, vec=Vector((0, 0.022, -0.230)))
    
    temp_mesh = bpy.data.meshes.new("temp1")
    bm_blade.to_mesh(temp_mesh)
    bm_blade.free()
    bm.from_mesh(temp_mesh)
    bpy.data.meshes.remove(temp_mesh)
    
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Spatula_Slotted_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new("Spatula_Classic_Slotted", mesh)

# --- Spatula 2: Flexible Silicone Scraping Spatula ---
def build_spatula_silicone():
    bm = bmesh.new()
    build_handle_with_hole(bm, width=0.020, thick=0.015, length=0.17, hole_r=0.006, hole_z=-0.022)
    
    # Ergonomic handle middle grip bump
    res_grip = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Vector((0, 0, -0.09))))
    bmesh.ops.scale(bm, vec=Vector((0.023, 0.017, 0.06)), verts=res_grip['verts'])
    
    # Asymmetric silicone head paddle
    w_top, w_bot = 0.058, 0.050
    length = 0.105
    thick = 0.007
    
    v_2d = [
        Vector((-w_top/2, 0, 0)),
        Vector((w_top/2, 0, 0)),
        Vector((w_bot/2, 0, -length + 0.015)),
        Vector((w_bot/2 - 0.005, 0, -length)),
        Vector((-w_bot/2 + 0.018, 0, -length)),
        Vector((-w_top/2, 0, -length + 0.035))
    ]
    
    bm_paddle = bmesh.new()
    v_front = [bm_paddle.verts.new(v + Vector((0, thick/2, 0))) for v in v_2d]
    v_back = [bm_paddle.verts.new(v + Vector((0, -thick/2, 0))) for v in v_2d]
    
    bm_paddle.faces.new(v_front)
    bm_paddle.faces.new(list(reversed(v_back)))
    
    n = len(v_2d)
    for i in range(n):
        i_next = (i + 1) % n
        bm_paddle.faces.new((v_front[i], v_front[i_next], v_back[i_next], v_back[i]))
        
    tip_verts = [v for v in bm_paddle.verts if v.co.z < -length + 0.015]
    if tip_verts:
        bmesh.ops.scale(bm_paddle, vec=Vector((1.0, 0.35, 1.0)), verts=tip_verts)
        
    bmesh.ops.translate(bm_paddle, vec=Vector((0, 0, -0.165)))
    
    temp_mesh = bpy.data.meshes.new("temp2")
    bm_paddle.to_mesh(temp_mesh)
    bm_paddle.free()
    bm.from_mesh(temp_mesh)
    bpy.data.meshes.remove(temp_mesh)
    
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Spatula_Silicone_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new("Spatula_Silicone_Scraper", mesh)

# --- Spatula 3: Wide Flexible Fish Turner ---
def build_spatula_fish_turner():
    bm = bmesh.new()
    build_handle_with_hole(bm, width=0.021, thick=0.013, length=0.14, hole_r=0.006, hole_z=-0.020)
    
    # Rivet details on wooden handle scales
    create_screw_head(bm, Vector((0, 0.007, -0.06)), radius=0.0028, depth=0.002)
    create_screw_head(bm, Vector((0, 0.007, -0.10)), radius=0.0028, depth=0.002)
    
    # Double wire neck offset
    res_n1 = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Vector((-0.006, 0.012, -0.170))))
    bmesh.ops.scale(bm, vec=Vector((0.0035, 0.0035, 0.07)), verts=res_n1['verts'])
    
    res_n2 = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Vector((0.006, 0.012, -0.170))))
    bmesh.ops.scale(bm, vec=Vector((0.0035, 0.0035, 0.07)), verts=res_n2['verts'])
    
    # Wide Fish Turner Blade
    bm_blade = bmesh.new()
    build_slotted_blade_mesh(bm_blade, width=0.088, length=0.130, thick=0.0018, num_slots=5, slot_margin_x=0.008, angle_x=22)
    bmesh.ops.translate(bm_blade, vec=Vector((0, 0.032, -0.205)))
    
    temp_mesh = bpy.data.meshes.new("temp3")
    bm_blade.to_mesh(temp_mesh)
    bm_blade.free()
    bm.from_mesh(temp_mesh)
    bpy.data.meshes.remove(temp_mesh)
    
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Spatula_Fish_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new("Spatula_Fish_Turner", mesh)

# --- Spatula 4: Heavy-Duty Chef Grill Turner ---
def build_spatula_chef_turner():
    bm = bmesh.new()
    build_handle_with_hole(bm, width=0.024, thick=0.016, length=0.155, hole_r=0.007, hole_z=-0.024)
    
    # Non-slip rubberized grip grooves
    for gz in (-0.065, -0.085, -0.105, -0.125):
        res_g = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Vector((0, 0, gz))))
        bmesh.ops.scale(bm, vec=Vector((0.025, 0.017, 0.005)), verts=res_g['verts'])
        
    # Stamped neck shaft
    res_n = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Vector((0, 0.012, -0.18))))
    bmesh.ops.scale(bm, vec=Vector((0.018, 0.004, 0.06)), verts=res_n['verts'])
    
    # Heavy rectangular Turner Blade
    bm_blade = bmesh.new()
    build_slotted_blade_mesh(bm_blade, width=0.082, length=0.120, thick=0.003, num_slots=3, slot_margin_x=0.012, angle_x=14)
    bmesh.ops.translate(bm_blade, vec=Vector((0, 0.022, -0.205)))
    
    temp_mesh = bpy.data.meshes.new("temp4")
    bm_blade.to_mesh(temp_mesh)
    bm_blade.free()
    bm.from_mesh(temp_mesh)
    bpy.data.meshes.remove(temp_mesh)
    
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Spatula_Chef_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new("Spatula_Chef_Grill_Turner", mesh)

# --- Main Scene Construction ---
def main():
    reset_scene()
    
    # 1. Build Wall-Mounted Rack Backplate Panel
    backplate_obj = build_rack_backplate(width=0.76, height=0.16, depth=0.018)
    
    # 2. Hook placement positions across X
    hook_x_positions = [-0.24, -0.08, 0.08, 0.24]
    
    spatula_builders = [
        (build_spatula_slotted_turner, Euler((math.radians(7), math.radians(1.5), math.radians(-2)))),
        (build_spatula_silicone,       Euler((math.radians(5), math.radians(-1.0), math.radians(3)))),
        (build_spatula_fish_turner,    Euler((math.radians(9), math.radians(-2.0), math.radians(-1)))),
        (build_spatula_chef_turner,    Euler((math.radians(6), math.radians(1.0), math.radians(2))))
    ]
    
    # Position of hook cradles for suspending spatulas by their handle hole
    cradle_y = 0.024 + 0.006 + 0.024
    cradle_z = -0.038
    
    rack_objects = [backplate_obj]
    
    for i, x_pos in enumerate(hook_x_positions):
        hook_obj = build_hook(f"Rack_Hook_{i+1}", x_pos, backplate_y=0.024)
        rack_objects.append(hook_obj)
        
        builder_fn, rest_rotation = spatula_builders[i]
        spatula_obj = builder_fn()
        
        # Suspend spatula naturally over the J-hook
        spatula_obj.location = Vector((x_pos, cradle_y, cradle_z + 0.022))
        spatula_obj.rotation_euler = rest_rotation
        
        bpy.context.collection.objects.link(spatula_obj)
        rack_objects.append(spatula_obj)
        
    # Join all separate objects into one clean, unified 3D rack assembly
    for obj in rack_objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = backplate_obj
    bpy.ops.object.join()
    
    final_assembly = bpy.context.active_object
    final_assembly.name = "Spatulas_Wall_Rack_Assembly"
    
    # Center assembly cleanly at scene origin
    final_assembly.location = Vector((0, 0, 0))

main()
