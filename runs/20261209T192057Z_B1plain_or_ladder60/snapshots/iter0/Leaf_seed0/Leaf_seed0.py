import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def create_elongated_leaf():
    # Clear existing objects in scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # Leaf Parameters
    length = 4.0
    max_width = 0.40
    ny = 90  # Resolution along length
    nx = 12  # Resolution across half-width

    bm = bmesh.new()

    # Pre-calculate vertex coordinate vectors (stored in pure Python lists to avoid BMesh reference issues)
    blade_grid_coords = []
    midrib_center_coords = []

    for iy in range(ny + 1):
        t = iy / ny  # Normalized position from petiole base (0.0) to tip (1.0)
        y_pos = t * length

        # Width profile: narrow petiole base -> slender expanding blade -> gradual taper to sharp tip
        if t < 0.06:
            w = 0.018 + 0.015 * (t / 0.06)
        else:
            tb = (t - 0.06) / 0.94
            w = max_width * math.sin(math.pi * (tb ** 0.55)) * ((1.0 - tb) ** 0.42)
            w = max(w, 0.0015)

        # Natural longitudinal bending (subtle S-curve and graceful tip gesture)
        z_bend = -0.25 * math.sin(math.pi * t) + 0.15 * (t ** 2.2)
        x_bend = 0.06 * math.sin(1.1 * math.pi * t)

        # Longitudinal axial twist
        twist_angle = 0.26 * (t ** 1.5)
        rot_mat = Matrix.Rotation(twist_angle, 3, 'Y')

        row_coords = []
        for ix in range(-nx, nx + 1):
            u = ix / nx  # -1.0 (left edge) to 0.0 (midrib) to 1.0 (right edge)
            x0 = u * (w / 2.0)

            # V-shaped cross section (blade faces angle slightly upward from central midrib)
            z_cross = 0.18 * (w / max_width) * (abs(u) ** 0.85)

            vec = Vector((x0, 0.0, z_cross))
            vec_rot = rot_mat @ vec

            coord = Vector((
                vec_rot.x + x_bend,
                y_pos,
                vec_rot.z + z_bend
            ))
            row_coords.append(coord)

        blade_grid_coords.append(row_coords)
        midrib_center_coords.append(row_coords[nx])

    # Construct Leaf Blade Geometry in BMesh
    blade_verts = []
    for iy in range(ny + 1):
        row_v = []
        for ix in range(2 * nx + 1):
            v = bm.verts.new(blade_grid_coords[iy][ix])
            row_v.append(v)
        blade_verts.append(row_v)

    for iy in range(ny):
        for ix in range(2 * nx):
            v1 = blade_verts[iy][ix]
            v2 = blade_verts[iy][ix + 1]
            v3 = blade_verts[iy + 1][ix + 1]
            v4 = blade_verts[iy + 1][ix]

            # Avoid tiny degenerate quads at tip
            if (v1.co - v2.co).length < 1e-6 or (v3.co - v4.co).length < 1e-6:
                continue
            bm.faces.new((v1, v2, v3, v4))

    # Construct Central Midrib Pipe Geometry in BMesh (underside structural rib)
    rib_verts_per_ring = 8
    rib_rings = []
    for iy in range(ny + 1):
        t = iy / ny
        center_pos = midrib_center_coords[iy]

        # Tapering radius along length
        r = 0.020 * (1.0 - 0.85 * t) + 0.002

        if iy < ny:
            dir_y = (midrib_center_coords[iy + 1] - center_pos).normalized()
        else:
            dir_y = (center_pos - midrib_center_coords[iy - 1]).normalized()

        dir_x = dir_y.cross(Vector((0, 0, 1))).normalized()
        if dir_x.length == 0:
            dir_x = Vector((1, 0, 0))
        dir_z = dir_x.cross(dir_y).normalized()

        ring_center = center_pos - dir_z * (r * 0.35)

        ring = []
        for i in range(rib_verts_per_ring):
            angle = 2.0 * math.pi * (i / rib_verts_per_ring)
            offset = dir_x * (r * math.cos(angle)) + dir_z * (r * math.sin(angle))
            v = bm.verts.new(ring_center + offset)
            ring.append(v)
        rib_rings.append(ring)

    for iy in range(ny):
        r1 = rib_rings[iy]
        r2 = rib_rings[iy + 1]
        for i in range(rib_verts_per_ring):
            i_next = (i + 1) % rib_verts_per_ring
            bm.faces.new((r1[i], r1[i_next], r2[i_next], r2[i]))

    # Transfer BMesh to standard Blender Mesh
    mesh = bpy.data.meshes.new("ElongatedLeafMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Narrow_Elongated_Leaf", mesh)
    bpy.context.collection.objects.link(obj)

    # Apply Solidify Modifier for physical leaf thickness
    solid_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0025
    solid_mod.offset = 0.0

    # Apply Subdivision Surface Modifier for continuous curvature
    subsurf_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 3

    # Enable smooth shading
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

    # Center origin to median of geometry
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='MEDIAN')
    obj.location = Vector((0.0, 0.0, 0.0))

    # Orient leaf for an elegant three-quarter perspective view
    obj.rotation_euler = (math.radians(22), math.radians(-12), math.radians(35))

create_elongated_leaf()
