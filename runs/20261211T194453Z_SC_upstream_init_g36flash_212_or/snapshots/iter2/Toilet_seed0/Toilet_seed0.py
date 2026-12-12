import bpy
import bmesh
import math

# ==========================================
# 1. Clear Scene Data
# ==========================================
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    bpy.data.materials.remove(block)

# ==========================================
# 2. Material Definitions
# ==========================================
def create_material(name, color, roughness, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

porcelain_mat = create_material("Porcelain", (0.85, 0.85, 0.86, 1.0), roughness=0.08)
seat_mat = create_material("SeatPlastic", (0.88, 0.88, 0.89, 1.0), roughness=0.12)
chrome_mat = create_material("Chrome", (0.9, 0.9, 0.9, 1.0), roughness=0.1, metallic=1.0)

# ==========================================
# 3. Model Construction
# ==========================================

def create_toilet_body():
    """Generates the main pedestal, outer bowl shell, and interior basin."""
    mesh = bpy.data.meshes.new("ToiletBodyMesh")
    obj = bpy.data.objects.new("ToiletBody", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 32

    # Outer body loft profiles (Z heights)
    z_levels = [0.0, 0.03, 0.20, 0.40]
    rings = []

    for z in z_levels:
        ring = []
        if z == 0.0:
            rx, y_front, y_back = 0.14, 0.22, -0.28
        elif z == 0.03:
            rx, y_front, y_back = 0.145, 0.225, -0.285
        elif z == 0.20:
            rx, y_front, y_back = 0.138, 0.235, -0.28
        else: # 0.40 Rim height
            rx, y_front, y_back = 0.18, 0.27, -0.30

        for i in range(N):
            angle = 2 * math.pi * i / N
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            x = rx * sin_a
            if cos_a >= 0:
                y = 0.06 + (y_front - 0.06) * cos_a
            else:
                y = -0.10 + (-0.10 - y_back) * cos_a
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    # Face outer walls
    for r in range(len(rings) - 1):
        r1, r2 = rings[r], rings[r+1]
        for i in range(N):
            i_next = (i + 1) % N
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    # Base bottom surface
    bm.faces.new(rings[0])

    # Inner Basin Loops
    rim_inner = []
    basin_mid = []
    drain = []

    for i in range(N):
        angle = 2 * math.pi * i / N
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        if cos_a > -0.15:
            xr = 0.14 * sin_a
            yr = 0.07 + 0.17 * cos_a
        else:
            xr = 0.14 * sin_a
            yr = -0.08
        rim_inner.append(bm.verts.new((xr, yr, 0.40)))

        xm = 0.105 * sin_a
        ym = 0.06 + 0.12 * cos_a
        basin_mid.append(bm.verts.new((xm, ym, 0.22)))

        xd = 0.045 * sin_a
        yd = 0.02 + 0.045 * cos_a
        drain.append(bm.verts.new((xd, yd, 0.12)))

    # Connect outer rim top surface
    top_outer = rings[3]
    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([top_outer[i], top_outer[i_next], rim_inner[i_next], rim_inner[i]])

    # Inner basin walls
    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([rim_inner[i], rim_inner[i_next], basin_mid[i_next], basin_mid[i]])
        bm.faces.new([basin_mid[i], basin_mid[i_next], drain[i_next], drain[i]])

    # Bottom drain cap
    bm.faces.new(drain)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(porcelain_mat)
    for p in obj.data.polygons:
        p.use_smooth = True

    subsurf = obj.modifiers.new("Subsurf", 'SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj

def create_water_tank():
    """Generates the rear water cistern and top lid."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.19, 0.59))
    tank = bpy.context.active_object
    tank.name = "WaterTank"
    tank.scale = (0.38, 0.20, 0.38)
    bpy.ops.object.transform_apply(scale=True)

    bevel = tank.modifiers.new("Bevel", 'BEVEL')
    bevel.width = 0.03
    bevel.segments = 4

    subsurf = tank.modifiers.new("Subsurf", 'SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    tank.data.materials.append(porcelain_mat)
    for p in tank.data.polygons:
        p.use_smooth = True

    # Tank Lid
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.19, 0.795))
    lid = bpy.context.active_object
    lid.name = "TankLid"
    lid.scale = (0.40, 0.22, 0.035)
    bpy.ops.object.transform_apply(scale=True)

    bevel_lid = lid.modifiers.new("Bevel", 'BEVEL')
    bevel_lid.width = 0.012
    bevel_lid.segments = 3

    subsurf_lid = lid.modifiers.new("Subsurf", 'SUBSURF')
    subsurf_lid.levels = 2
    subsurf_lid.render_levels = 2

    lid.data.materials.append(porcelain_mat)
    for p in lid.data.polygons:
        p.use_smooth = True

    return tank, lid

def create_flush_handle():
    """Generates chrome flush handle on the side of the tank."""
    bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=0.012, location=(-0.195, -0.12, 0.72), rotation=(0, math.pi/2, 0))
    base = bpy.context.active_object
    base.name = "FlushHandleBase"
    base.data.materials.append(chrome_mat)
    for p in base.data.polygons:
        p.use_smooth = True

    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.07, location=(-0.21, -0.10, 0.70), rotation=(math.radians(30), math.radians(15), 0))
    lever = bpy.context.active_object
    lever.name = "FlushHandleLever"
    lever.data.materials.append(chrome_mat)
    for p in lever.data.polygons:
        p.use_smooth = True

    return base, lever

def create_seat_ring():
    """Creates the open toilet seat ring resting on the rim."""
    mesh = bpy.data.meshes.new("SeatRingMesh")
    obj = bpy.data.objects.new("SeatRing", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 32
    thickness = 0.018
    z_bot = 0.405
    z_top = z_bot + thickness

    o_top, o_bot, i_top, i_bot = [], [], [], []

    for i in range(N):
        angle = 2 * math.pi * i / N
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        xo = 0.175 * sin_a
        yo = 0.07 + 0.195 * cos_a

        xi = 0.115 * sin_a
        yi = 0.07 + 0.135 * cos_a

        o_top.append(bm.verts.new((xo, yo, z_top)))
        o_bot.append(bm.verts.new((xo, yo, z_bot)))
        i_top.append(bm.verts.new((xi, yi, z_top)))
        i_bot.append(bm.verts.new((xi, yi, z_bot)))

    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([o_top[i], o_top[i_next], i_top[i_next], i_top[i]])
        bm.faces.new([o_bot[i], i_bot[i], i_bot[i_next], o_bot[i_next]])
        bm.faces.new([o_bot[i], o_top[i], o_top[i_next], o_bot[i_next]])
        bm.faces.new([i_bot[i], i_bot[i_next], i_top[i_next], i_top[i]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new("Bevel", 'BEVEL')
    bevel.width = 0.005
    bevel.segments = 3

    subsurf = obj.modifiers.new("Subsurf", 'SUBSURF')
    subsurf.levels = 1

    obj.data.materials.append(seat_mat)
    for p in obj.data.polygons:
        p.use_smooth = True

    return obj

def create_seat_lid():
    """Creates the solid oval lid resting upright against the front of the tank."""
    mesh = bpy.data.meshes.new("SeatLidMesh")
    obj = bpy.data.objects.new("SeatLid", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 32
    thickness = 0.016

    top_verts, bot_verts = [], []

    for i in range(N):
        angle = 2 * math.pi * i / N
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        x = 0.175 * sin_a
        y = 0.195 + 0.195 * cos_a

        top_verts.append(bm.verts.new((x, y, thickness / 2)))
        bot_verts.append(bm.verts.new((x, y, -thickness / 2)))

    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([bot_verts[i], top_verts[i], top_verts[i_next], bot_verts[i_next]])

    bm.faces.new(top_verts)
    bm.faces.new(list(reversed(bot_verts)))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new("Bevel", 'BEVEL')
    bevel.width = 0.005
    bevel.segments = 3

    subsurf = obj.modifiers.new("Subsurf", 'SUBSURF')
    subsurf.levels = 1

    obj.data.materials.append(seat_mat)
    for p in obj.data.polygons:
        p.use_smooth = True

    # Position at rear hinge line and tilt back against water tank
    obj.location = (0, -0.075, 0.42)
    obj.rotation_euler = (math.radians(98), 0, 0)

    return obj

# Execute construction
body = create_toilet_body()
tank, tank_lid = create_water_tank()
handle_base, handle_lever = create_flush_handle()
seat_ring = create_seat_ring()
seat_lid = create_seat_lid()

bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
bpy.context.view_layer.objects.active = body