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
    """Generates the floor pedestal, outer bowl, basin, and extended rear tank platform."""
    mesh = bpy.data.meshes.new("ToiletBodyMesh")
    obj = bpy.data.objects.new("ToiletBody", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 32

    # Outer shell Z profile steps
    z_levels = [0.0, 0.04, 0.18, 0.34, 0.40]
    
    # Contour specs per level: (y_front, y_rear, x_max, rear_power)
    params = [
        (0.24, -0.42, 0.170, 0.50), # z=0.00 Floor base footprint
        (0.25, -0.42, 0.175, 0.50), # z=0.04 Flared foot rim
        (0.21, -0.40, 0.150, 0.45), # z=0.18 Mid pedestal waist
        (0.25, -0.41, 0.205, 0.25), # z=0.34 Bowl upper flare / tank shelf lower
        (0.26, -0.41, 0.215, 0.25), # z=0.40 Top rim & full-support tank shelf top
    ]

    rings_verts = []
    for idx, z in enumerate(z_levels):
        yf, yr, xm, pwr = params[idx]
        ring = []
        for i in range(N):
            angle = 2 * math.pi * i / N
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)
            
            if cos_a >= 0:
                x = xm * sin_a
                y = 0.05 + (yf - 0.05) * cos_a
            else:
                t_x = abs(sin_a)
                t_y = abs(cos_a)
                sign_x = 1.0 if sin_a >= 0 else -1.0
                x = xm * sign_x * (t_x ** pwr)
                y = 0.05 + (yr - 0.05) * (t_y ** pwr)
            
            ring.append(bm.verts.new((x, y, z)))
        rings_verts.append(ring)

    # Outer side walls
    for l in range(len(rings_verts) - 1):
        r1 = rings_verts[l]
        r2 = rings_verts[l+1]
        for i in range(N):
            inext = (i + 1) % N
            bm.faces.new([r1[i], r1[inext], r2[inext], r2[i]])

    # Bottom floor face cap
    bm.faces.new(rings_verts[0])

    # Inner Basin Geometry
    N_basin = 32
    inner_rim = []
    basin_mid = []
    drain_ring = []

    for i in range(N_basin):
        angle = 2 * math.pi * i / N_basin
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        # Inner rim top edge
        x_rim = 0.142 * sin_a
        y_rim = 0.05 + 0.175 * cos_a
        inner_rim.append(bm.verts.new((x_rim, y_rim, 0.40)))

        # Basin interior contour
        x_mid = 0.110 * sin_a
        y_mid = 0.04 + 0.135 * cos_a
        basin_mid.append(bm.verts.new((x_mid, y_mid, 0.22)))

        # Drain hole opening
        x_dr = 0.048 * sin_a
        y_dr = -0.01 + 0.048 * cos_a
        drain_ring.append(bm.verts.new((x_dr, y_dr, 0.12)))

    # Connect basin inner walls
    for i in range(N_basin):
        inext = (i + 1) % N_basin
        bm.faces.new([inner_rim[i], inner_rim[inext], basin_mid[inext], basin_mid[i]])
        bm.faces.new([basin_mid[i], basin_mid[inext], drain_ring[inext], drain_ring[i]])

    # Bottom drain cap
    bm.faces.new(drain_ring)

    # Bridge outer top rim to inner rim (creating bowl rim & flat rear tank shelf)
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
    """Builds the rectangular water tank fully supported on the rear ceramic shelf."""
    # 1. Main Cistern Body (rests on shelf at Z=0.40, extends from Y=-0.38 to Y=-0.16)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.27, 0.58))
    tank = bpy.context.active_object
    tank.name = "WaterTank"
    tank.scale = (0.40, 0.22, 0.36)
    bpy.ops.object.transform_apply(scale=True)

    bevel_tank = tank.modifiers.new(name="Bevel", type='BEVEL')
    bevel_tank.width = 0.03
    bevel_tank.segments = 4

    subsurf_tank = tank.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_tank.levels = 2
    subsurf_tank.render_levels = 2

    tank.data.materials.append(porcelain_mat)
    for poly in tank.data.polygons:
        poly.use_smooth = True

    # 2. Tank Lid
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.27, 0.775))
    lid = bpy.context.active_object
    lid.name = "TankLid"
    lid.scale = (0.42, 0.24, 0.035)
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
    """Creates a chrome side flush lever mounted on the left side of the tank."""
    # Base Escutcheon
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.016, 
        depth=0.012, 
        location=(-0.202, -0.23, 0.68), 
        rotation=(0, math.pi/2, 0)
    )
    escutcheon = bpy.context.active_object
    escutcheon.name = "FlushHandleBase"
    escutcheon.data.materials.append(chrome_mat)
    for poly in escutcheon.data.polygons:
        poly.use_smooth = True

    # Lever Handle
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.006, 
        depth=0.075, 
        location=(-0.21, -0.20, 0.68), 
        rotation=(math.pi/2, 0, 0)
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
    """Creates an open ergonomic toilet seat ring resting on the rim."""
    mesh = bpy.data.meshes.new("SeatRingMesh")
    obj = bpy.data.objects.new("SeatRing", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 32
    z_top = 0.422
    z_bot = 0.404

    outer_top, outer_bot = [], []
    inner_top, inner_bot = [], []

    for i in range(N):
        angle = 2 * math.pi * i / N
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        xo = 0.175 * sin_a
        yo = 0.05 + 0.20 * cos_a

        xi = 0.120 * sin_a
        yi = 0.05 + 0.145 * cos_a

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
    bevel.width = 0.004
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
    length = 0.33  # Sized so open lid stays well below tank lid top

    top_verts = []
    bot_verts = []

    # Construct oval lid in local space with pivot point at rear hinge (Y=0, Z=0)
    for i in range(N):
        angle = 2 * math.pi * i / N
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        x = 0.18 * sin_a
        y = (length / 2.0) + (length / 2.0) * cos_a

        top_verts.append(bm.verts.new((x, y, thickness / 2)))
        bot_verts.append(bm.verts.new((x, y, -thickness / 2)))

    for i in range(N):
        inext = (i + 1) % N
        bm.faces.new([bot_verts[i], top_verts[i], top_verts[inext], bot_verts[inext]])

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

    # Position at hinge axis (Y=-0.12, Z=0.415) and tilt back 95 degrees
    # Upper tip reaches Z = 0.415 + 0.33 * sin(95 deg) = 0.744 (below tank lid at 0.793)
    obj.location = (0, -0.12, 0.415)
    obj.rotation_euler = (math.radians(95), 0, 0)

    return obj

def create_hinge_hardware():
    """Generates metallic hinge brackets at the rear of the seat."""
    hinges = []
    for x_side in [-0.08, 0.08]:
        # Mount Base
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.014, 
            depth=0.012, 
            location=(x_side, -0.12, 0.406)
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
            location=(x_side, -0.12, 0.416),
            rotation=(0, math.pi/2, 0)
        )
        pin = bpy.context.active_object
        pin.name = f"HingePin_{'L' if x_side < 0 else 'R'}"
        pin.data.materials.append(chrome_mat)
        for p in pin.data.polygons:
            p.use_smooth = True
        hinges.append(pin)

    return hinges

def create_floor_bolt_caps():
    """Adds small porcelain caps over floor mounting bolts."""
    caps = []
    for x_side in [-0.145, 0.145]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.012,
            depth=0.01,
            location=(x_side, -0.10, 0.025),
            rotation=(0, math.pi/2 if x_side > 0 else -math.pi/2, 0)
        )
        cap = bpy.context.active_object
        cap.name = f"BoltCap_{'L' if x_side < 0 else 'R'}"
        cap.data.materials.append(porcelain_mat)
        for p in cap.data.polygons:
            p.use_smooth = True
        caps.append(cap)
    return caps

# ==========================================
# 4. Model Construction Execution
# ==========================================
body_obj = create_toilet_body()
tank_obj, lid_obj = create_water_tank()
escutcheon_obj, handle_obj = create_flush_handle()
seat_ring_obj = create_seat_ring()
seat_lid_obj = create_seat_lid()
hinge_objs = create_hinge_hardware()
bolt_cap_objs = create_floor_bolt_caps()

# Deselect all and leave main body active in scene
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
