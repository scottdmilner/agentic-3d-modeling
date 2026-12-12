import bpy
import bmesh
import math
from mathutils import Vector

# ==========================================
# 1. Clear Existing Scene Data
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
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.5
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.5
    return mat

porcelain_mat = create_material("Porcelain", (0.95, 0.95, 0.95, 1.0), roughness=0.06, metallic=0.0)
chrome_mat = create_material("Chrome", (0.90, 0.91, 0.92, 1.0), roughness=0.12, metallic=1.0)

# ==========================================
# 3. Geometric Component Builders
# ==========================================

def create_toilet_body():
    """Generates a skirted porcelain toilet base, outer bowl shell, and interior basin."""
    mesh = bpy.data.meshes.new("ToiletBodyMesh")
    obj = bpy.data.objects.new("ToiletBody", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 32

    # Smooth ring specifications: (z, Rx, Ry_front, Ry_back, Y_mid)
    ring_specs = [
        (0.00, 0.135, 0.170, 0.250, -0.05),
        (0.04, 0.140, 0.175, 0.255, -0.05),
        (0.20, 0.130, 0.170, 0.250, -0.05),
        (0.34, 0.170, 0.220, 0.280, -0.05),
        (0.40, 0.185, 0.240, 0.290, -0.05)
    ]

    rings_verts = []
    for (z, rx, ry_f, ry_b, cy) in ring_specs:
        ring = []
        for i in range(N):
            angle = 2 * math.pi * i / N
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)

            # Continuous smooth transition between front and back radii
            w = cos_a
            blend = 0.5 + 0.5 * math.tanh(3.0 * w)
            ry = ry_b + (ry_f - ry_b) * blend

            x = rx * sin_a
            y = cy + ry * cos_a
            ring.append(bm.verts.new((x, y, z)))
        rings_verts.append(ring)

    # Outer side walls
    for l in range(len(rings_verts) - 1):
        r1 = rings_verts[l]
        r2 = rings_verts[l+1]
        for i in range(N):
            inext = (i + 1) % N
            bm.faces.new([r1[i], r1[inext], r2[inext], r2[i]])

    # Floor base cap
    bm.faces.new(rings_verts[0])

    # Inner Basin Rings (N = 32 matching outer top rim)
    inner_rim = []
    basin_mid = []
    drain_ring = []
    drain_bot = []

    for i in range(N):
        angle = 2 * math.pi * i / N
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        # Top inner rim edge (Z = 0.40)
        x_rim = 0.135 * sin_a
        y_rim = 0.06 + 0.14 * cos_a
        inner_rim.append(bm.verts.new((x_rim, y_rim, 0.40)))

        # Mid basin contour (Z = 0.22)
        x_mid = 0.105 * sin_a
        y_mid = 0.05 + 0.11 * cos_a
        basin_mid.append(bm.verts.new((x_mid, y_mid, 0.22)))

        # Drain upper ring (Z = 0.12)
        x_dr = 0.050 * sin_a
        y_dr = -0.02 + 0.050 * cos_a
        drain_ring.append(bm.verts.new((x_dr, y_dr, 0.12)))

        # Drain bottom cap ring (Z = 0.06)
        x_db = 0.040 * sin_a
        y_db = -0.02 + 0.040 * cos_a
        drain_bot.append(bm.verts.new((x_db, y_db, 0.06)))

    # Connect inner basin walls
    for i in range(N):
        inext = (i + 1) % N
        bm.faces.new([inner_rim[i], inner_rim[inext], basin_mid[inext], basin_mid[i]])
        bm.faces.new([basin_mid[i], basin_mid[inext], drain_ring[inext], drain_ring[i]])
        bm.faces.new([drain_ring[i], drain_ring[inext], drain_bot[inext], drain_bot[i]])

    bm.faces.new(drain_bot)

    # Bridge outer top rim ring to inner rim ring (top surface of bowl and rear shelf)
    for i in range(N):
        inext = (i + 1) % N
        bm.faces.new([rings_verts[4][i], rings_verts[4][inext], inner_rim[inext], inner_rim[i]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(porcelain_mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj

def create_water_tank():
    """Builds the rectangular ceramic water tank and top lid."""
    # Main Cistern Body
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.24, 0.58))
    tank = bpy.context.active_object
    tank.name = "WaterTank"
    tank.scale = (0.38, 0.19, 0.36)
    bpy.ops.object.transform_apply(scale=True)

    bevel_tank = tank.modifiers.new(name="Bevel", type='BEVEL')
    bevel_tank.width = 0.03
    bevel_tank.segments = 3

    subsurf_tank = tank.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_tank.levels = 2
    subsurf_tank.render_levels = 2

    tank.data.materials.append(porcelain_mat)
    for poly in tank.data.polygons:
        poly.use_smooth = True

    # Tank Lid
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.24, 0.77))
    lid = bpy.context.active_object
    lid.name = "TankLid"
    lid.scale = (0.40, 0.21, 0.038)
    bpy.ops.object.transform_apply(scale=True)

    bevel_lid = lid.modifiers.new(name="Bevel", type='BEVEL')
    bevel_lid.width = 0.012
    bevel_lid.segments = 3

    subsurf_lid = lid.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_lid.levels = 2
    subsurf_lid.render_levels = 2

    lid.data.materials.append(porcelain_mat)
    for poly in lid.data.polygons:
        poly.use_smooth = True

    return tank, lid

def create_flush_handle():
    """Creates a chrome side flush lever mounted on the side of the tank."""
    # Mount Escutcheon
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.016, 
        depth=0.012, 
        location=(-0.19, -0.20, 0.70), 
        rotation=(0, -math.pi/2, 0)
    )
    escutcheon = bpy.context.active_object
    escutcheon.name = "FlushHandleBase"
    escutcheon.data.materials.append(chrome_mat)
    for poly in escutcheon.data.polygons:
        poly.use_smooth = True

    # Lever Handle
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.006, 
        depth=0.065, 
        location=(-0.198, -0.17, 0.69), 
        rotation=(math.radians(15), 0, 0)
    )
    lever = bpy.context.active_object
    lever.name = "FlushHandleLever"
    
    bevel = lever.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.002
    bevel.segments = 2
    
    lever.data.materials.append(chrome_mat)
    for poly in lever.data.polygons:
        poly.use_smooth = True

    return escutcheon, lever

def create_seat_ring():
    """Creates an open ergonomic toilet seat ring resting flat on the bowl rim."""
    mesh = bpy.data.meshes.new("SeatRingMesh")
    obj = bpy.data.objects.new("SeatRing", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 32
    thickness = 0.018
    z_top = 0.405 + thickness
    z_bot = 0.405

    outer_top, outer_bot = [], []
    inner_top, inner_bot = [], []

    for i in range(N):
        angle = 2 * math.pi * i / N
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        xo = 0.175 * sin_a
        yo = 0.04 + 0.205 * cos_a

        xi = 0.115 * sin_a
        yi = 0.04 + 0.145 * cos_a

        outer_top.append(bm.verts.new((xo, yo, z_top)))
        outer_bot.append(bm.verts.new((xo, yo, z_bot)))
        inner_top.append(bm.verts.new((xi, yi, z_top)))
        inner_bot.append(bm.verts.new((xi, yi, z_bot)))

    for i in range(N):
        inext = (i + 1) % N
        bm.faces.new([outer_top[i], outer_top[inext], inner_top[inext], inner_top[i]])
        bm.faces.new([outer_bot[i], inner_bot[i], inner_bot[inext], outer_bot[inext]])
        bm.faces.new([outer_bot[i], outer_top[i], outer_top[inext], outer_bot[inext]])
        bm.faces.new([inner_bot[i], inner_bot[inext], inner_top[inext], inner_top[i]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.005
    bevel.segments = 3

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    obj.data.materials.append(porcelain_mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True

    return obj

def create_seat_lid():
    """Creates a solid oval seat lid tilted upright back against the water tank."""
    mesh = bpy.data.meshes.new("SeatLidMesh")
    obj = bpy.data.objects.new("SeatLid", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 32
    thickness = 0.016

    # Lid constructed with hinge at local origin (0, 0, 0), extending forward along +Y
    top_verts = []
    bot_verts = []

    for i in range(N):
        angle = 2 * math.pi * i / N
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        # Oval centered at Y = 0.19 with radius 0.19 (spans Y in [0, 0.38])
        x = 0.18 * sin_a
        y = 0.19 + 0.19 * cos_a

        top_verts.append(bm.verts.new((x, y, thickness / 2)))
        bot_verts.append(bm.verts.new((x, y, -thickness / 2)))

    # Perimeter rim
    for i in range(N):
        inext = (i + 1) % N
        bm.faces.new([bot_verts[i], top_verts[i], top_verts[inext], bot_verts[inext]])

    # Top and bottom caps
    bm.faces.new(top_verts)
    bm.faces.new(list(reversed(bot_verts)))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.004
    bevel.segments = 3

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    obj.data.materials.append(porcelain_mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True

    # Position at hinge axis and rotate upright leaning back towards the tank (~98 deg)
    obj.location = (0, -0.09, 0.418)
    obj.rotation_euler = (math.radians(98), 0, 0)

    return obj

def create_hinge_hardware():
    """Generates metallic hinge brackets at the rear of the seat."""
    hinges = []
    for x_side in [-0.075, 0.075]:
        # Mount Base
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.014, 
            depth=0.012, 
            location=(x_side, -0.09, 0.406)
        )
        base = bpy.context.active_object
        base.name = f"HingeBase_{'L' if x_side < 0 else 'R'}"
        base.data.materials.append(chrome_mat)
        for p in base.data.polygons:
            p.use_smooth = True
        hinges.append(base)

        # Hinge Pin
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.008, 
            depth=0.022, 
            location=(x_side, -0.09, 0.416),
            rotation=(0, math.pi/2, 0)
        )
        pin = bpy.context.active_object
        pin.name = f"HingePin_{'L' if x_side < 0 else 'R'}"
        pin.data.materials.append(chrome_mat)
        for p in pin.data.polygons:
            p.use_smooth = True
        hinges.append(pin)

    return hinges

# ==========================================
# 4. Model Construction Execution
# ==========================================
body_obj = create_toilet_body()
tank_obj, lid_obj = create_water_tank()
escutcheon_obj, handle_obj = create_flush_handle()
seat_ring_obj = create_seat_ring()
seat_lid_obj = create_seat_lid()
hinge_objs = create_hinge_hardware()

# Leave assembly selected and active in scene
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj