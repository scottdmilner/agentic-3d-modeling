import bpy
import bmesh
import math
from mathutils import Vector

def create_dining_fork():
    # ---------------------------------------------------------
    # 1. Clear default scene safely
    # ---------------------------------------------------------
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

    bpy.context.scene.cursor.location = (0, 0, 0)

    # ---------------------------------------------------------
    # 2. Parametric Fork Profile Definitions
    # ---------------------------------------------------------
    num_y_rows = 45
    y_min = -0.105  # Handle end
    y_max = 0.095   # Tine tips

    def profile_at_y(y):
        """Returns (half_width, z_base, cross_section_type) for a given Y position along the fork."""
        if y < -0.095:
            # Rounded handle butt end
            t = (y - (-0.105)) / 0.010
            t = max(0.0, min(1.0, t))
            w = 0.0062 * math.sin(t * math.pi / 2)
            z = 0.004 + 0.001 * math.sin(t * math.pi / 2)
            cross = 'CONVEX'
        elif y < -0.035:
            # Main handle shaft tapering down
            t = (y - (-0.095)) / 0.060
            w = 0.0062 * (1 - t) + 0.0038 * t
            z = 0.005 * (1 - t) + 0.001 * t
            cross = 'CONVEX'
        elif y < 0.005:
            # Narrow neck transition
            t = (y - (-0.035)) / 0.040
            w = 0.0038 * (1 - t) + 0.0030 * t
            z = 0.001 * (1 - t) + (-0.003) * t
            cross = 'CONVEX'
        elif y < 0.030:
            # Head widening (dish/scoop region)
            t = (y - 0.005) / 0.025
            w = 0.0030 * (1 - t) + 0.0102 * t
            z = -0.003 * (1 - t) + (-0.006) * t
            cross = 'CONCAVE'
        else:
            # Tine region with upward ergonomic curve
            t = (y - 0.030) / 0.065
            w = 0.0102 * (1 - t) + 0.0088 * t
            z = -0.006 + 0.018 * (t ** 1.35)
            cross = 'FLAT'
        return w, z, cross

    # ---------------------------------------------------------
    # 3. Construct Top-Surface Mesh Grid via BMesh
    # ---------------------------------------------------------
    mesh = bpy.data.meshes.new("ForkMesh")
    obj = bpy.data.objects.new("DiningFork", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()

    y_vals = [y_min + (y_max - y_min) * i / (num_y_rows - 1) for i in range(num_y_rows)]
    grid = []

    for r, y in enumerate(y_vals):
        w, z_base, cross = profile_at_y(y)

        # Calculate line X-positions (5 longitudinal lines for half-fork)
        if y <= 0.020:
            l0 = 0.0
            l1 = 0.25 * w
            l2 = 0.50 * w
            l3 = 0.75 * w
            l4 = w
        elif y <= 0.032:
            # Smooth transition from handle layout to tine/slot layout
            blend = (y - 0.020) / 0.012
            t_l1 = 0.0011
            t_l2 = 0.0041
            t_l3 = 0.0058

            l0 = 0.0
            l1 = (0.25 * w) * (1 - blend) + t_l1 * blend
            l2 = (0.50 * w) * (1 - blend) + t_l2 * blend
            l3 = (0.75 * w) * (1 - blend) + t_l3 * blend
            l4 = w
        else:
            # Tine region lines:
            # Strip 0: Center slot gap
            # Strip 1: Inner Tine
            # Strip 2: Outer slot gap
            # Strip 3: Outer Tine
            l0 = 0.0
            l1 = 0.0011
            l2 = 0.0041
            l3 = 0.0058
            l4 = w

        xs = [l0, l1, l2, l3, l4]
        row_verts = []

        for c, x in enumerate(xs):
            norm_c = c / 4.0
            if cross == 'CONVEX':
                z_off = 0.0006 * (1.0 - norm_c ** 2)
            elif cross == 'CONCAVE':
                z_off = -0.0016 * (1.0 - norm_c ** 2)
            else:
                z_off = 0.0

            v = bm.verts.new((x, y, z_base + z_off))
            row_verts.append(v)

        grid.append(row_verts)

    # Create quad faces along strips, leaving tine gaps open
    for r in range(num_y_rows - 1):
        y_next = y_vals[r + 1]

        # Strip 0 (Center slot gap - closes at y = 0.028)
        if y_next <= 0.028:
            bm.faces.new([grid[r][0], grid[r+1][0], grid[r+1][1], grid[r][1]])

        # Strip 1 (Inner Tine - continuous from handle to tip)
        bm.faces.new([grid[r][1], grid[r+1][1], grid[r+1][2], grid[r][2]])

        # Strip 2 (Outer slot gap - closes at y = 0.032)
        if y_next <= 0.032:
            bm.faces.new([grid[r][2], grid[r+1][2], grid[r+1][3], grid[r][3]])

        # Strip 3 (Outer Tine - continuous from handle to tip)
        bm.faces.new([grid[r][3], grid[r+1][3], grid[r+1][4], grid[r][4]])

    # ---------------------------------------------------------
    # 4. Mirror Geometry for Full Symmetric Fork Head & Handle
    # ---------------------------------------------------------
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    res = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
    dup_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]

    for v in dup_verts:
        v.co.x = -v.co.x

    # Weld vertices at mirror seam (X=0) and handle tip
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0001)
    bmesh.ops.dissolve_degenerate(bm, dist=0.00001, edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # ---------------------------------------------------------
    # 5. Add Modifiers for 3D Sheet Thickness & Metallic Curves
    # ---------------------------------------------------------
    # Solidify: Gives structural utensil thickness (1.8 mm)
    solid_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0018
    solid_mod.offset = -1.0
    solid_mod.use_even_offset = True

    # Subdivision Surface: Rounds slot roots, tine points, and handle edges smooth
    subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 2

    # Enable smooth shading across all faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # ---------------------------------------------------------
    # 6. Material Setup: Dark Blue-Gray Anodized Metallic Finish
    # ---------------------------------------------------------
    mat = bpy.data.materials.new(name="DarkBlueGray_Metallic")
    if mat.node_tree:
        nodes = mat.node_tree.nodes
        principled = nodes.get("Principled BSDF")
        if principled:
            # Uniform dark blue-gray color: RGB ~ (0.07, 0.10, 0.15)
            principled.inputs["Base Color"].default_value = (0.07, 0.10, 0.15, 1.0)
            principled.inputs["Metallic"].default_value = 0.85
            principled.inputs["Roughness"].default_value = 0.28

    obj.data.materials.append(mat)

create_dining_fork()
