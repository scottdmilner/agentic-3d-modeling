import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing scene objects and data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# Color utilities and constants
COLOR_BASE = (0.025, 0.09, 0.02, 1.0)       # Dark forest green at stem base
COLOR_MID  = (0.100, 0.32, 0.06, 1.0)       # Rich foliage green at middle
COLOR_TOP  = (0.520, 0.72, 0.16, 1.0)       # Bright yellow-green at tips
COLOR_FLW  = (0.650, 0.76, 0.28, 1.0)       # Light chartreuse flower tepals
COLOR_STAM = (0.800, 0.85, 0.20, 1.0)       # Bright pollen yellow

def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(c1[i] + (c2[i] - c1[i]) * t for i in range(4))

def get_height_color(z, total_height=1.35):
    t = max(0.0, min(1.0, z / total_height))
    if t < 0.5:
        return lerp_color(COLOR_BASE, COLOR_MID, t / 0.5)
    else:
        return lerp_color(COLOR_MID, COLOR_TOP, (t - 0.5) / 0.5)

# Stem path and radius functions
TOTAL_HEIGHT = 1.35

def get_stem_center(z):
    t = z / TOTAL_HEIGHT
    x = 0.014 * math.sin(math.pi * t)
    y = 0.008 * (1.0 - math.cos(math.pi * t))
    return Vector((x, y, z))

def get_stem_radius(z):
    t = z / TOTAL_HEIGHT
    return 0.022 * (1.0 - 0.80 * (t ** 0.85))

# Create BMesh
bm = bmesh.new()
color_layer = bm.loops.layers.color.new("Color")

# 1. BUILD CENTRAL STEM
RING_COUNT = 64
SEG_COUNT = 16

stem_rings = []
for i in range(RING_COUNT + 1):
    z = (i / RING_COUNT) * TOTAL_HEIGHT
    center = get_stem_center(z)
    radius = get_stem_radius(z)
    
    ring_verts = []
    for j in range(SEG_COUNT):
        phi = j * (2.0 * math.pi / SEG_COUNT)
        # Subtle 16-ribbing along stem length
        r_rib = radius * (1.0 + 0.035 * math.cos(16.0 * phi))
        v_pos = center + Vector((r_rib * math.cos(phi), r_rib * math.sin(phi), 0.0))
        vert = bm.verts.new(v_pos)
        ring_verts.append(vert)
    stem_rings.append((z, ring_verts))

# Connect stem rings into faces
for i in range(RING_COUNT):
    z_mid = (stem_rings[i][0] + stem_rings[i+1][0]) * 0.5
    col = get_height_color(z_mid)
    r1 = stem_rings[i][1]
    r2 = stem_rings[i+1][1]
    for j in range(SEG_COUNT):
        j_next = (j + 1) % SEG_COUNT
        face = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
        face.smooth = True
        for loop in face.loops:
            loop[color_layer] = col

# Cap stem bottom
bottom_face = bm.faces.new(stem_rings[0][1][::-1])
bottom_face.smooth = True
for loop in bottom_face.loops:
    loop[color_layer] = COLOR_BASE

# 2. BUILD LARGE BASAL LEAF SHEATHS
BASAL_LEAF_COUNT = 4
for b_idx in range(BASAL_LEAF_COUNT):
    z_base = 0.02 + b_idx * 0.035
    angle_base = b_idx * (2.0 * math.pi / BASAL_LEAF_COUNT) + 0.3
    stem_c = get_stem_center(z_base)
    stem_r = get_stem_radius(z_base)
    
    rows, cols = 8, 6
    leaf_grid = []
    for r in range(rows + 1):
        v_norm = r / float(rows)
        row_verts = []
        for c in range(cols + 1):
            u_norm = (c / float(cols)) - 0.5
            
            # Pleated accordian pattern typical of Veratrum leaves
            pleat = 0.004 * math.sin(u_norm * math.pi * 10.0) * (1.0 - v_norm * 0.5)
            w_profile = math.sin(math.pi * (v_norm ** 0.6)) * 0.065 * (1.0 - 0.3 * v_norm)
            
            out_rad = stem_r + v_norm * 0.08 + math.sin(v_norm * math.pi) * 0.04
            z_pos = z_base + v_norm * 0.28
            
            ang = angle_base + u_norm * (w_profile / max(0.01, out_rad))
            x = stem_c.x + (out_rad + pleat) * math.cos(ang)
            y = stem_c.y + (out_rad + pleat) * math.sin(ang)
            
            vert = bm.verts.new(Vector((x, y, z_pos)))
            row_verts.append(vert)
        leaf_grid.append(row_verts)
        
    for r in range(rows):
        v_mid = (r + 0.5) / float(rows)
        z_mid = z_base + v_mid * 0.28
        col = get_height_color(z_mid)
        for c in range(cols):
            f_verts = [leaf_grid[r][c], leaf_grid[r][c+1], leaf_grid[r+1][c+1], leaf_grid[r+1][c]]
            face = bm.faces.new(f_verts)
            face.smooth = True
            for loop in face.loops:
                loop[color_layer] = col

# 3. BUILD DENSE COLUMNAR BRACTS AND FLOWER BUDS
BRACT_COUNT = 360
GOLDEN_ANGLE = 2.39996323  # Radians (~137.5 degrees)

for i in range(BRACT_COUNT):
    t = i / float(BRACT_COUNT - 1)
    # Height distribution along stalk (dense column)
    z = 0.16 + (TOTAL_HEIGHT - 0.18) * (t ** 0.92)
    angle = i * GOLDEN_ANGLE
    
    stem_c = get_stem_center(z)
    stem_r = get_stem_radius(z)
    
    # Size scale tapering towards apex
    scale = 1.0 - 0.72 * t
    bract_len = 0.075 * scale
    bract_wid = 0.030 * scale
    
    # Orientations
    rad_dir = Vector((math.cos(angle), math.sin(angle), 0.0))
    tan_dir = Vector((-math.sin(angle), math.cos(angle), 0.0))
    up_dir = Vector((0.0, 0.0, 1.0))
    
    # Tilt angle: spreading at base, tightly upright at top
    tilt_deg = math.radians(42.0 * (1.0 - 0.70 * t))
    bract_dir = (rad_dir * math.sin(tilt_deg) + up_dir * math.cos(tilt_deg)).normalized()
    bract_norm = (rad_dir * math.cos(tilt_deg) - up_dir * math.sin(tilt_deg)).normalized()
    
    bract_base = stem_c + rad_dir * (stem_r * 0.85)
    
    # Construct Bract Grid (5 rows x 4 cols)
    bract_rows, bract_cols = 5, 4
    grid_verts = []
    
    for r in range(bract_rows + 1):
        v_norm = r / float(bract_rows)
        row_nodes = []
        
        # Width profile (boat shape tapering to sharp tip)
        w_factor = math.sin(math.pi * (v_norm ** 0.65)) if r < bract_rows else 0.0
        
        for c in range(bract_cols + 1):
            if r == bract_rows and c > 0:
                # Merge tip to a single vertex
                row_nodes.append(row_nodes[0])
                continue
                
            u_norm = (c / float(bract_cols)) - 0.5
            
            # Curving length axis towards tip
            curved_len_dir = (bract_dir - rad_dir * (0.3 * v_norm * v_norm)).normalized()
            
            p_len = curved_len_dir * (v_norm * bract_len)
            p_wid = tan_dir * (u_norm * bract_wid * w_factor)
            
            # Cupping depth & outer midrib keel
            cup_depth = 0.24 * bract_wid * (1.0 - 4.0 * u_norm * u_norm) * math.sin(math.pi * v_norm)
            keel_ridge = 0.08 * bract_wid * (1.0 - 2.0 * abs(u_norm)) * (1.0 - v_norm)
            p_depth = bract_norm * (cup_depth - keel_ridge)
            
            pos = bract_base + p_len + p_wid + p_depth
            vert = bm.verts.new(pos)
            row_nodes.append(vert)
            
        grid_verts.append(row_nodes)
        
    # Create bract faces & assign vertex colors
    base_h_col = get_height_color(z)
    tip_highlight = lerp_color(base_h_col, COLOR_TOP, 0.45)
    
    for r in range(bract_rows):
        v_mid = (r + 0.5) / float(bract_rows)
        face_col = lerp_color(base_h_col, tip_highlight, v_mid)
        
        for c in range(bract_cols):
            v0 = grid_verts[r][c]
            v1 = grid_verts[r][c+1]
            v2 = grid_verts[r+1][c+1]
            v3 = grid_verts[r+1][c]
            
            if v2 == v3: # Triangle at tip
                f_verts = [v0, v1, v2]
            else:
                f_verts = [v0, v1, v2, v3]
                
            face = bm.faces.new(f_verts)
            face.smooth = True
            for loop in face.loops:
                loop[color_layer] = face_col

    # 4. BUILD SMALL INNER FLOWER/BUD IN AXIL
    flw_scale = scale * 0.85
    flw_center = bract_base + bract_dir * (0.008 * flw_scale) + up_dir * 0.002
    
    # 6 Star-shaped Tepals per flower
    TEPAL_COUNT = 6
    tepal_len = 0.012 * flw_scale
    tepal_wid = 0.004 * flw_scale
    
    flw_center_v = bm.verts.new(flw_center)
    
    for t_idx in range(TEPAL_COUNT):
        t_ang = t_idx * (2.0 * math.pi / TEPAL_COUNT) + (i * 0.5)
        t_dir = (tan_dir * math.cos(t_ang) + (bract_dir + up_dir * 0.5).normalized() * math.sin(t_ang)).normalized()
        t_side = Vector((-t_dir.y, t_dir.x, 0.0)).normalized() * (tepal_wid * 0.5)
        
        v_tip = bm.verts.new(flw_center + t_dir * tepal_len + bract_norm * 0.002)
        v_l   = bm.verts.new(flw_center + t_dir * (tepal_len * 0.4) + t_side)
        v_r   = bm.verts.new(flw_center + t_dir * (tepal_len * 0.4) - t_side)
        
        f1 = bm.faces.new([flw_center_v, v_l, v_tip])
        f2 = bm.faces.new([flw_center_v, v_tip, v_r])
        
        flw_col = lerp_color(get_height_color(z), COLOR_FLW, 0.65)
        for f in (f1, f2):
            f.smooth = True
            for loop in f.loops:
                loop[color_layer] = flw_col

    # Center Stamen Node
    stamen_v = bm.verts.new(flw_center + bract_norm * 0.003)
    stamen_col = COLOR_STAM
    # Create small apex cluster for stamen
    for t_idx in range(3):
        a1 = t_idx * 2.094
        a2 = (t_idx + 1) * 2.094
        p1 = flw_center + Vector((math.cos(a1), math.sin(a1), 0.2)).normalized() * 0.002
        p2 = flw_center + Vector((math.cos(a2), math.sin(a2), 0.2)).normalized() * 0.002
        vp1 = bm.verts.new(p1)
        vp2 = bm.verts.new(p2)
        sf = bm.faces.new([stamen_v, vp1, vp2])
        sf.smooth = True
        for loop in sf.loops:
            loop[color_layer] = stamen_col

# Finalize Mesh Topology & Normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

mesh = bpy.data.meshes.new("Veratrum_Mesh")
bm.to_mesh(mesh)
bm.free()

stalk_obj = bpy.data.objects.new("Veratrum_Stalk", mesh)
bpy.context.collection.objects.link(stalk_obj)

# Set up Procedural Shader with Vertex Color Attribute
mat = bpy.data.materials.new(name="Veratrum_Material")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new('ShaderNodeOutputMaterial')
node_out.location = (300, 0)

node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
node_bsdf.location = (0, 0)
node_bsdf.inputs['Roughness'].default_value = 0.35

if 'Specular IOR Level' in node_bsdf.inputs:
    node_bsdf.inputs['Specular IOR Level'].default_value = 0.4
elif 'Specular' in node_bsdf.inputs:
    node_bsdf.inputs['Specular'].default_value = 0.4

node_attr = nodes.new('ShaderNodeAttribute')
node_attr.location = (-300, 0)
node_attr.attribute_name = "Color"

links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

stalk_obj.data.materials.append(mat)

# Select and activate output geometry
bpy.context.view_layer.objects.active = stalk_obj
stalk_obj.select_set(True)
