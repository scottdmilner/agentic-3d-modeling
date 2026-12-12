import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
    for block in bpy.data.curves:
        bpy.data.curves.remove(block)

def create_materials():
    # Primary Uniform White-to-Pale-Gray Quartz Countertop Surface
    mat_quartz = bpy.data.materials.new(name="Mat_Quartz_White")
    mat_quartz.use_nodes = True
    nodes = mat_quartz.node_tree.nodes
    links = mat_quartz.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.92, 0.93, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.22
        
        # Micro surface detail for realistic light interaction
        noise = nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 60.0
        noise.inputs['Detail'].default_value = 3.0
        
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.01
        
        links.new(noise.outputs['Factor'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    # Dark Base Cabinet (recessed to cast deep structural shadows beneath slab overhangs)
    mat_cabinet = bpy.data.materials.new(name="Mat_Cabinet_Base")
    mat_cabinet.use_nodes = True
    bsdf_cab = mat_cabinet.node_tree.nodes.get("Principled BSDF")
    if bsdf_cab:
        bsdf_cab.inputs['Base Color'].default_value = (0.11, 0.12, 0.14, 1.0)
        bsdf_cab.inputs['Roughness'].default_value = 0.45

    # Stainless Steel (Sink & Faucet)
    mat_steel = bpy.data.materials.new(name="Mat_BrushedSteel")
    mat_steel.use_nodes = True
    bsdf_steel = mat_steel.node_tree.nodes.get("Principled BSDF")
    if bsdf_steel:
        bsdf_steel.inputs['Base Color'].default_value = (0.80, 0.81, 0.83, 1.0)
        bsdf_steel.inputs['Metallic'].default_value = 0.90
        bsdf_steel.inputs['Roughness'].default_value = 0.20

    # Black Ceramic Glass (Flush Cooktop)
    mat_glass = bpy.data.materials.new(name="Mat_BlackGlass")
    mat_glass.use_nodes = True
    bsdf_glass = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf_glass:
        bsdf_glass.inputs['Base Color'].default_value = (0.04, 0.04, 0.05, 1.0)
        bsdf_glass.inputs['Roughness'].default_value = 0.05
        bsdf_glass.inputs['Metallic'].default_value = 0.10

    # Accent Grey (Cooktop rings & trim details)
    mat_accent = bpy.data.materials.new(name="Mat_TrimAccent")
    mat_accent.use_nodes = True
    bsdf_acc = mat_accent.node_tree.nodes.get("Principled BSDF")
    if bsdf_acc:
        bsdf_acc.inputs['Base Color'].default_value = (0.58, 0.59, 0.62, 1.0)
        bsdf_acc.inputs['Roughness'].default_value = 0.30

    return {
        'quartz': mat_quartz,
        'cabinet': mat_cabinet,
        'steel': mat_steel,
        'glass': mat_glass,
        'accent': mat_accent
    }

def create_box(name, min_pt, max_pt, material=None, bevel_radius=0.0025):
    """Generates a rectangular slab block with precise 90-degree corners and clean edge beveling."""
    dx = max_pt[0] - min_pt[0]
    dy = max_pt[1] - min_pt[1]
    dz = max_pt[2] - min_pt[2]
    cx = (min_pt[0] + max_pt[0]) / 2.0
    cy = (min_pt[1] + max_pt[1]) / 2.0
    cz = (min_pt[2] + max_pt[2]) / 2.0

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (dx, dy, dz)
    bpy.ops.object.transform_apply(scale=True)

    if material:
        obj.data.materials.append(material)

    if bevel_radius > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_radius
        bev.segments = 3
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(30)

    return obj

def build_countertop_assembly():
    clear_scene()
    mats = create_materials()

    # ==========================================
    # 1. UNDER-COUNTER RECESSED BASE CABINETS
    # (Provides physical depth and overhang shadow gap)
    # ==========================================
    mat_cab = mats['cabinet']
    
    # Recessed Base Blocks (Z = 0.10 to 0.848)
    create_box("Cabinet_Base_Main", (-1.60, -0.30, 0.10), (1.50, 0.30, 0.848), material=mat_cab, bevel_radius=0.002)
    create_box("Cabinet_Base_South", (-1.40, -0.85, 0.10), (-0.70, -0.30, 0.848), material=mat_cab, bevel_radius=0.002)
    create_box("Cabinet_Base_North", (-0.15, 0.30, 0.10), (0.55, 1.60, 0.848), material=mat_cab, bevel_radius=0.002)
    
    # Deep Floor Toe-Kick Shadow Gaps (Z = 0.00 to 0.10)
    create_box("ToeKick_Main", (-1.52, -0.22, 0.00), (1.42, 0.22, 0.10), material=mat_cab, bevel_radius=0.0)
    create_box("ToeKick_South", (-1.32, -0.77, 0.00), (-0.78, -0.22, 0.10), material=mat_cab, bevel_radius=0.0)
    create_box("ToeKick_North", (-0.07, 0.22, 0.00), (0.47, 1.52, 0.10), material=mat_cab, bevel_radius=0.0)

    # ==========================================
    # 2. INTERSECTING RECTANGULAR SLAB LAYOUT
    # (Irregular Cross / T-and-L Modular Slabs)
    # Countertop Top Surface Z = 0.90m, Slab Thickness = 0.05m
    # Fine 2mm seam reveals between intersecting slab segments
    # ==========================================
    mat_q = mats['quartz']

    # Slab 1: Main West Run (Sink Segment)
    slab_sink = create_box("Slab_1_West_Sink", (-1.65, -0.35, 0.85), (-0.202, 0.35, 0.90), material=mat_q, bevel_radius=0.0025)

    # Sink Cutout in Slab 1
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.925, 0.0, 0.875))
    cutter = bpy.context.active_object
    cutter.scale = (0.70, 0.44, 0.15)
    bpy.ops.object.transform_apply(scale=True)
    
    mod_bool = slab_sink.modifiers.new(name="SinkCutout", type='BOOLEAN')
    mod_bool.object = cutter
    mod_bool.operation = 'DIFFERENCE'
    mod_bool.solver = 'EXACT'
    bpy.context.view_layer.objects.active = slab_sink
    bpy.ops.object.modifier_apply(modifier="SinkCutout")
    bpy.data.objects.remove(cutter, do_unlink=True)

    # Slab 2: South Cantilever Wing Extension
    create_box("Slab_2_South_Cantilever", (-1.45, -0.90, 0.85), (-0.65, -0.352, 0.90), material=mat_q, bevel_radius=0.0025)

    # Slab 3: Central Intersection Hub
    create_box("Slab_3_Center_Junction", (-0.198, -0.35, 0.85), (0.598, 0.35, 0.90), material=mat_q, bevel_radius=0.0025)

    # Slab 4: North Peninsula (Cooktop Segment)
    create_box("Slab_4_North_Peninsula", (-0.198, 0.352, 0.85), (0.598, 1.65, 0.90), material=mat_q, bevel_radius=0.0025)

    # Slab 5: East Countertop Extension
    create_box("Slab_5_East_Wing", (0.602, -0.35, 0.85), (1.55, 0.35, 0.90), material=mat_q, bevel_radius=0.0025)

    # Waterfall Vertical Side Panels (Dropping to floor level Z = 0.0)
    create_box("Waterfall_Panel_North", (-0.198, 1.652, 0.00), (0.598, 1.702, 0.90), material=mat_q, bevel_radius=0.0025)
    create_box("Waterfall_Panel_East", (1.552, -0.35, 0.00), (1.602, 0.35, 0.90), material=mat_q, bevel_radius=0.0025)
    create_box("Waterfall_Panel_South", (-1.45, -0.952, 0.00), (-0.65, -0.902, 0.90), material=mat_q, bevel_radius=0.0025)

    # ==========================================
    # 3. UNDERMOUNT DOUBLE SINK BASIN & FITTINGS
    # ==========================================
    mat_steel = mats['steel']
    
    # Outer Stainless Sink Vessel
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.925, 0.0, 0.75))
    sink_vessel = bpy.context.active_object
    sink_vessel.name = "Sink_Double_Basin"
    sink_vessel.scale = (0.67, 0.42, 0.20)
    bpy.ops.object.transform_apply(scale=True)
    sink_vessel.data.materials.append(mat_steel)

    # Cutout boxes for Left and Right basins
    for bx_center in [-1.09, -0.76]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx_center, 0.0, 0.755))
        c_box = bpy.context.active_object
        c_box.scale = (0.30, 0.38, 0.19)
        bpy.ops.object.transform_apply(scale=True)
        
        m_cut = sink_vessel.modifiers.new(name="BasinCut", type='BOOLEAN')
        m_cut.object = c_box
        m_cut.operation = 'DIFFERENCE'
        m_cut.solver = 'EXACT'
        bpy.context.view_layer.objects.active = sink_vessel
        bpy.ops.object.modifier_apply(modifier="BasinCut")
        bpy.data.objects.remove(c_box, do_unlink=True)

        # Drain strainers at basin floors
        bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.004, location=(bx_center, 0.0, 0.661))
        d_flange = bpy.context.active_object
        d_flange.name = "Drain_Strainer"
        d_flange.data.materials.append(mat_steel)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.01, location=(bx_center, 0.0, 0.658))
        d_hole = bpy.context.active_object
        d_hole.name = "Drain_Hole"
        d_hole.data.materials.append(mat_cab)

    # Internal Basin Bevel
    bev_s = sink_vessel.modifiers.new(name="Bevel", type='BEVEL')
    bev_s.width = 0.006
    bev_s.segments = 2

    # Modern Gooseneck Faucet Assembly (Continuous curve geometry connected to base)
    fx, fy, fz = -0.925, 0.27, 0.90

    # Faucet Base Ring (Mounted flush on countertop surface)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.026, depth=0.015, location=(fx, fy, fz + 0.0075))
    f_base = bpy.context.active_object
    f_base.name = "Faucet_Base"
    f_base.data.materials.append(mat_steel)

    # Continuous Curved Gooseneck Spout Pipe
    curve_data = bpy.data.curves.new(name="FaucetSpoutCurve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.012
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(3)  # Total 4 points for smooth S/arch neck

    p0 = spline.bezier_points[0]
    p0.co = (fx, fy, fz + 0.015)
    p0.handle_left = (fx, fy, fz)
    p0.handle_right = (fx, fy, fz + 0.15)

    p1 = spline.bezier_points[1]
    p1.co = (fx, fy, fz + 0.25)
    p1.handle_left = (fx, fy, fz + 0.20)
    p1.handle_right = (fx, fy, fz + 0.32)

    p2 = spline.bezier_points[2]
    p2.co = (fx, fy - 0.06, fz + 0.32)
    p2.handle_left = (fx, fy, fz + 0.32)
    p2.handle_right = (fx, fy - 0.12, fz + 0.32)

    p3 = spline.bezier_points[3]
    p3.co = (fx, fy - 0.12, fz + 0.20)
    p3.handle_left = (fx, fy - 0.12, fz + 0.25)
    p3.handle_right = (fx, fy - 0.12, fz + 0.18)

    faucet_spout = bpy.data.objects.new("Faucet_Spout", curve_data)
    bpy.context.collection.objects.link(faucet_spout)
    bpy.context.view_layer.objects.active = faucet_spout
    faucet_spout.select_set(True)
    bpy.ops.object.convert(target='MESH')
    faucet_spout.data.materials.append(mat_steel)

    # Downward Spout Nozzle / Aerator Tip (Attached to end of spout curve)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.013, depth=0.02, location=(fx, fy - 0.12, fz + 0.19))
    f_nozzle = bpy.context.active_object
    f_nozzle.name = "Faucet_Nozzle"
    f_nozzle.data.materials.append(mat_steel)

    # Faucet Side Lever Handle Base & Lever
    bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.02, location=(fx + 0.03, fy, fz + 0.06))
    l_base = bpy.context.active_object
    l_base.rotation_euler = (0, math.radians(90), 0)
    l_base.data.materials.append(mat_steel)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.08, location=(fx + 0.045, fy, fz + 0.09))
    lever = bpy.context.active_object
    lever.rotation_euler = (0, math.radians(25), 0)
    lever.data.materials.append(mat_steel)

    # ==========================================
    # 4. FLUSH INDUCTION COOKTOP ASSEMBLY
    # ==========================================
    mat_glass = mats['glass']
    mat_accent = mats['accent']

    cx, cy, cz = 0.20, 0.98, 0.903
    dx, dy, dz = 0.52, 0.72, 0.006

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
    glass = bpy.context.active_object
    glass.name = "Induction_Cooktop_Glass"
    glass.scale = (dx, dy, dz)
    bpy.ops.object.transform_apply(scale=True)
    glass.data.materials.append(mat_glass)

    bev_g = glass.modifiers.new(name="Bevel", type='BEVEL')
    bev_g.width = 0.0015
    bev_g.segments = 2

    # Burner Rings on Cooktop Surface
    rz = cz + (dz / 2.0) + 0.0005
    burners = [
        (cx - 0.13, cy - 0.18, 0.095),
        (cx + 0.13, cy - 0.18, 0.080),
        (cx - 0.13, cy + 0.18, 0.080),
        (cx + 0.13, cy + 0.18, 0.105),
    ]

    for bx, by, radius in burners:
        bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=0.0004, location=(bx, by, rz))
        ring = bpy.context.active_object
        ring.name = "Burner_Ring"
        ring.data.materials.append(mat_accent)

        bpy.ops.mesh.primitive_cylinder_add(radius=radius - 0.004, depth=0.0006, location=(bx, by, rz))
        inner_c = bpy.context.active_object

        mod_r = ring.modifiers.new(name="RingHole", type='BOOLEAN')
        mod_r.object = inner_c
        mod_r.operation = 'DIFFERENCE'
        mod_r.solver = 'EXACT'
        bpy.context.view_layer.objects.active = ring
        bpy.ops.object.modifier_apply(modifier="RingHole")
        bpy.data.objects.remove(inner_c, do_unlink=True)

        # Center indicator dot
        bpy.ops.mesh.primitive_cylinder_add(radius=0.007, depth=0.0005, location=(bx, by, rz))
        dot = bpy.context.active_object
        dot.data.materials.append(mat_accent)

    # Touch Control Panel Line
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy - 0.31, rz))
    ctl = bpy.context.active_object
    ctl.scale = (0.22, 0.018, 0.0004)
    bpy.ops.object.transform_apply(scale=True)
    ctl.data.materials.append(mat_accent)

    # ==========================================
    # 5. INTEGRATED SLAB DETAILS & RECESSED GROOVES
    # ==========================================
    # Milled Drainage Runnels on Slab 1 (Right of Sink)
    start_x, end_x = -0.50, -0.32
    num_grooves = 5
    y_spacing = 0.045
    
    for i in range(num_grooves):
        gy = (i - (num_grooves - 1) / 2.0) * y_spacing
        length = end_x - start_x
        gx = (start_x + end_x) / 2.0
        
        bpy.ops.mesh.primitive_cylinder_add(radius=0.005, depth=length, location=(gx, gy, 0.898))
        grv = bpy.context.active_object
        grv.rotation_euler = (0, math.radians(90), 0)
        grv.data.materials.append(mat_q)

    # Flush Pop-Up Outlet Tower Rim on East Wing Slab
    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.003, location=(1.10, 0.0, 0.9015))
    outlet_ring = bpy.context.active_object
    outlet_ring.name = "PopUp_Outlet_Rim"
    outlet_ring.data.materials.append(mat_steel)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.038, depth=0.0035, location=(1.10, 0.0, 0.9018))
    outlet_core = bpy.context.active_object
    outlet_core.name = "PopUp_Outlet_Core"
    outlet_core.data.materials.append(mat_accent)

build_countertop_assembly()
