import bpy
import bmesh
import math
import numpy as np
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    # Cover Material (Elegant Dark Blue Leather)
    mat_cover = bpy.data.materials.new(name="Book_Cover")
    mat_cover.use_nodes = True
    nodes = mat_cover.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.08, 0.12, 0.22, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35

    # Page Edge Material (Off-white / Aged Paper)
    mat_pages = bpy.data.materials.new(name="Book_Pages")
    mat_pages.use_nodes = True
    nodes = mat_pages.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.88, 0.80, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.7

    # Gold Accent / Rib Material
    mat_gold = bpy.data.materials.new(name="Book_Gold")
    mat_gold.use_nodes = True
    nodes = mat_gold.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.65, 0.20, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.85
        bsdf.inputs['Roughness'].default_value = 0.25

    # Ribbon Material (Crimson Red Satin)
    mat_ribbon = bpy.data.materials.new(name="Book_Ribbon")
    mat_ribbon.use_nodes = True
    nodes = mat_ribbon.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.6, 0.03, 0.05, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.3

    return mat_cover, mat_pages, mat_gold, mat_ribbon

def build_book():
    clear_scene()
    
    mat_cover, mat_pages, mat_gold, mat_ribbon = create_materials()

    # Dimensions (meters)
    len_y = 0.24       # Y: -0.12 to 0.12
    width_x = 0.16     # X: -0.07 to 0.09
    thick_z = 0.036    # Z: 0 to 0.036

    c_thick = 0.0032   # Cover board thickness
    overhang = 0.004   # Cover edge projection beyond pages

    x_spine_joint = -0.055
    x_front_edge = 0.085

    # -------------------------------------------------------------
    # 1. PAGE BLOCK
    # -------------------------------------------------------------
    bm_pages = bmesh.new()
    px_min, px_max = -0.052, x_front_edge - overhang
    py_min, py_max = -len_y/2 + overhang, len_y/2 - overhang
    pz_min, pz_max = c_thick, thick_z - c_thick

    # Create box for pages
    res_x, res_y, res_z = 10, 20, 12
    bmesh.ops.create_cube(bm_pages, size=1.0)
    
    # Scale and shape page block
    for v in bm_pages.verts:
        # Normalize 0..1
        nx = v.co.x + 0.5
        ny = v.co.y + 0.5
        nz = v.co.z + 0.5

        z = pz_min + nz * (pz_max - pz_min)
        y = py_min + ny * (py_max - py_min)
        
        # Concave fore-edge (front page edge curve)
        z_norm = (z - (pz_min + pz_max)/2.0) / ((pz_max - pz_min)/2.0)
        indent = 0.0035 * (1.0 - z_norm**2)
        
        x_max_curr = px_max - (indent if nx > 0.5 else 0.0)
        x = px_min + nx * (x_max_curr - px_min)

        v.co = Vector((x, y, z))

    bmesh.ops.recalc_face_normals(bm_pages, faces=bm_pages.faces)
    mesh_pages = bpy.data.meshes.new("Pages_Mesh")
    bm_pages.to_mesh(mesh_pages)
    bm_pages.free()

    # -------------------------------------------------------------
    # 2. COVER (TOP, BOTTOM & SPINE)
    # -------------------------------------------------------------
    bm_cover = bmesh.new()

    # Outer profile cross-section (X-Z plane)
    spine_cx = x_spine_joint
    spine_cz = thick_z / 2.0
    r_spine = thick_z / 2.0

    # Build cover profile vertices along X-Z, then extrude in Y
    profile_pts = []
    
    # Top cover outer
    profile_pts.append((x_front_edge, thick_z))
    profile_pts.append((x_spine_joint + 0.004, thick_z))
    profile_pts.append((x_spine_joint, thick_z - 0.0012)) # Hinge groove
    profile_pts.append((x_spine_joint - 0.003, thick_z))

    # Spine outer arc
    n_spine = 16
    for i in range(1, n_spine):
        ang = math.pi/2 - i * (math.pi / n_spine)
        sx = spine_cx - r_spine * math.cos(ang)
        sz = spine_cz + r_spine * math.sin(ang)
        profile_pts.append((sx, sz))

    # Bottom cover outer
    profile_pts.append((x_spine_joint - 0.003, 0.0))
    profile_pts.append((x_spine_joint, 0.0012)) # Hinge groove
    profile_pts.append((x_spine_joint + 0.004, 0.0))
    profile_pts.append((x_front_edge, 0.0))

    # Front bottom inner edge
    profile_pts.append((x_front_edge, c_thick))
    profile_pts.append((px_min, c_thick))

    # Inner spine arc
    r_in = r_spine - c_thick
    for i in range(n_spine, -1, -1):
        ang = math.pi/2 - i * (math.pi / n_spine)
        sx = spine_cx - r_in * math.cos(ang)
        sz = spine_cz + r_in * math.sin(ang)
        profile_pts.append((sx, sz))

    profile_pts.append((px_min, thick_z - c_thick))
    profile_pts.append((x_front_edge, thick_z - c_thick))

    # Create grid in Y
    n_y = 48
    y_vals = np.linspace(-len_y/2, len_y/2, n_y)

    # Spine raised bands Y-positions
    spine_rib_y = [-0.08, -0.04, 0.0, 0.04, 0.08]
    rib_w = 0.004

    grid_verts = []
    for y in y_vals:
        row = []
        # Check raised rib factor for spine bumps
        rib_fac = 0.0
        for ry in spine_rib_y:
            if abs(y - ry) < rib_w:
                rib_fac = math.cos((y - ry) / rib_w * (math.pi / 2.0))
                break

        for idx, (px, pz) in enumerate(profile_pts):
            x_val, z_val = px, pz
            # Is this vertex part of outer spine curve?
            if 3 <= idx <= 3 + n_spine:
                # Displace outwards along spine normal
                dx = px - spine_cx
                dz = pz - spine_cz
                length = math.hypot(dx, dz)
                if length > 0:
                    x_val += (dx / length) * (0.0018 * rib_fac)
                    z_val += (dz / length) * (0.0018 * rib_fac)

            row.append(bm_cover.verts.new((x_val, y, z_val)))
        grid_verts.append(row)

    # Face generation
    n_p = len(profile_pts)
    for yi in range(n_y - 1):
        for pi in range(n_p):
            p_next = (pi + 1) % n_p
            v1 = grid_verts[yi][pi]
            v2 = grid_verts[yi+1][pi]
            v3 = grid_verts[yi+1][p_next]
            v4 = grid_verts[yi][p_next]
            bm_cover.faces.new((v1, v2, v3, v4))

    # Caps at y_min and y_max
    bm_cover.faces.new(reversed(grid_verts[0]))
    bm_cover.faces.new(grid_verts[-1])

    bmesh.ops.recalc_face_normals(bm_cover, faces=bm_cover.faces)
    mesh_cover = bpy.data.meshes.new("Cover_Mesh")
    bm_cover.to_mesh(mesh_cover)
    bm_cover.free()

    # -------------------------------------------------------------
    # 3. BOOKMARK RIBBON (Flat on desk, neatly extending out)
    # -------------------------------------------------------------
    bm_ribbon = bmesh.new()
    ribbon_path = [
        Vector((0.02, -len_y/2 + 0.005, (pz_min+pz_max)/2.0)),
        Vector((0.04, -len_y/2 - 0.002, 0.002)),
        Vector((0.07, -len_y/2 - 0.020, 0.0006)),
        Vector((0.10, -len_y/2 - 0.045, 0.0006)),
        Vector((0.11, -len_y/2 - 0.070, 0.0006)),
    ]
    
    rw = 0.005 # Ribbon width
    rib_verts_l = []
    rib_verts_r = []
    for i, p in enumerate(ribbon_path):
        tangent = (ribbon_path[min(i+1, len(ribbon_path)-1)] - ribbon_path[max(i-1, 0)]).normalized()
        if tangent.length < 0.001:
            tangent = Vector((1, 0, 0))
        normal = Vector((0, 0, 1))
        side = tangent.cross(normal).normalized() * (rw / 2.0)
        
        vl = bm_ribbon.verts.new(p - side)
        vr = bm_ribbon.verts.new(p + side)
        rib_verts_l.append(vl)
        rib_verts_r.append(vr)

    for i in range(len(ribbon_path) - 1):
        bm_ribbon.faces.new((rib_verts_l[i], rib_verts_r[i], rib_verts_r[i+1], rib_verts_l[i+1]))

    bmesh.ops.solidify(bm_ribbon, geom=bm_ribbon.faces, thickness=0.0004)
    bmesh.ops.recalc_face_normals(bm_ribbon, faces=bm_ribbon.faces)
    mesh_ribbon = bpy.data.meshes.new("Ribbon_Mesh")
    bm_ribbon.to_mesh(mesh_ribbon)
    bm_ribbon.free()

    # -------------------------------------------------------------
    # COMBINE INTO SINGLE OBJECT WITH MATERIALS
    # -------------------------------------------------------------
    obj_cover = bpy.data.objects.new("Book_Cover", mesh_cover)
    obj_pages = bpy.data.objects.new("Book_Pages", mesh_pages)
    obj_ribbon = bpy.data.objects.new("Book_Ribbon", mesh_ribbon)

    for obj in [obj_cover, obj_pages, obj_ribbon]:
        bpy.context.collection.objects.link(obj)

    obj_cover.data.materials.append(mat_cover)
    obj_pages.data.materials.append(mat_pages)
    obj_ribbon.data.materials.append(mat_ribbon)

    # Join all into one single mesh object
    bpy.ops.object.select_all(action='DESELECT')
    obj_cover.select_set(True)
    obj_pages.select_set(True)
    obj_ribbon.select_set(True)
    bpy.context.view_layer.objects.active = obj_cover

    bpy.ops.object.join()
    final_book = bpy.context.active_object
    final_book.name = "Closed_Book"

    # Auto-smooth faces for clean curvature
    final_book.data.polygons.foreach_set('use_smooth', [True] * len(final_book.data.polygons))

    # Add subtle bevel modifier for soft realism on cover edges
    bev = final_book.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0005
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)

def main():
    build_book()

if __name__ == "__main__":
    main()