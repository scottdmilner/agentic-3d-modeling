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
    
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.curves:
        bpy.data.curves.remove(block)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_screw_head(bm, pos, radius=0.005, depth=0.003):
    """Adds a small bevelled screw head with a slot detail to a bmesh."""
    m = Matrix.Translation(pos) @ Matrix.Rotation(math.pi/2, 4, 'X')
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=12,
        diameter1=radius*2, diameter2=radius*2, depth=depth, matrix=m
    )
    # Bevel top rim
    top_verts = [v for v in res['verts'] if v.co.y > pos.y + depth*0.4]
    top_edges = [e for e in bm.edges if all(v in top_verts for v in e.verts)]
    if top_edges:
        bmesh.ops.bevel(bm, geom=top_edges, offset=radius*0.2, segments=2)

def build_rack_backplate(width=0.76, height=0.18, depth=0.02):
    """Builds the main wall-mounted backplate panel with border frame and corner bolts."""
    bm = bmesh.new()
    
    # Outer frame block
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    bmesh.ops.scale(bm, vec=Vector((width, depth, height)), verts=verts)
    bmesh.ops.translate(bm, vec=Vector((0, depth/2, 0)), verts=verts)
    
    # Identify front face (Y+)
    front_face = None
    for f in bm.faces:
        if f.normal.y > 0.9:
            front_face = f
            break
            
    if front_face:
        # Inset front face for dark border aesthetic
        bmesh.ops.inset_individual(bm, faces=[front_face], thickness=0.016, depth=-0.004)
        
    # Bevel sharp outer edges
    sharp_edges = [e for e in bm.edges if e.calc_face_angle() > 0.4]
    if sharp_edges:
        bmesh.ops.bevel(bm, geom=sharp_edges, offset=0.0025, segments=3)
        
    # Add 4 corner mounting screws
    bolt_x = width / 2 - 0.03
    bolt_z = height / 2 - 0.03
    for bx in (-bolt_x, bolt_x):
        for bz in (-bolt_z, bolt_z):
            create_screw_head(bm, Vector((bx, depth - 0.001, bz)))
            
    # Mark faces smooth
    for f in bm.faces:
        f.smooth = True
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Rack_Backplate_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Rack_Backplate", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def build_hook(name, x_pos, backplate_y=0.02):
    """Builds a single curved metal hook and its base mounting block."""
    # 1. Base mount block mesh
    bm = bmesh.new()
    bw, bh, bd = 0.022, 0.038, 0.006
    m_base = Matrix.Translation(Vector((x_pos, backplate_y + bd/2, -0.02)))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m_base)
    bmesh.ops.scale(bm, vec=Vector((bw, bd, bh)), verts=res['verts'])
    
    edges = [e for e in bm.edges if e.calc_face_angle() > 0.4]
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=0.0015, segments=2)
        
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    base_mesh = bpy.data.meshes.new(name + "_Base_Mesh")
    bm.to_mesh(base_mesh)
    bm.free()
    
    base_obj = bpy.data.objects.new(name + "_Base", base_mesh)
    bpy.context.collection.objects.link(base_obj)

    # 2. Smooth curved J-hook curve
    curve_data = bpy.data.curves.new(name=name + "_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0042
    curve_data.bevel_resolution = 6
    
    spline = curve_data.splines.new('BEZIER')
    pts_coords = [
        (x_pos, backplate_y + bd, -0.022),
        (x_pos, backplate_y + 0.035, -0.035),
        (x_pos, backplate_y + 0.054, -0.062),  # Cradle bottom
        (x_pos, backplate_y + 0.048, -0.040)   # Upward tip
    ]
    
    spline.bezier_points.add(len(pts_coords) - 1)
    
    handles_l = [
        (x_pos, backplate_y + bd, -0.015),
        (x_pos, backplate_y + 0.020, -0.028),
        (x_pos, backplate_y + 0.052, -0.062),
        (x_pos, backplate_y + 0.054, -0.050)
    ]
    handles_r = [
        (x_pos, backplate_y + 0.018, -0.028),
        (x_pos, backplate_y + 0.048, -0.042),
        (x_pos, backplate_y + 0.054, -0.055),
        (x_pos, backplate_y + 0.042, -0.032)
    ]
    
    for i, bp in enumerate(spline.bezier_points):
        bp.co = pts_coords[i]
        bp.handle_left = handles_l[i]
        bp.handle_right = handles_r[i]
        
    curve_obj = bpy.data.objects.new(name + "_Stem", curve_data)
    bpy.context.collection.objects.link(curve_obj)
    
    # Convert curve to mesh via evaluated depsgraph (Blender 5.0 standard)
    dg = bpy.context.evaluated_depsgraph_get()
    hook_mesh = bpy.data.meshes.new_from_object(curve_obj.evaluated_get(dg))
    hook_mesh_obj = bpy.data.objects.new(name, hook_mesh)
    bpy.context.collection.objects.link(hook_mesh_obj)
    
    # Remove temporary curve object
    bpy.data.objects.remove(curve_obj, do_unlink=True)
    
    # Join base mount into hook_mesh_obj
    base_obj.select_set(True)
    hook_mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = hook_mesh_obj
    bpy.ops.object.join()
    
    return hook_mesh_obj

def build_handle_with_hole(bm, width=0.022, thick=0.014, length=0.16, hole_r=0.0065, hole_z=-0.025, num_pts=12):
    """Parametric construction of a handle with an integrated hanging hole (manifold)."""
    # Create 2D profile vertices in X-Z plane
    # 1. Inner circle loop
    inner_verts = []
    for i in range(num_pts):
        ang = 2 * math.pi * i / num_pts
        x = hole_r * math.cos(ang)
        z = hole_z + hole_r * math.sin(ang)
        inner_verts.append((x, z))
        
    # 2. Outer handle contour loop
    outer_verts = []
    w_top = width
    w_bot = width * 0.75
    z_top = 0.0
    z_bot = -length
    
    for i in range(num_pts):
        ang = 2 * math.pi * i / num_pts
        if ang <= math.pi:  # Top semicircle
            x = (w_top / 2) * math.cos(ang)
            z = z_top + (w_top / 2) * math.sin(ang)
        else:  # Tapered lower body
            t = (ang - math.pi) / math.pi
            x = -(w_top / 2) * (1 - t) - (w_bot / 2) * t if ang < 1.5 * math.pi else (w_bot / 2) * (t) + (w_top / 2) * (1 - t)
            z = z_top * (1 - t) + z_bot * t
        outer_verts.append((x, z))
        
    # Build 2D quad ring between outer and inner loops
    bm_v_in = [bm.verts.new((x, -thick/2, z)) for x, z in inner_verts]
    bm_v_out = [bm.verts.new((x, -thick/2, z)) for x, z in outer_verts]
    
    faces_2d = []
    for i in range(num_pts):
        i_next = (i + 1) % num_pts
        f = bm.faces.new((bm_v_out[i], bm_v_out[i_next], bm_v_in[i_next], bm_v_in[i]))
        faces_2d.append(f)
        
    # Solidify by extruding along Y axis
    res = bmesh.ops.extrude_face_region(bm, faces=faces_2d)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, thick, 0)), verts=extruded_verts)
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

def build_slotted_blade_mesh(bm, width=0.076, length=0.11, thick=0.0025, num_slots=3, slot_margin_x=0.009, angle_x=18):
    """Builds a slotted spatula blade head cleanly without booleans using grid face extrusion."""
    # Compute X subdivisions
    m_x = slot_margin_x
    inner_w = width - 2 * m_x
    w_slot = 0.010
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
    
    # Compute Z subdivisions (local blade coordinates)
    z_coords = [0.0, -0.015, -length + 0.02, -length]
    
    # Create quad faces for solid grid regions (skipping slots)
    faces_2d = []
    for iz in range(len(z_coords) - 1):
        for ix in range(len(x_coords) - 1):
            # Slots are located in row iz=1 at odd column indices ix=1, 3, 5...
            is_slot = (iz == 1) and (ix % 2 == 1)
            if not is_slot:
                v0 = bm.verts.new((x_coords[ix], 0.0, z_coords[iz]))
                v1 = bm.verts.new((x_coords[ix+1], 0.0, z_coords[iz]))
                v2 = bm.verts.new((x_coords[ix+1], 0.0, z_coords[iz+1]))
                v3 = bm.verts.new((x_coords[ix], 0.0, z_coords[iz+1]))
                f = bm.faces.new((v0, v1, v2, v3))
                faces_2d.append(f)
                
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    
    # Extrude thin blade thickness
    res = bmesh.ops.extrude_face_region(bm, faces=faces_2d)
    extr_v = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, thick, 0)), verts=extr_v)
    
    # Taper front scraping edge thin
    tip_verts = [v for v in bm.verts if v.co.z < -length + 0.005]
    bmesh.ops.scale(bm, vec=Vector((1.0, 0.4, 1.0)), verts=tip_verts)
    
    # Rotate blade forward by angle_x
    rot = Matrix.Rotation(math.radians(angle_x), 4, 'X')
    bmesh.ops.transform(bm, matrix=rot)

# --- Spatula 1: Classic Slotted Turner ---
def build_spatula_slotted_turner():
    bm = bmesh.new()
    
    # 1. Handle
    build_handle_with_hole(bm, width=0.022, thick=0.014, length=0.15, hole_r=0.0065, hole_z=-0.025)
    
    # 2. Metal Neck
    m_neck = Matrix.Translation(Vector((0, 0, -0.15)))
    res_n = bmesh.ops.create_cube(bm, size=1.0, matrix=m_neck)
    bmesh.ops.scale(bm, vec=Vector((0.012, 0.004, 0.09)), verts=res_n['verts'])
    bmesh.ops.translate(bm, vec=Vector((0, 0.008, -0.045)), verts=res_n['verts'])
    
    # 3. Slotted Head
    bm_blade = bmesh.new()
    build_slotted_blade_mesh(bm_blade, width=0.076, length=0.11, thick=0.0025, num_slots=3, angle_x=16)
    # Translate blade to end of neck
    bmesh.ops.translate(bm_blade, vec=Vector((0, 0.022, -0.235)))
    
    # Merge blade into main bmesh
    bm.from_mesh(bm_blade.to_mesh(bpy.data.meshes.new("temp")))
    bm_blade.free()
    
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
    
    # 1. Soft Ergonomic Handle with Hole
    build_handle_with_hole(bm, width=0.020, thick=0.015, length=0.17, hole_r=0.006, hole_z=-0.022)
    
    # 2. Smooth Silicone Paddle (Asymmetric scraper blade)
    w_top, w_bot = 0.058, 0.052
    length = 0.105
    thick = 0.007
    
    # Build 2D asymmetric profile
    v_2d = [
        Vector((-w_top/2, 0, 0)),
        Vector((w_top/2, 0, 0)),
        Vector((w_bot/2, 0, -length + 0.015)),
        Vector((w_bot/2 - 0.005, 0, -length)),
        Vector((-w_bot/2 + 0.02, 0, -length)),  # Curved scraper corner
        Vector((-w_top/2, 0, -length + 0.035))
    ]
    
    bm_paddle = bmesh.new()
    # Create front & back faces for paddle
    v_front = [bm_paddle.verts.new(v + Vector((0, thick/2, 0))) for v in v_2d]
    v_back = [bm_paddle.verts.new(v + Vector((0, -thick/2, 0))) for v in v_2d]
    
    f_front = bm_paddle.faces.new(v_front)
    f_back = bm_paddle.faces.new(reversed(v_back))
    
    # Side bridge faces
    n = len(v_2d)
    for i in range(n):
        i_next = (i + 1) % n
        bm_paddle.faces.new((v_front[i], v_front[i_next], v_back[i_next], v_back[i]))
        
    # Taper blade tip thin
    tip_verts = [v for v in bm_paddle.verts if v.co.z < -length + 0.015]
    bmesh.ops.scale(bm_paddle, vec=Vector((1.0, 0.35, 1.0)), verts=tip_verts)
    
    # Position paddle at bottom of handle
    bmesh.ops.translate(bm_paddle, vec=Vector((0, 0, -0.165)))
    
    bm.from_mesh(bm_paddle.to_mesh(bpy.data.meshes.new("temp2")))
    bm_paddle.free()
    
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
    
    # 1. Handle scales with tang & rivets
    build_handle_with_hole(bm, width=0.021, thick=0.013, length=0.14, hole_r=0.006, hole_z=-0.020)
    
    # Rivet heads (brass caps)
    create_screw_head(bm, Vector((0, 0.007, -0.06)), radius=0.003, depth=0.002)
    create_screw_head(bm, Vector((0, 0.007, -0.10)), radius=0.003, depth=0.002)
    
    # 2. Offset cranked neck
    p1 = Vector((0, 0, -0.14))
    p2 = Vector((0, 0.028, -0.17))
    p3 = Vector((0, 0.032, -0.21))
    
    res_n1 = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((p1 + p2)*0.5))
    bmesh.ops.scale(bm, vec=Vector((0.014, 0.003, 0.045)), verts=res_n1['verts'])
    
    # 3. Wide trapezoidal blade with 5 narrow slots
    bm_blade = bmesh.new()
    build_slotted_blade_mesh(bm_blade, width=0.088, length=0.135, thick=0.0018, num_slots=5, slot_margin_x=0.008, angle_x=22)
    bmesh.ops.translate(bm_blade, vec=Vector((0, 0.035, -0.21)))
    
    bm.from_mesh(bm_blade.to_mesh(bpy.data.meshes.new("temp3")))
    bm_blade.free()
    
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Spatula_Fish_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new("Spatula_Fish_Turner", mesh)

# --- Spatula 4: Heavy-Duty Chef / Perforated Turner ---
def build_spatula_chef_turner():
    bm = bmesh.new()
    
    # 1. Heavy Grip Handle
    build_handle_with_hole(bm, width=0.024, thick=0.016, length=0.155, hole_r=0.007, hole_z=-0.024)
    
    # Rubberized grip inset grooves
    for gz in (-0.06, -0.08, -0.10, -0.12):
        res_g = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Vector((0, 0, gz))))
        bmesh.ops.scale(bm, vec=Vector((0.025, 0.017, 0.006)), verts=res_g['verts'])
        
    # 2. Solid thick neck
    res_n = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Vector((0, 0.012, -0.18))))
    bmesh.ops.scale(bm, vec=Vector((0.018, 0.004, 0.06)), verts=res_n['verts'])
    
    # 3. Perforated Blade Head with bottle opener cutout detail
    bm_blade = bmesh.new()
    build_slotted_blade_mesh(bm_blade, width=0.082, length=0.12, thick=0.003, num_slots=3, slot_margin_x=0.012, angle_x=14)
    
    # Add bottle opener notch cut into top side wing
    res_notch = bmesh.ops.create_cube(bm_blade, size=1.0, matrix=Matrix.Translation(Vector((0.038, 0.001, -0.018))))
    bmesh.ops.scale(bm_blade, vec=Vector((0.012, 0.005, 0.015)), verts=res_notch['verts'])
    
    bmesh.ops.translate(bm_blade, vec=Vector((0, 0.022, -0.205)))
    
    bm.from_mesh(bm_blade.to_mesh(bpy.data.meshes.new("temp4")))
    bm_blade.free()
    
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Spatula_Chef_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new("Spatula_Chef_Grill_Turner", mesh)

# --- Assembly Function ---
def main():
    reset_scene()
    
    # 1. Build Wall Backplate Panel
    backplate_obj = build_rack_backplate(width=0.78, height=0.19, depth=0.02)
    
    # 2. Build 4 Hooks & Hang Spatulas
    hook_x_positions = [-0.24, -0.08, 0.08, 0.24]
    
    spatula_builders = [
        (build_spatula_slotted_turner, Euler((math.radians(7), math.radians(1.5), math.radians(-2)))),
        (build_spatula_silicone,       Euler((math.radians(5), math.radians(-1.0), math.radians(3)))),
        (build_spatula_fish_turner,    Euler((math.radians(9), math.radians(-2.0), math.radians(-1)))),
        (build_spatula_chef_turner,    Euler((math.radians(6), math.radians(1.0), math.radians(2))))
    ]
    
    # Cradle contact position on hooks
    cradle_y = 0.02 + 0.054  # Backplate Y + hook offset
    cradle_z = -0.062
    
    rack_objects = [backplate_obj]
    
    for i, x_pos in enumerate(hook_x_positions):
        # Create hook
        hook_obj = build_hook(f"Rack_Hook_{i+1}", x_pos, backplate_y=0.02)
        rack_objects.append(hook_obj)
        
        # Instantiate spatula
        builder_fn, rest_rotation = spatula_builders[i]
        spatula_obj = builder_fn()
        
        # Position spatula hole at hook cradle point
        spatula_obj.location = Vector((x_pos, cradle_y, cradle_z))
        spatula_obj.rotation_euler = rest_rotation
        
        # Add slight natural depth translation to prevent clipping
        spatula_obj.location.y += 0.003
        
        bpy.context.collection.objects.link(spatula_obj)
        rack_objects.append(spatula_obj)
        
    # Join all elements into one cohesive master model at origin
    for obj in rack_objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = backplate_obj
    bpy.ops.object.join()
    
    final_rack = bpy.context.active_object
    final_rack.name = "Spatula_Wall_Rack_Assembly"
    
    # Center assembly origin to bounds
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')

main()
