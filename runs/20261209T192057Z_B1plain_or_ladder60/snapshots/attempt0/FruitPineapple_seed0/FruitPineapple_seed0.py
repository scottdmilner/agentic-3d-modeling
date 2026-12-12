import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

# Clear existing objects in the scene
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
    """Returns the radius profile of the pineapple body for z_norm in [0, 1]."""
    if z_norm < 0.0 or z_norm > 1.0:
        return 0.0
    # Plump oval profile, widest slightly below middle (z_norm ~ 0.45)
    shape = math.sin(math.pi * (z_norm ** 0.85)) ** 0.6
    return 0.85 * shape

def create_pineapple_mesh():
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")

    # ---------------------------------------------------------
    # 1. Create Fruit Body (Diamond Grid / Phyllotaxis Spiral)
    # ---------------------------------------------------------
    N_rows = 22
    N_cols = 13  # Fibonacci number for authentic pineapple spiral grid
    
    grid_verts = []
    
    # Generate grid vertices
    for r in range(N_rows + 1):
        row_verts = []
        z_norm = r / N_rows
        z = -1.15 + 2.3 * z_norm
        r_val = fruit_radius(z_norm)
        
        # Fibonacci spiral offset per row
        row_angle_offset = r * (8.0 / 13.0) * 2.0 * math.pi
        
        for c in range(N_cols):
            angle = (c / N_cols) * 2.0 * math.pi + row_angle_offset
            x = r_val * math.cos(angle)
            y = r_val * math.sin(angle)
            
            v = bm.verts.new((x, y, z))
            row_verts.append(v)
            
        grid_verts.append(row_verts)

    # Bottom cap vertex
    v_bottom = bm.verts.new((0.0, 0.0, -1.18))
    # Top cap vertex (neck for crown)
    v_top = bm.verts.new((0.0, 0.0, 1.18))

    # Create quad faces for the body grid
    scale_faces = []
    for r in range(N_rows):
        for c in range(N_cols):
            c_next = (c + 1) % N_cols
            v0 = grid_verts[r][c]
            v1 = grid_verts[r][c_next]
            v2 = grid_verts[r+1][c_next]
            v3 = grid_verts[r+1][c]
            
            face = bm.faces.new((v0, v1, v2, v3))
            scale_faces.append((r, face))

    # Close bottom and top caps with triangles
    for c in range(N_cols):
        c_next = (c + 1) % N_cols
        bm.faces.new((v_bottom, grid_verts[0][c_next], grid_verts[0][c]))
        bm.faces.new((v_top, grid_verts[N_rows][c], grid_verts[N_rows][c_next]))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # ---------------------------------------------------------
    # 2. Detail Scale Fruitlets (Insetting, Poking, Spine Tips)
    # ---------------------------------------------------------
    # Define colors (RGBA)
    color_crevice = (0.28, 0.38, 0.10, 1.0)       # Greenish tint in valleys
    color_scale_base = (0.92, 0.58, 0.08, 1.0)    # Warm golden-yellow
    color_scale_center = (0.98, 0.68, 0.10, 1.0)  # Bright golden center
    color_spine_dark = (0.22, 0.12, 0.04, 1.0)    # Dark brownish spine tip

    for r, face in scale_faces:
        center = face.calc_center_median()
        normal = face.normal.copy().normalized()
        z_norm = r / N_rows

        # Step A: Inset individual face to form scale boundaries (valleys)
        inset_res = bmesh.ops.inset_individual(
            bm, 
            faces=[face], 
            thickness=0.032, 
            use_even_offset=True
        )
        inner_faces = inset_res['faces']

        # Apply valley green color to perimeter loops
        for loop in face.loops:
            loop[color_layer] = color_crevice

        if not inner_faces:
            continue

        inner_face = inner_faces[0]

        # Step B: Poke inner face to create raised central pyramid
        poke_res = bmesh.ops.poke(bm, faces=[inner_face])
        poked_face_list = poke_res['faces']
        v_peak = poke_res['poke_vertex']

        # Offset center peak outward and slightly upward for realistic scale overlap
        outward_offset = 0.065 * (0.8 + 0.4 * math.sin(math.pi * z_norm))
        upward_offset = 0.015
        v_peak.co += normal * outward_offset + Vector((0, 0, upward_offset))

        # Color the scale facets
        for pf in poked_face_list:
            for loop in pf.loops:
                if loop.vert == v_peak:
                    loop[color_layer] = color_scale_center
                else:
                    loop[color_layer] = color_scale_base

        # Step C: Add protruding spine tips (especially visible at lower scales)
        # Scale spine probability/length based on lower position
        if z_norm < 0.85:
            spine_dir = (normal + Vector((0, 0, -0.4))).normalized()
            spine_length = 0.035 if z_norm < 0.45 else 0.02

            # Extrude tiny spike from peak vertex
            ext_res = bmesh.ops.extrude_vert_connect(bm, verts=[v_peak])
            v_spine = None
            for e in ext_res['edges']:
                for v in e.verts:
                    if v != v_peak:
                        v_spine = v
                        break

            if v_spine:
                v_spine.co = v_peak.co + spine_dir * spine_length
                # Color spine tip dark brown/gold
                for e in v_spine.link_edges:
                    for pf in e.link_faces:
                        for loop in pf.loops:
                            if loop.vert == v_spine:
                                loop[color_layer] = color_spine_dark

    # Color remaining cap loops
    for face in bm.faces:
        if not face.loops[0][color_layer][0]: # check if uncolored
            for loop in face.loops:
                loop[color_layer] = color_crevice

    # ---------------------------------------------------------
    # 3. Create Crown Rosette Leaves
    # ---------------------------------------------------------
    N_leaves = 75
    golden_angle = 137.50776 * (math.pi / 180.0)

    color_leaf_base = (0.35, 0.45, 0.30, 1.0)   # Pale sage green base
    color_leaf_body = (0.12, 0.28, 0.22, 1.0)   # Blue-gray green blade
    color_leaf_tip = (0.28, 0.35, 0.18, 1.0)    # Slightly warmer green tip

    for k in range(N_leaves):
        t = k / float(N_leaves)  # 0: inner/center, 1: outer/bottom of crown
        
        # Spiral placement
        angle = k * golden_angle
        r_base = 0.02 + 0.22 * (t ** 0.6)
        z_base = 1.08 + 0.12 * ((1.0 - t) ** 0.5)

        base_pos = Vector((r_base * math.cos(angle), r_base * math.sin(angle), z_base))
        
        # Leaf direction and outward tilt
        dir_xy = Vector((math.cos(angle), math.sin(angle), 0.0))
        # Inner leaves stand up (~15 deg), outer leaves bend widely (~75 deg)
        tilt_deg = 12.0 + 63.0 * (t ** 0.8)
        tilt_rad = math.radians(tilt_deg)

        # Leaf dimensions
        leaf_len = 0.45 + 0.70 * math.sin(math.pi * (t ** 0.7))
        w_max = 0.05 + 0.035 * t
        
        S_segments = 10
        prev_verts = None

        for s in range(S_segments + 1):
            u = s / float(S_segments)  # 0 at base, 1 at tip
            
            # Additional outward drooping along leaf length
            cur_tilt = tilt_rad + math.radians(25.0 * (u ** 1.3) * (0.3 + 0.7 * t))
            
            # Position along leaf curve arc
            dist = u * leaf_len
            arc_pos = base_pos + Vector((
                dir_xy.x * math.sin(cur_tilt) * dist,
                dir_xy.y * math.sin(cur_tilt) * dist,
                math.cos(cur_tilt) * dist
            ))

            # Width profile (narrow base, wide middle, sharp tip)
            if u < 0.2:
                w = w_max * (0.4 + 0.6 * (u / 0.2))
            else:
                w = w_max * ((1.0 - u) / 0.8) ** 0.8
            w = max(w, 0.001)

            # Binormal for leaf width
            binormal = Vector((-dir_xy.y, dir_xy.x, 0.0)).normalized()
            # Normal for leaf curvature/v-shape depth
            leaf_normal = Vector((
                -dir_xy.x * math.cos(cur_tilt),
                -dir_xy.y * math.cos(cur_tilt),
                math.sin(cur_tilt)
            )).normalized()

            # V-shaped cross section depth
            v_depth = 0.015 * (1.0 - u) * (w / w_max)

            # Create cross-section vertices: Left, Center (crease), Right
            p_center = arc_pos
            p_left = arc_pos + binormal * (w * 0.5) + leaf_normal * v_depth
            p_right = arc_pos - binormal * (w * 0.5) + leaf_normal * v_depth

            v_c = bm.verts.new(p_center)
            v_l = bm.verts.new(p_left)
            v_r = bm.verts.new(p_right)

            curr_verts = (v_l, v_c, v_r)

            # Interpolate leaf vertex colors
            if u < 0.15:
                col = color_leaf_base
            elif u > 0.82:
                col = color_leaf_tip
            else:
                col = color_leaf_body

            if prev_verts:
                # Quads for left and right halves of the sword leaf
                f1 = bm.faces.new((prev_verts[0], curr_verts[0], curr_verts[1], prev_verts[1]))
                f2 = bm.faces.new((prev_verts[1], curr_verts[1], curr_verts[2], prev_verts[2]))

                for f in (f1, f2):
                    for loop in f.loops:
                        loop[color_layer] = col

            prev_verts = curr_verts

    # Finalize BMesh geometry
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("PineappleMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return mesh

# ---------------------------------------------------------
# Build Object & Materials
# ---------------------------------------------------------

pineapple_mesh = create_pineapple_mesh()
pineapple_obj = bpy.data.objects.new("Pineapple", pineapple_mesh)
bpy.context.collection.objects.link(pineapple_obj)

# Set smooth shading
for poly in pineapple_mesh.polygons:
    poly.use_smooth = True

# Create Procedural Material using Vertex Colors
mat = bpy.data.materials.new(name="Pineapple_Material")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_attr = nodes.new(type='ShaderNodeAttribute')

node_attr.attribute_name = "Color"
node_bsdf.inputs['Roughness'].default_value = 0.38
node_bsdf.inputs['Subsurface Weight'].default_value = 0.05 if 'Subsurface Weight' in node_bsdf.inputs else 0.0

links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

pineapple_obj.data.materials.append(mat)

# Position object cleanly at origin
pineapple_obj.location = (0, 0, 0)
pineapple_obj.select_set(True)
bpy.context.view_layer.objects.active = pineapple_obj