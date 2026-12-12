import bpy
import bmesh
import math

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

def create_materials():
    # Cover Material (Dark Navy Leather)
    mat_cover = bpy.data.materials.new(name="Book_Cover")
    mat_cover.use_nodes = True
    bsdf_cover = mat_cover.node_tree.nodes.get("Principled BSDF")
    if bsdf_cover:
        bsdf_cover.inputs['Base Color'].default_value = (0.05, 0.08, 0.20, 1.0)
        bsdf_cover.inputs['Roughness'].default_value = 0.40

    # Page Edge Material (Cream Paper)
    mat_pages = bpy.data.materials.new(name="Book_Pages")
    mat_pages.use_nodes = True
    bsdf_pages = mat_pages.node_tree.nodes.get("Principled BSDF")
    if bsdf_pages:
        bsdf_pages.inputs['Base Color'].default_value = (0.88, 0.83, 0.74, 1.0)
        bsdf_pages.inputs['Roughness'].default_value = 0.85

    # Gold Accent Material
    mat_gold = bpy.data.materials.new(name="Book_Gold")
    mat_gold.use_nodes = True
    bsdf_gold = mat_gold.node_tree.nodes.get("Principled BSDF")
    if bsdf_gold:
        bsdf_gold.inputs['Base Color'].default_value = (0.85, 0.65, 0.18, 1.0)
        bsdf_gold.inputs['Metallic'].default_value = 0.85
        bsdf_gold.inputs['Roughness'].default_value = 0.25

    # Ribbon Material (Crimson Red Satin)
    mat_ribbon = bpy.data.materials.new(name="Book_Ribbon")
    mat_ribbon.use_nodes = True
    bsdf_ribbon = mat_ribbon.node_tree.nodes.get("Principled BSDF")
    if bsdf_ribbon:
        bsdf_ribbon.inputs['Base Color'].default_value = (0.55, 0.03, 0.05, 1.0)
        bsdf_ribbon.inputs['Roughness'].default_value = 0.30

    return mat_cover, mat_pages, mat_gold, mat_ribbon

def build_book():
    clear_scene()
    mat_cover, mat_pages, mat_gold, mat_ribbon = create_materials()

    # Main Dimensions (meters)
    len_y = 0.24       # Y length
    width_x = 0.16     # X width
    thick_z = 0.032    # Z thickness
    cover_t = 0.003    # Cover board thickness
    overhang = 0.004   # Cover extension past pages

    x_spine = -width_x / 2.0  # -0.08
    x_front = width_x / 2.0   # +0.08

    # -------------------------------------------------------------
    # 1. PAGE BLOCK
    # -------------------------------------------------------------
    bm_pages = bmesh.new()
    px_min = x_spine + 0.012
    px_max = x_front - overhang
    py_min = -len_y/2 + overhang
    py_max = len_y/2 - overhang
    pz_min = cover_t
    pz_max = thick_z - cover_t

    # Base box for page block
    res_x, res_y, res_z = 8, 16, 8
    grid_p = []
    for zi in range(res_z + 1):
        fac_z = zi / res_z
        z = pz_min + fac_z * (pz_max - pz_min)
        # Fore-edge concave curvature
        z_norm = (fac_z - 0.5) * 2.0
        concave_indent = 0.003 * (1.0 - z_norm**2)

        layer_y = []
        for yi in range(res_y + 1):
            fac_y = yi / res_y
            y = py_min + fac_y * (py_max - py_min)

            row_x = []
            for xi in range(res_x + 1):
                fac_x = xi / res_x
                if xi == res_x:
                    x = px_max - concave_indent
                else:
                    x = px_min + fac_x * (px_max - px_min)
                row_x.append(bm_pages.verts.new((x, y, z)))
            layer_y.append(row_x)
        grid_p.append(layer_y)

    # Faces for page block
    for zi in range(res_z):
        for yi in range(res_y):
            for xi in range(res_x):
                # Build 3D grid cell faces
                if zi == 0: # bottom
                    bm_pages.faces.new([grid_p[zi][yi][xi], grid_p[zi][yi+1][xi], grid_p[zi][yi+1][xi+1], grid_p[zi][yi][xi+1]])
                if zi == res_z - 1: # top
                    bm_pages.faces.new([grid_p[zi+1][yi][xi], grid_p[zi+1][yi][xi+1], grid_p[zi+1][yi+1][xi+1], grid_p[zi+1][yi+1][xi]])
                if xi == 0: # spine end
                    bm_pages.faces.new([grid_p[zi][yi][xi], grid_p[zi+1][yi][xi], grid_p[zi+1][yi+1][xi], grid_p[zi][yi+1][xi]])
                if xi == res_x - 1: # front edge
                    bm_pages.faces.new([grid_p[zi][yi][xi+1], grid_p[zi][yi+1][xi+1], grid_p[zi+1][yi+1][xi+1], grid_p[zi+1][yi][xi+1]])
                if yi == 0: # bottom end
                    bm_pages.faces.new([grid_p[zi][yi][xi], grid_p[zi][yi][xi+1], grid_p[zi+1][yi][xi+1], grid_p[zi+1][yi][xi]])
                if yi == res_y - 1: # top end
                    bm_pages.faces.new([grid_p[zi][yi+1][xi], grid_p[zi+1][yi+1][xi], grid_p[zi+1][yi+1][xi+1], grid_p[zi][yi+1][xi+1]])

    bmesh.ops.recalc_face_normals(bm_pages, faces=bm_pages.faces)
    mesh_pages = bpy.data.meshes.new("Pages_Mesh")
    bm_pages.to_mesh(mesh_pages)
    bm_pages.free()

    # -------------------------------------------------------------
    # 2. HARDCOVER (TOP, BOTTOM & SPINE PROFILE)
    # -------------------------------------------------------------
    bm_cover = bmesh.new()

    # Cross-section profile along X-Z (outer loop and inner cavity)
    # Raised spine ribs (5 horizontal ribs along spine)
    n_ribs = 5
    rib_y_pos = [-0.08, -0.04, 0.0, 0.04, 0.08]

    n_y_cov = 60
    y_cov_vals = [ -len_y/2 + i * (len_y / (n_y_cov - 1)) for i in range(n_y_cov) ]

    # Profile points around outer/inner cover boundary
    def get_profile_points(rib_factor=0.0):
        pts = []
        # Top outer board (front to spine joint)
        pts.append((x_front, thick_z))
        pts.append((x_spine + 0.015, thick_z))
        pts.append((x_spine + 0.010, thick_z - 0.0012)) # Hinge groove
        pts.append((x_spine + 0.006, thick_z))

        # Spine outer arc
        n_arc = 12
        r_spine = thick_z / 2.0
        cz = thick_z / 2.0
        cx = x_spine + 0.006
        for i in range(n_arc + 1):
            ang = math.pi/2 - i * (math.pi / n_arc)
            sx = cx - r_spine * math.cos(ang) - (0.0025 * rib_factor if math.sin(ang) > -1 else 0)
            sz = cz + r_spine * math.sin(ang)
            pts.append((sx, sz))

        # Bottom outer board (spine joint to front)
        pts.append((x_spine + 0.006, 0.0))
        pts.append((x_spine + 0.010, 0.0012)) # Hinge groove
        pts.append((x_spine + 0.015, 0.0))
        pts.append((x_front, 0.0))

        # Bottom inner front lip
        pts.append((x_front, cover_t))
        pts.append((x_spine + 0.012, cover_t))

        # Spine inner cavity arc
        r_in = r_spine - cover_t
        cx_in = x_spine + 0.012
        for i in range(n_arc, -1, -1):
            ang = math.pi/2 - i * (math.pi / n_arc)
            sx = cx_in - r_in * math.cos(ang)
            sz = cz + r_in * math.sin(ang)
            pts.append((sx, sz))

        pts.append((x_spine + 0.012, thick_z - cover_t))
        pts.append((x_front, thick_z - cover_t))

        return pts

    # Build cover mesh by lofting profile along Y
    grid_cover = []
    for y in y_cov_vals:
        # Check rib height factor for spine bumps
        rib_fac = 0.0
        for ry in rib_y_pos:
            dist = abs(y - ry)
            if dist < 0.005:
                rib_fac = 0.5 * (1.0 + math.cos(dist / 0.005 * math.pi))
                break

        pts = get_profile_points(rib_fac)
        row = [bm_cover.verts.new((px, y, pz)) for px, pz in pts]
        grid_cover.append(row)

    n_pts = len(grid_cover[0])
    for yi in range(n_y_cov - 1):
        for pi in range(n_pts):
            p_next = (pi + 1) % n_pts
            v1 = grid_cover[yi][pi]
            v2 = grid_cover[yi+1][pi]
            v3 = grid_cover[yi+1][p_next]
            v4 = grid_cover[yi][p_next]
            bm_cover.faces.new((v1, v2, v3, v4))

    # Caps at ends (Y_min and Y_max)
    bm_cover.faces.new(reversed(grid_cover[0]))
    bm_cover.faces.new(grid_cover[-1])

    bmesh.ops.recalc_face_normals(bm_cover, faces=bm_cover.faces)
    mesh_cover = bpy.data.meshes.new("Cover_Mesh")
    bm_cover.to_mesh(mesh_cover)
    bm_cover.free()

    # -------------------------------------------------------------
    # 3. BOOKMARK RIBBON
    # -------------------------------------------------------------
    bm_ribbon = bmesh.new()
    ribbon_pts = [
        (0.01, -len_y/2 + 0.01, thick_z/2),
        (0.03, -len_y/2 - 0.005, 0.004),
        (0.05, -len_y/2 - 0.025, 0.0008),
        (0.07, -len_y/2 - 0.050, 0.0008),
        (0.075, -len_y/2 - 0.070, 0.0008)
    ]
    
    rw = 0.006
    r_left, r_right = [], []
    for i, p in enumerate(ribbon_pts):
        v_p = mathutils.Vector(p)
        vl = bm_ribbon.verts.new((v_p.x - rw/2, v_p.y, v_p.z))
        vr = bm_ribbon.verts.new((v_p.x + rw/2, v_p.y, v_p.z))
        r_left.append(vl)
        r_right.append(vr)

    for i in range(len(ribbon_pts) - 1):
        bm_ribbon.faces.new([r_left[i], r_right[i], r_right[i+1], r_left[i+1]])

    bmesh.ops.solidify(bm_ribbon, geom=bm_ribbon.faces, thickness=0.0005)
    bmesh.ops.recalc_face_normals(bm_ribbon, faces=bm_ribbon.faces)
    mesh_ribbon = bpy.data.meshes.new("Ribbon_Mesh")
    bm_ribbon.to_mesh(mesh_ribbon)
    bm_ribbon.free()

    # -------------------------------------------------------------
    # CREATE OBJECTS & ASSIGN MATERIALS
    # -------------------------------------------------------------
    obj_cover = bpy.data.objects.new("Book_Cover", mesh_cover)
    obj_pages = bpy.data.objects.new("Book_Pages", mesh_pages)
    obj_ribbon = bpy.data.objects.new("Book_Ribbon", mesh_ribbon)

    for o in [obj_cover, obj_pages, obj_ribbon]:
        bpy.context.collection.objects.link(o)

    obj_cover.data.materials.append(mat_cover)
    obj_pages.data.materials.append(mat_pages)
    obj_ribbon.data.materials.append(mat_ribbon)

    # Join into single object
    bpy.ops.object.select_all(action='DESELECT')
    obj_cover.select_set(True)
    obj_pages.select_set(True)
    obj_ribbon.select_set(True)
    bpy.context.view_layer.objects.active = obj_cover

    bpy.ops.object.join()
    book = bpy.context.active_object
    book.name = "Hardcover_Book"

    # Smooth shading
    book.data.polygons.foreach_set('use_smooth', [True] * len(book.data.polygons))

    # Soft bevel modifier for natural edges
    bev = book.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0006
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)

if __name__ == "__main__":
    import mathutils
    build_book()