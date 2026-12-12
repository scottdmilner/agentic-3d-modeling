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

porcelain_mat = create_material("Porcelain", (0.95, 0.95, 0.95, 1.0), roughness=0.05, metallic=0.0)
chrome_mat = create_material("Chrome", (0.90, 0.91, 0.92, 1.0), roughness=0.10, metallic=1.0)

# ==========================================
# 3. Geometric Component Builders
# ==========================================

def create_toilet_body():
    """Generates the main floor pedestal, outer bowl, basin, and rear tank shelf."""
    mesh = bpy.data.meshes.new("ToiletBodyMesh")
    obj = bpy.data.objects.new("ToiletBody", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 16

    # Z profiles for outer shell
    z_levels = [0.0, 0.03, 0.18, 0.33, 0.40]
    rings_verts = []

    for z in z_levels:
        if z == 0.0:
            rx_f, ry_f, cy_f = 0.135, 0.20, 0.04
            rx_b, ry_b, cy_b = 0.135, 0.28, -0.04
        elif z == 0.03:
            rx_f, ry_f, cy_f = 0.140, 0.205, 0.04
            rx_b, ry_b, cy_b = 0.140, 0.285, -0.04
        elif z == 0.18:
            rx_f, ry_f, cy_f = 0.118, 0.18, 0.05
            rx_b, ry_b, cy_b = 0.122, 0.27, -0.04
        elif z == 0.33:
            rx_f, ry_f, cy_f = 0.168, 0.22, 0.04
            rx_b, ry_b, cy_b = 0.178, 0.29, -0.05
        else: # 0.40 Rim & Shelf Top
            rx_f, ry_f, cy_f = 0.185, 0.23, 0.03
            rx_b, ry_b, cy_b = 0.188, 0.31, -0.06

        ring = []
        for i in range(N):
            angle = 2 * math.pi * i / N
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)

            if cos_a >= 0:
                x = rx_f * sin_a
                y = cy_f + ry_f * cos_a
            else:
                x = rx_b * sin_a
                y = cy_b + ry_b * cos_a
                if cos_a < -0.7:
                    y = cy_b - ry_b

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

    # Inner Basin Construction
    N_basin = 16
    inner_rim = []
    basin_mid = []
    drain_ring = []
    drain_bot = []

    for i in range(N_basin):
        angle = 2 * math.pi * i / N_basin
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        # Top inner rim edge
        x_rim = 0.145 * sin_a
        y_rim = 0.06 + 0.18 * cos_a
        inner_rim.append(bm.verts.new((x_rim, y_rim, 0.40)))

        # Mid basin contour
        x_mid = 0.11 * sin_a
        y_mid = 0.05 + 0.14 * cos_a
        basin_mid.append(bm.verts.new((x_mid, y_mid, 0.22)))

        # Drain upper ring
        x_dr = 0.045 * sin_a
        y_dr = -0.02 + 0.045 * cos_a
        drain_ring.append(bm.verts.new((x_dr, y_dr, 0.14)))

        # Drain bottom cap ring
        x_db = 0.038 * sin_a
        y_db = -0.02 + 0.038 * cos_a
        drain_bot.append(bm.verts.new((x_db, y_db, 0.08)))

    # Connect basin walls
    for i in range(N_basin):
        inext = (i + 1) % N_basin
        bm.faces.new([inner_rim[i], inner_rim[inext], basin_mid[inext], basin_mid[i]])
        bm.faces.new([basin_mid[i], basin_mid[inext], drain_ring[inext], drain_ring[i]])
        bm.faces.new([drain_ring[i], drain_ring[inext], drain_bot[inext], drain_bot[i]])

    bm.faces.new(drain_bot)

    # Bridge outer top rim to inner rim (creating bowl rim & rear shelf surface)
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
    """Builds the rectangular water tank and top lid."""
    # 1. Main Cistern Body
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.25, 0.58))
    tank = bpy.context.active_object
    tank.name = "WaterTank"
    tank.scale = (0.38, 0.19, 0.36)
    bpy.ops.object.transform_apply(scale=True)

    bevel_tank = tank.modifiers.new(name="Bevel", type='BEVEL')
    bevel_tank.width = 0.04
    bevel_tank.segments = 4

    subsurf_tank = tank.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_tank.levels = 2
    subsurf_tank.render_levels = 2

    tank.data.materials.append(porcelain_mat)
    for poly in tank.data.polygons:
        poly.use_smooth = True

    # 2. Tank Lid
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.25, 0.77))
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
    """Creates a realistic chrome side flush lever mounted on the upper side of the tank."""
    mesh = bpy.data.meshes.new("FlushHandleMesh")
    obj = bpy.data.objects.new("FlushHandle", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Base Escutcheon (cylindrical chrome plate on left wall of tank)
    n_seg = 16
    r_base = 0.018
    
    ring_base1, ring_base2 = [], []
    for i in range(n_seg):
        a = 2 * math.pi * i / n_seg
        y = -0.19 + r_base * math.cos(a)
        z = 0.70 + r_base * math.sin(a)
        ring_base1.append(bm.verts.new((-0.190, y, z)))
        ring_base2.append(bm.verts.new((-0.198, y, z)))

    for i in range(n_seg):
        inext = (i + 1) % n_seg
        bm.faces.new([ring_base1[i], ring_base1[inext], ring_base2[inext], ring_base2[i]])
    bm.faces.new(list(reversed(ring_base1)))

    # Stem connecting base to handle lever
    r_stem = 0.007
    stem1, stem2 = [], []
    for i in range(n_seg):
        a = 2 * math.pi * i / n_seg
        y = -0.19 + r_stem * math.cos(a)
        z = 0.70 + r_stem * math.sin(a)
        stem1.append(bm.verts.new((-0.198, y, z)))
        stem2.append(bm.verts.new((-0.215, y, z)))

    for i in range(n_seg):
        inext = (i + 1) % n_seg
        bm.faces.new([stem1[i], stem1[inext], stem2[inext], stem2[i]])
    bm.faces.new(ring_base2)

    # Lever Arm (ergonomic paddle handle extending forward along +Y and dropping slightly)
    stations = [
        (-0.215, -0.190, 0.700, 0.007, 0.010),
        (-0.217, -0.160, 0.697, 0.005, 0.012),
        (-0.218, -0.130, 0.690, 0.004, 0.010),
        (-0.217, -0.115, 0.683, 0.003, 0.006),
    ]

    station_rings = []
    for x_c, y_c, z_c, th_x, w_z in stations:
        v1 = bm.verts.new((x_c - th_x, y_c, z_c + w_z))
        v2 = bm.verts.new((x_c + th_x, y_c, z_c + w_z))
        v3 = bm.verts.new((x_c + th_x, y_c, z_c - w_z))
        v4 = bm.verts.new((x_c - th_x, y_c, z_c - w_z))
        station_rings.append([v1, v2, v3, v4])

    for s in range(len(station_rings) - 1):
        r1 = station_rings[s]
        r2 = station_rings[s+1]
        for i in range(4):
            inext = (i + 1) % 4
            bm.faces.new([r1[i], r1[inext], r2[inext], r2[i]])

    bm.faces.new(list(reversed(station_rings[0])))
    bm.faces.new(station_rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.002
    bevel.segments = 3

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    obj.data.materials.append(chrome_mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True

    return obj

def create_seat_ring():
    """Creates an open ergonomic toilet seat ring resting on the rim."""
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
    """Creates a solid oval seat lid tilted upright against the front of the water tank."""
    mesh = bpy.data.meshes.new("SeatLidMesh")
    obj = bpy.data.objects.new("SeatLid", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = 32
    thickness = 0.016

    # Build local geometry relative to rear pivot axis (y=0)
    top_verts = []
    bot_verts = []

    for i in range(N):
        angle = 2 * math.pi * i / N
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        # Oval lid extending from local y ~ 0.0 to local y ~ 0.33
        x = 0.175 * sin_a
        y = 0.165 + 0.165 * cos_a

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
    bevel.width = 0.005
    bevel.segments = 3

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    obj.data.materials.append(porcelain_mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True

    # Pivot position at the rear hinge line
    obj.location = (0, -0.09, 0.422)
    # Rotate backward around X axis by ~96 degrees to rest upright leaning slightly back against the tank
    obj.rotation_euler = (math.radians(96), 0, 0)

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

def create_floor_bolt_caps():
    """Adds small porcelain caps over floor mounting bolts."""
    caps = []
    for x_side in [-0.134, 0.134]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.012,
            depth=0.01,
            location=(x_side, -0.04, 0.02),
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
handle_obj = create_flush_handle()
seat_ring_obj = create_seat_ring()
seat_lid_obj = create_seat_lid()
hinge_objs = create_hinge_hardware()
bolt_cap_objs = create_floor_bolt_caps()

# Deselect all and leave main body selected
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
