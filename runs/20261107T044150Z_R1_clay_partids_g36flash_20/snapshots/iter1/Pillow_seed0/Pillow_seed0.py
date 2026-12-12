import bpy
import bmesh
import math
from mathutils import Vector

def create_lavender_pillow():
    # Clear existing mesh, curve, and light objects in the scene
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    # Pillow Base Parameters
    length_x = 0.68  # 68 cm length
    width_y = 0.48   # 48 cm width
    height_z = 0.16  # 16 cm plump cushion thickness
    corner_r = 0.10  # Corner rounding radius

    # Grid Resolution for topology
    nx = 61
    ny = 43

    mesh = bpy.data.meshes.new("LavenderPillowMesh")
    obj = bpy.data.objects.new("LavenderPillow", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    def calculate_surface_point(u, v, side_z=1.0):
        """
        Calculates 3D surface position given normalized u, v coords in [-1, 1]
        incorporating plump cushion profile, corner rounding, edge seam puckering,
        and natural fabric folds/wrinkles.
        """
        w_h = length_x / 2.0
        h_h = width_y / 2.0

        x = u * w_h
        y = v * h_h

        # Rounded corner calculation
        core_w = w_h - corner_r
        core_h = h_h - corner_r
        abs_x, abs_y = abs(x), abs(y)

        if abs_x > core_w and abs_y > core_h:
            dx = abs_x - core_w
            dy = abs_y - core_h
            dist = math.sqrt(dx * dx + dy * dy)
            if dist > corner_r:
                factor = corner_r / dist
                dx *= factor
                dy *= factor
                x = math.copysign(core_w + dx, x)
                y = math.copysign(core_h + dy, y)

        u_norm = x / w_h
        v_norm = y / h_h

        # Domed cushion volume profile (tapering to 0 at perimeter seam)
        profile = (1.0 - u_norm**2) * (1.0 - v_norm**2)
        profile = max(0.0, profile) ** 0.58

        base_z = side_z * (height_z / 2.0) * profile

        # Edge puckering (tight transverse tension folds radiating from outer seams)
        edge_dist = (u_norm**4 + v_norm**4) ** 1.1
        pucker = math.sin(26.0 * u_norm + 1.6 * math.sin(14.0 * v_norm)) * math.cos(22.0 * v_norm)
        pucker_disp = 0.0042 * pucker * edge_dist

        # Diagonal cloth tension creases across central cushion
        fold1 = math.sin(3.4 * (u_norm + 1.15 * v_norm) + 0.55 * math.cos(4.2 * u_norm))
        fold2 = math.cos(4.6 * (u_norm - 0.92 * v_norm) + 0.75 * math.sin(3.2 * v_norm))
        fold_disp = (0.0058 * fold1 + 0.0048 * fold2) * profile

        # Secondary surface cloth waves & micro-wrinkles
        wave_disp = 0.0028 * (
            math.sin(13.5 * u_norm + 17.5 * v_norm) +
            math.cos(18.5 * u_norm - 11.5 * v_norm)
        ) * profile

        # Asymmetric organic distortion (gives realistic resting appearance)
        asym = 0.0038 * (u_norm * 0.85 - v_norm * 0.55 + u_norm * v_norm * 0.95) * profile

        total_z = base_z + side_z * (pucker_disp + fold_disp + wave_disp + asym)

        # Slight inward seam pull on X/Y to mimic fabric stitching tension
        pull = 0.012 * profile * (1.0 - edge_dist)
        x *= (1.0 - pull * 0.12)
        y *= (1.0 - pull * 0.12)

        # Slight bottom flattening for realistic resting pose on horizontal plane
        if side_z < 0:
            if total_z < -height_z * 0.38:
                total_z = -height_z * 0.38 + (total_z + height_z * 0.38) * 0.32

        return Vector((x, y, total_z))

    # Construct Top & Bottom Surface Vertices
    top_verts = []
    bot_verts = []

    for j in range(ny):
        top_row = []
        bot_row = []
        v = -1.0 + 2.0 * j / (ny - 1)
        for i in range(nx):
            u = -1.0 + 2.0 * i / (nx - 1)

            p_top = calculate_surface_point(u, v, side_z=1.0)
            p_bot = calculate_surface_point(u, v, side_z=-1.0)

            # Keep boundary vertices close to midplane for the edge seam welt
            if i == 0 or i == nx - 1 or j == 0 or j == ny - 1:
                p_top.z = 0.0025
                p_bot.z = -0.0025

            top_row.append(bm.verts.new(p_top))
            bot_row.append(bm.verts.new(p_bot))
        top_verts.append(top_row)
        bot_verts.append(bot_row)

    bm.verts.ensure_lookup_table()

    # Create Top Surface Faces
    for j in range(ny - 1):
        for i in range(nx - 1):
            v1 = top_verts[j][i]
            v2 = top_verts[j][i + 1]
            v3 = top_verts[j + 1][i + 1]
            v4 = top_verts[j + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # Create Bottom Surface Faces (Clockwise winding for outward normals)
    for j in range(ny - 1):
        for i in range(nx - 1):
            v1 = bot_verts[j][i]
            v2 = bot_verts[j + 1][i]
            v3 = bot_verts[j + 1][i + 1]
            v4 = bot_verts[j][i + 1]
            bm.faces.new((v1, v2, v3, v4))

    # Build Perimeter Boundary Pairs for Stitched Piping Rim
    boundary_pairs = []
    for i in range(nx):
        boundary_pairs.append((top_verts[0][i], bot_verts[0][i]))
    for j in range(1, ny):
        boundary_pairs.append((top_verts[j][nx - 1], bot_verts[j][nx - 1]))
    for i in range(nx - 2, -1, -1):
        boundary_pairs.append((top_verts[ny - 1][i], bot_verts[ny - 1][i]))
    for j in range(ny - 2, 0, -1):
        boundary_pairs.append((top_verts[j][0], bot_verts[j][0]))

    num_b = len(boundary_pairs)
    mid_verts = []

    # Generate outward piping welt vertices around edge perimeter
    for k in range(num_b):
        vt, vb = boundary_pairs[k]
        center_pos = (vt.co + vb.co) * 0.5
        dir_2d = Vector((center_pos.x, center_pos.y, 0.0))
        if dir_2d.length > 0.0001:
            dir_2d.normalize()
        piping_pos = center_pos + dir_2d * 0.0055
        mid_verts.append(bm.verts.new(piping_pos))

    bm.verts.ensure_lookup_table()

    # Connect Outer Piping Faces
    for k in range(num_b):
        k_next = (k + 1) % num_b
        vt_k, vb_k = boundary_pairs[k]
        vt_next, vb_next = boundary_pairs[k_next]
        vm_k = mid_verts[k]
        vm_next = mid_verts[k_next]

        # Top grid to piping welt
        bm.faces.new((vt_k, vt_next, vm_next, vm_k))
        # Piping welt to bottom grid
        bm.faces.new((vm_k, vm_next, vb_next, vb_k))

    bm.to_mesh(mesh)
    bm.free()

    # Enable Smooth Shading across all polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Natural organic tilt & resting rotation
    obj.rotation_euler = (math.radians(-2.2), math.radians(1.5), math.radians(3.5))

    # Modifiers
    # 1. Subdivision Surface for high fidelity cloth curves
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # 2. Fine Fabric Wrinkles Procedural Displacement
    tex = bpy.data.textures.new(name="PillowFabricTex", type='CLOUDS')
    tex.noise_scale = 0.14
    tex.noise_depth = 3

    disp = obj.modifiers.new(name="ClothWrinkles", type='DISPLACE')
    disp.texture = tex
    disp.strength = 0.0032
    disp.mid_level = 0.5

    # Light Lavender Material
    mat = bpy.data.materials.new(name="LightLavenderFabric")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    principled = None
    for n in nodes:
        if n.type == 'BSDF_PRINCIPLED':
            principled = n
            break

    if principled:
        # Soft Light Lavender Base Color
        principled.inputs['Base Color'].default_value = (0.76, 0.70, 0.88, 1.0)
        
        if 'Roughness' in principled.inputs:
            principled.inputs['Roughness'].default_value = 0.75
        if 'Sheen Weight' in principled.inputs:
            principled.inputs['Sheen Weight'].default_value = 0.65
        elif 'Sheen' in principled.inputs:
            principled.inputs['Sheen'].default_value = 0.65

    obj.data.materials.append(mat)

    # Elevated 3/4 Perspective Camera Setup
    cam_data = bpy.data.cameras.new(name="Camera")
    cam_obj = bpy.data.objects.new(name="Camera", object_data=cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = Vector((0.95, -1.05, 0.75))
    
    dir_to_target = Vector((0.0, 0.0, 0.02)) - cam_obj.location
    cam_obj.rotation_euler = dir_to_target.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam_obj

    # Soft Studio Lights focused on Pillow
    key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
    key_light_data.energy = 130.0
    key_light_data.size = 1.4
    key_light_data.color = (0.98, 0.95, 1.0)
    key_light_obj = bpy.data.objects.new(name="KeyLight", object_data=key_light_data)
    bpy.context.collection.objects.link(key_light_obj)
    key_light_obj.location = Vector((1.2, -0.85, 1.4))
    key_light_obj.rotation_euler = Vector((0.8, 0.3, 0.6))

    fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
    fill_light_data.energy = 45.0
    fill_light_data.size = 1.8
    fill_light_data.color = (0.90, 0.86, 1.0)
    fill_light_obj = bpy.data.objects.new(name="FillLight", object_data=fill_light_data)
    bpy.context.collection.objects.link(fill_light_obj)
    fill_light_obj.location = Vector((-1.1, -0.65, 0.9))

create_lavender_pillow()