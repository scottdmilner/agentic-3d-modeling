import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ---------------------------------------------------------
# Scene Cleanup
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------

def fruit_radius(z_norm):
    """Returns plump pineapple body radius profile for z_norm in [0, 1]."""
    if z_norm <= 0.0 or z_norm >= 1.0:
        return 0.01
    shape = math.sin(math.pi * (z_norm ** 0.85)) ** 0.65
    return 0.88 * shape

def build_pineapple():
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")

    # Colors (RGBA)
    col_crevice = (0.22, 0.32, 0.08, 1.0)       # Dark olive green in valleys
    col_scale_base = (0.92, 0.55, 0.06, 1.0)    # Warm golden-yellow
    col_scale_center = (0.98, 0.72, 0.12, 1.0)  # Bright golden center peak
    col_spine_dark = (0.20, 0.10, 0.04, 1.0)    # Dark brown spine tip
    
    col_leaf_base = (0.35, 0.45, 0.28, 1.0)     # Pale sage green base
    col_leaf_body = (0.12, 0.26, 0.20, 1.0)     # Blue-gray green blade
    col_leaf_tip = (0.25, 0.32, 0.16, 1.0)      # Slightly warm green tip

    # ---------------------------------------------------------
    # 1. Pineapple Body (Phyllotaxis Diamond Grid)
    # ---------------------------------------------------------
    N_rows = 22
    N_cols = 13  # Fibonacci spiral count
    
    grid_verts = []
    
    for r in range(N_rows + 1):
        row_verts = []
        z_norm = r / N_rows
        z = -1.15 + 2.30 * z_norm
        r_val = fruit_radius(z_norm)
        
        # Fibonacci spiral angle offset per row
        row_angle_offset = r * (8.0 / 13.0) * 2.0 * math.pi
        
        for c in range(N_cols):
            angle = (c / N_cols) * 2.0 * math.pi + row_angle_offset
            x = r_val * math.cos(angle)
            y = r_val * math.sin(angle)
            
            v = bm.verts.new((x, y, z))
            row_verts.append(v)
            
        grid_verts.append(row_verts)

    v_bottom = bm.verts.new((0.0, 0.0, -1.18))
    v_top = bm.verts.new((0.0, 0.0, 1.18))

    scale_faces_info = []
    for r in range(N_rows):
        for c in range(N_cols):
            c_next = (c + 1) % N_cols
            v0 = grid_verts[r][c]
            v1 = grid_verts[r][c_next]
            v2 = grid_verts[r+1][c_next]
            v3 = grid_verts[r+1][c]
            
            face = bm.faces.new((v0, v1, v2, v3))
            scale_faces_info.append((r, face))

    # Bottom and top caps
    for c in range(N_cols):
        c_next = (c + 1) % N_cols
        f_bot = bm.faces.new((v_bottom, grid_verts[0][c_next], grid_verts[0][c]))
        f_top = bm.faces.new((v_top, grid_verts[N_rows][c], grid_verts[N_rows][c_next]))
        for f in (f_bot, f_top):
            for lp in f.loops:
                lp[color_layer] = col_crevice

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # ---------------------------------------------------------
    # 2. Detail Scales (Insetting, Raised Center Pyramid, Spines)
    # ---------------------------------------------------------
    for r, face in scale_faces_info:
        z_norm = r / N_rows
        
        # Color original perimeter crevice
        for lp in face.loops:
            lp[color_layer] = col_crevice

        # Inset face to form valley rim
        inset_res = bmesh.ops.inset_individual(
            bm, 
            faces=[face], 
            thickness=0.032, 
            use_even_offset=True
        )
        inner_faces = inset_res.get('faces', [])

        if not inner_faces:
            continue

        inner_face = inner_faces[0]
        center = inner_face.calc_center_median()
        normal = inner_face.normal.copy().normalized()

        # Raised scale apex calculation
        outward_offset = 0.065 * (0.8 + 0.4 * math.sin(math.pi * z_norm))
        upward_offset = 0.015
        apex_co = center + normal * outward_offset + Vector((0, 0, upward_offset))

        loop_verts = [lp.vert for lp in inner_face.loops]
        n_lv = len(loop_verts)

        # Create central apex vertex
        v_apex = bm.verts.new(apex_co)

        # Build pyramid faces connecting inner rim to apex
        for i in range(n_lv):
            v0 = loop_verts[i]
            v1 = loop_verts[(i + 1) % n_lv]
            tri = bm.faces.new((v0, v1, v_apex))

            for lp in tri.loops:
                if lp.vert == v_apex:
                    lp[color_layer] = col_scale_center
                else:
                    lp[color_layer] = col_scale_base

        # Remove inner flat quad face
        bm.faces.remove(inner_face)

        # Add protruding dark spine tips on lower/middle scales
        if z_norm < 0.65:
            spine_dir = (normal * 0.4 + Vector((0, 0, -0.7))).normalized()
            spine_length = 0.04 * (1.0 - z_norm * 0.8)
            spine_co = apex_co + spine_dir * spine_length
            
            v_spine = bm.verts.new(spine_co)
            # Create a small sharp spine triangle flap at bottom of scale
            v_low1 = loop_verts[0]
            v_low2 = loop_verts[1]
            sp_tri = bm.faces.new((v_low1, v_low2, v_spine))
            for lp in sp_tri.loops:
                lp[color_layer] = col_spine_dark

    # ---------------------------------------------------------
    # 3. Crown Rosette (Sword-shaped Leaves)
    # ---------------------------------------------------------
    N_leaves = 70
    golden_angle = 137.50776 * (math.pi / 180.0)

    for k in range(N_leaves):
        t = k / float(N_leaves)  # 0: center/inner, 1: outer/bottom of crown
        
        angle = k * golden_angle
        r_base = 0.02 + 0.20 * (t ** 0.6)
        z_base = 1.08 + 0.12 * ((1.0 - t) ** 0.5)

        base_pos = Vector((r_base * math.cos(angle), r_base * math.sin(angle), z_base))
        dir_xy = Vector((math.cos(angle), math.sin(angle), 0.0))
        
        tilt_deg = 10.0 + 68.0 * (t ** 0.75)
        tilt_rad = math.radians(tilt_deg)

        leaf_len = 0.42 + 0.68 * math.sin(math.pi * (t ** 0.65))
        w_max = 0.042 + 0.032 * t
        
        S_segments = 9
        prev_cross = None

        for s in range(S_segments + 1):
            u = s / float(S_segments)  # 0 at base, 1 at tip
            
            cur_tilt = tilt_rad + math.radians(22.0 * (u ** 1.3) * (0.3 + 0.7 * t))
            dist = u * leaf_len
            
            arc_pos = base_pos + Vector((
                dir_xy.x * math.sin(cur_tilt) * dist,
                dir_xy.y * math.sin(cur_tilt) * dist,
                math.cos(cur_tilt) * dist
            ))

            # Width profile
            if u < 0.2:
                w = w_max * (0.45 + 0.55 * (u / 0.2))
            else:
                w = w_max * ((1.0 - u) / 0.8) ** 0.75
            w = max(w, 0.001)

            binormal = Vector((-dir_xy.y, dir_xy.x, 0.0)).normalized()
            leaf_normal = Vector((
                -dir_xy.x * math.cos(cur_tilt),
                -dir_xy.y * math.cos(cur_tilt),
                math.sin(cur_tilt)
            )).normalized()

            # Leaf color gradient
            if u < 0.15:
                col_curr = col_leaf_base
            elif u > 0.82:
                col_curr = col_leaf_tip
            else:
                col_curr = col_leaf_body

            # 3D Cross-section points (diamond shape for solid volume leaf)
            h_v = 0.22 * w   # top V-shape height
            h_k = 0.28 * w   # bottom keel depth

            p_tc = arc_pos + leaf_normal * h_v
            p_l  = arc_pos + binormal * (w * 0.5)
            p_r  = arc_pos - binormal * (w * 0.5)
            p_bc = arc_pos - leaf_normal * h_k

            if s < S_segments:
                v_tc = bm.verts.new(p_tc)
                v_l  = bm.verts.new(p_l)
                v_r  = bm.verts.new(p_r)
                v_bc = bm.verts.new(p_bc)
                curr_cross = (v_l, v_tc, v_r, v_bc)

                # Cap leaf base
                if s == 0:
                    f_base = bm.faces.new((v_l, v_tc, v_r, v_bc))
                    for lp in f_base.loops:
                        lp[color_layer] = col_curr
            else:
                # Tip vertex closing the leaf
                v_tip = bm.verts.new(arc_pos)
                curr_cross = v_tip

            if prev_cross:
                if s < S_segments:
                    p_l0, p_tc0, p_r0, p_bc0 = prev_cross
                    c_l1, c_tc1, c_r1, c_bc1 = curr_cross

                    f1 = bm.faces.new((p_l0, c_l1, c_tc1, p_tc0))
                    f2 = bm.faces.new((p_tc0, c_tc1, c_r1, p_r0))
                    f3 = bm.faces.new((p_r0, c_r1, c_bc1, p_bc0))
                    f4 = bm.faces.new((p_bc0, c_bc1, c_l1, p_l0))

                    for f in (f1, f2, f3, f4):
                        for lp in f.loops:
                            lp[color_layer] = col_curr
                else:
                    # Closing to tip vertex
                    p_l0, p_tc0, p_r0, p_bc0 = prev_cross
                    v_tip = curr_cross

                    f1 = bm.faces.new((p_l0, v_tip, p_tc0))
                    f2 = bm.faces.new((p_tc0, v_tip, p_r0))
                    f3 = bm.faces.new((p_r0, v_tip, p_bc0))
                    f4 = bm.faces.new((p_bc0, v_tip, p_l0))

                    for f in (f1, f2, f3, f4):
                        for lp in f.loops:
                            lp[color_layer] = col_curr

            prev_cross = curr_cross

    bm.normal_update()
    
    mesh = bpy.data.meshes.new("PineappleMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return mesh

# ---------------------------------------------------------
# Object Creation & Material Setup
# ---------------------------------------------------------

pineapple_mesh = build_pineapple()
pineapple_obj = bpy.data.objects.new("Pineapple", pineapple_mesh)
bpy.context.collection.objects.link(pineapple_obj)

# Smooth shading
for poly in pineapple_mesh.polygons:
    poly.use_smooth = True

# Procedural Vertex-Color Material
mat = bpy.data.materials.new(name="Pineapple_Material")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_attr = nodes.new(type='ShaderNodeAttribute')

node_attr.attribute_name = "Color"

if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.35
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.04

links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

pineapple_obj.data.materials.append(mat)

# Ensure object is selected and active at origin
pineapple_obj.location = (0, 0, 0)
pineapple_obj.select_set(True)
bpy.context.view_layer.objects.active = pineapple_obj
