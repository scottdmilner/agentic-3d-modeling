import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear default scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def create_monitor_base():
    """Creates a wide rectangular dark base stand with chamfered top edges and rubber feet."""
    bm = bmesh.new()
    
    # Main base plate box
    w, d, h = 0.28, 0.20, 0.012
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w
        v.co.y = v.co.y * d + 0.02
        v.co.z = (v.co.z + 0.5) * h

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Inset top face to create a chamfered plateau
    top_faces = [f for f in bm.faces if f.normal.z > 0.9]
    if top_faces:
        res = bmesh.ops.inset_region(bm, faces=top_faces, thickness=0.012)
        plateau_faces = res['faces']
        plateau_verts = list({v for f in plateau_faces for v in f.verts})
        bmesh.ops.translate(bm, vec=Vector((0, 0, 0.003)), verts=plateau_verts)

        # Subtle inner recessed accent groove
        res2 = bmesh.ops.inset_region(bm, faces=plateau_faces, thickness=0.008)
        groove_faces = res2['faces']
        res_ext = bmesh.ops.extrude_face_region(bm, geom=groove_faces)
        ext_verts = [g for g in res_ext['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=Vector((0, 0, -0.0015)), verts=ext_verts)

    # 4 small rubber feet underneath
    feet_offsets = [(-0.11, -0.06), (0.11, -0.06), (-0.11, 0.10), (0.11, 0.10)]
    for fx, fy in feet_offsets:
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=12,
            radius1=0.008,
            radius2=0.008,
            depth=0.003,
            matrix=Matrix.Translation((fx, fy, -0.0015))
        )

    bm.normal_update()
    mesh = bpy.data.meshes.new("MonitorBase_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("MonitorBase", mesh)
    bpy.context.collection.objects.link(obj)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0015
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    return obj

def create_pedestal_column():
    """Creates a slim central pedestal arm connecting base to panel."""
    bm = bmesh.new()

    z_steps = 12
    z_min, z_max = 0.010, 0.230
    
    rings = []
    for i in range(z_steps + 1):
        t = i / z_steps
        z = z_min + t * (z_max - z_min)
        y = 0.035 + 0.030 * (t ** 1.3)
        w = 0.022 * (1.0 - 0.20 * t)
        d = 0.014 * (1.0 - 0.15 * t)
        
        v0 = bm.verts.new((-w, y - d, z))
        v1 = bm.verts.new((w, y - d, z))
        v2 = bm.verts.new((w, y + d, z))
        v3 = bm.verts.new((-w, y + d, z))
        rings.append([v0, v1, v2, v3])

    # Build quad walls connecting rings
    for i in range(z_steps):
        r1 = rings[i]
        r2 = rings[i+1]
        bm.faces.new([r1[0], r1[1], r2[1], r2[0]])
        bm.faces.new([r1[1], r1[2], r2[2], r2[1]])
        bm.faces.new([r1[2], r1[3], r2[3], r2[2]])
        bm.faces.new([r1[3], r1[0], r2[0], r2[3]])

    # Caps
    bm.faces.new([rings[0][0], rings[0][3], rings[0][2], rings[0][1]])
    bm.faces.new([rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]])

    # Cable guide pass-through clip on lower rear
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.009,
        radius2=0.009,
        depth=0.016,
        matrix=Matrix.Translation((0.0, 0.050, 0.100)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
    )

    bm.normal_update()
    mesh = bpy.data.meshes.new("PedestalColumn_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("PedestalColumn", mesh)
    bpy.context.collection.objects.link(obj)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0012
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    return obj

def create_mount_hinge():
    """Creates the pivot standard connecting neck to monitor back."""
    bm = bmesh.new()
    cx, cy, cz = 0.0, 0.065, 0.230

    # Hinge cylinder joint
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.012,
        radius2=0.012,
        depth=0.032,
        matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
    )

    # Attachment mount plate behind screen
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((cx, cy + 0.008, cz)) @ 
               Matrix.Scale(0.065, 4, (1,0,0)) @ 
               Matrix.Scale(0.006, 4, (0,1,0)) @ 
               Matrix.Scale(0.065, 4, (0,0,1))
    )

    bm.normal_update()
    mesh = bpy.data.meshes.new("MountHinge_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("MountHinge", mesh)
    bpy.context.collection.objects.link(obj)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0008
    bevel.segments = 2

    return obj

def create_monitor_panel():
    """Creates a thin rectangular screen enclosure with bezel, display surface, and back housing."""
    bm = bmesh.new()

    pw, ph, pd = 0.54, 0.33, 0.018
    py_center = 0.045
    pz_center = 0.260

    # Main panel rectangle enclosure
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= pw
        v.co.y = v.co.y * pd + py_center
        v.co.z = v.co.z * ph + pz_center

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    front_faces = [f for f in bm.faces if f.normal.y < -0.9]
    back_faces = [f for f in bm.faces if f.normal.y > 0.9]

    # --- FRONT DISPLAY & BEZEL ---
    if front_faces:
        res_bezel = bmesh.ops.inset_region(bm, faces=front_faces, thickness=0.014)
        screen_faces = res_bezel['faces']

        # Recess screen inside bezel
        res_ext = bmesh.ops.extrude_face_region(bm, geom=screen_faces)
        ext_verts = [g for g in res_ext['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=Vector((0, 0.003, 0)), verts=ext_verts)

        # Active display panel border
        ext_faces = [g for g in res_ext['geom'] if isinstance(g, bmesh.types.BMFace)]
        if ext_faces:
            bmesh.ops.inset_region(bm, faces=ext_faces, thickness=0.002)

    # --- BACK HOUSING & ACCENTS ---
    if back_faces:
        res_back = bmesh.ops.inset_region(bm, faces=back_faces, thickness=0.045)
        housing_faces = res_back['faces']
        
        # Electronics casing bump on back
        res_ext_back = bmesh.ops.extrude_face_region(bm, geom=housing_faces)
        ext_back_verts = [g for g in res_ext_back['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=Vector((0, 0.016, 0)), verts=ext_back_verts)
        
        ext_back_faces = [g for g in res_ext_back['geom'] if isinstance(g, bmesh.types.BMFace)]
        
        # VESA mount plate recess on back housing
        vesa_faces = [f for f in ext_back_faces if f.normal.y > 0.8]
        if vesa_faces:
            res_vesa = bmesh.ops.inset_region(bm, faces=vesa_faces, thickness=0.08)
            res_ext_vesa = bmesh.ops.extrude_face_region(bm, geom=res_vesa['faces'])
            v_verts = [g for g in res_ext_vesa['geom'] if isinstance(g, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, vec=Vector((0, -0.004, 0)), verts=v_verts)

    # Power status LED on bottom bezel
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=12,
        radius1=0.002,
        radius2=0.002,
        depth=0.004,
        matrix=Matrix.Translation((0.22, py_center - pd/2 - 0.001, pz_center - ph/2 + 0.007)) @ 
               Matrix.Rotation(math.pi / 2, 4, 'X')
    )

    # Brand logo badge on bottom chin
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0.0, py_center - pd/2 - 0.001, pz_center - ph/2 + 0.007)) @ 
               Matrix.Scale(0.024, 4, (1,0,0)) @ 
               Matrix.Scale(0.001, 4, (0,1,0)) @ 
               Matrix.Scale(0.004, 4, (0,0,1))
    )

    bm.normal_update()
    mesh = bpy.data.meshes.new("MonitorPanel_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("MonitorPanel", mesh)
    bpy.context.collection.objects.link(obj)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.001
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    return obj

# ---------------------------------------------------------
# Assembly & Scene Setup
# ---------------------------------------------------------

base_obj = create_monitor_base()
column_obj = create_pedestal_column()
hinge_obj = create_mount_hinge()
panel_obj = create_monitor_panel()

# Join all components into one unified single monitor object
bpy.ops.object.select_all(action='DESELECT')
for obj in [base_obj, column_obj, hinge_obj, panel_obj]:
    obj.select_set(True)

bpy.context.view_layer.objects.active = panel_obj
bpy.ops.object.join()

final_monitor = bpy.context.active_object
final_monitor.name = "Flat_Panel_Computer_Monitor"

# Apply smooth shading across geometry
final_monitor.data.shade_smooth()

# Orient in standard three-quarter perspective angle
final_monitor.rotation_euler = (math.radians(2.0), math.radians(0.0), math.radians(-28.0))
final_monitor.location = (0.0, 0.0, 0.0)
