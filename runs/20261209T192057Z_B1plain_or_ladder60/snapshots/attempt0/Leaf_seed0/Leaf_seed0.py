import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def create_elongated_leaf():
    # Clear existing objects in scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # Leaf Parameters
    length = 3.5
    max_width = 0.38
    ny = 90  # resolution along length
    nx = 14  # resolution across half-width

    # Create Leaf Blade Mesh
    mesh = bpy.data.meshes.new("LeafBladeMesh")
    obj = bpy.data.objects.new("Narrow_Elongated_Leaf", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    grid_verts = []

    for iy in range(ny + 1):
        t = iy / ny  # normalized position from base (0.0) to tip (1.0)
        y_pos = t * length

        # Width profile: narrow petiole base -> slender expanding blade -> gradual taper to sharp tip
        if t < 0.06:
            w = 0.02 + 0.015 * (t / 0.06)
        else:
            tb = (t - 0.06) / 0.94
            w = max_width * math.sin(math.pi * (tb ** 0.58)) * ((1.0 - tb) ** 0.42)
            w = max(w, 0.0015)

        # Natural longitudinal bending (subtle S-curve drop and tip lift)
        z_bend = -0.22 * math.sin(math.pi * t) + 0.14 * (t ** 2.2)
        x_bend = 0.05 * math.sin(1.1 * math.pi * t)

        # Longitudinal axial twist (gives elegant 3D gesture)
        twist_angle = 0.28 * (t ** 1.6)

        row = []
        for ix in range(-nx, nx + 1):
            u = ix / nx  # -1.0 (left edge) to 0.0 (midrib) to 1.0 (right edge)

            x0 = u * (w / 2.0)

            # V-shaped cross section (blade faces angle upward from the central midrib)
            z_cross = 0.22 * (w / max_width) * (abs(u) ** 0.85) - 0.035 * (w / max_width) * (u ** 2)

            # Position relative to central rib
            vec = Vector((x0, 0.0, z_cross))

            # Apply twist rotation around longitudinal axis
            rot_mat = Matrix.Rotation(twist_angle, 3, 'Y')
            vec_rot = rot_mat @ vec

            x_final = vec_rot.x + x_bend
            y_final = y_pos
            z_final = vec_rot.z + z_bend

            v = bm.verts.new((x_final, y_final, z_final))
            row.append(v)

        grid_verts.append(row)

    # Build faces across the grid
    for iy in range(ny):
        for ix in range(2 * nx):
            v1 = grid_verts[iy][ix]
            v2 = grid_verts[iy][ix + 1]
            v3 = grid_verts[iy + 1][ix + 1]
            v4 = grid_verts[iy + 1][ix]

            if v3 == v4 or v1 == v2:
                continue
            bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(mesh)
    bm.free()

    # Create Central Midrib Mesh (a tapering half-pipe structure beneath the central line)
    bm_rib = bmesh.new()
    rib_verts_per_ring = 8
    rib_rings = []

    for iy in range(ny + 1):
        t = iy / ny
        center_v = grid_verts[iy][nx]
        center_pos = center_v.co.copy()

        # Midrib radius tapering from petiole to tip
        r = 0.022 * (1.0 - 0.82 * t) + 0.0025

        # Calculate local longitudinal tangent
        if iy < ny:
            next_pos = grid_verts[iy + 1][nx].co
            dir_y = (next_pos - center_pos).normalized()
        else:
            prev_pos = grid_verts[iy - 1][nx].co
            dir_y = (center_pos - prev_pos).normalized()

        dir_x = dir_y.cross(Vector((0, 0, 1))).normalized()
        if dir_x.length == 0:
            dir_x = Vector((1, 0, 0))
        dir_z = dir_x.cross(dir_y).normalized()

        ring_center = center_pos - dir_z * (r * 0.35)

        ring = []
        for i in range(rib_verts_per_ring):
            angle = 2.0 * math.pi * (i / rib_verts_per_ring)
            offset = dir_x * (r * math.cos(angle)) + dir_z * (r * math.sin(angle))
            v = bm_rib.verts.new(ring_center + offset)
            ring.append(v)

        rib_rings.append(ring)

    for iy in range(ny):
        r1 = rib_rings[iy]
        r2 = rib_rings[iy + 1]
        for i in range(rib_verts_per_ring):
            i_next = (i + 1) % rib_verts_per_ring
            bm_rib.faces.new((r1[i], r1[i_next], r2[i_next], r2[i]))

    mesh_rib = bpy.data.meshes.new("MidribMesh")
    bm_rib.to_mesh(mesh_rib)
    bm_rib.free()

    obj_rib = bpy.data.objects.new("Midrib", mesh_rib)
    bpy.context.collection.objects.link(obj_rib)

    # Join Blade and Midrib into a single unified object
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    obj_rib.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()

    leaf_obj = bpy.context.active_object

    # Add Solidify Modifier for physical leaf thickness
    solid_mod = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.003
    solid_mod.offset = 0.0

    # Add Subdivision Surface Modifier for smooth continuous curvature
    subsurf_mod = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 3

    # Enable smooth shading across all polygons
    bpy.ops.object.shade_smooth()

    # Center origin to geometry centroid
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='MEDIAN')
    leaf_obj.location = Vector((0.0, 0.0, 0.0))

    # Apply three-quarter perspective orientation angle
    leaf_obj.rotation_euler = (math.radians(25), math.radians(-15), math.radians(40))

create_elongated_leaf()