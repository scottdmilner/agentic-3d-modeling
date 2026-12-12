import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_material(name, color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = color
    if mat.node_tree:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Roughness"].default_value = roughness
            bsdf.inputs["Metallic"].default_value = metallic
    return mat

def build_frame_mesh(w, h, profile):
    bm = bmesh.new()
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    
    vert_grid = []
    for cx, cy in corners:
        row = []
        for dx, z in profile:
            px = cx * (w + dx)
            py = cy * (h + dx)
            pz = z
            v = bm.verts.new((px, py, pz))
            row.append(v)
        vert_grid.append(row)
        
    num_p = len(profile)
    for c in range(4):
        next_c = (c + 1) % 4
        for k in range(num_p):
            next_k = (k + 1) % num_p
            v1 = vert_grid[c][k]
            v2 = vert_grid[next_c][k]
            v3 = vert_grid[next_c][next_k]
            v4 = vert_grid[c][next_k]
            bm.faces.new((v1, v2, v3, v4))
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Frame_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_canvas_base_mesh(cw, ch, cd, z_min):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    z_max = z_min + cd
    for v in bm.verts:
        v.co.x *= cw
        v.co.y *= ch
        v.co.z = z_min + (v.co.z + 0.5) * cd
        
    top_edges = [e for e in bm.edges if all(abs(v.co.z - z_max) < 1e-4 for v in e.verts)]
    if top_edges:
        bmesh.ops.bevel(bm, geom=top_edges, offset=0.003, segments=2, profile=0.5)
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Canvas_Base_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_organic_patch_mesh(center_x, center_y, r0, harmonics, scale_xy, rot_angle, z_base, thickness, num_pts=64):
    bm = bmesh.new()
    cos_rot = math.cos(rot_angle)
    sin_rot = math.sin(rot_angle)
    
    verts_2d = []
    for i in range(num_pts):
        theta = 2.0 * math.pi * i / num_pts
        r = r0
        for amp, freq, phase in harmonics:
            r += r0 * amp * math.cos(freq * theta + phase)
        r = max(0.015, r)
        
        lx = r * math.cos(theta) * scale_xy[0]
        ly = r * math.sin(theta) * scale_xy[1]
        
        wx = center_x + lx * cos_rot - ly * sin_rot
        wy = center_y + lx * sin_rot + ly * cos_rot
        verts_2d.append((wx, wy))
        
    bottom_verts = [bm.verts.new((x, y, z_base)) for x, y in verts_2d]
    bm.verts.ensure_lookup_table()
    
    try:
        bottom_face = bm.faces.new(bottom_verts)
    except:
        bm.free()
        return None
        
    res = bmesh.ops.extrude_face_region(bm, geom=[bottom_face])
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    
    for v in extruded_verts:
        v.co.z += thickness
        
    top_z = z_base + thickness
    top_edges = [e for e in bm.edges if all(abs(v.co.z - top_z) < 1e-4 for v in e.verts)]
    if top_edges:
        bmesh.ops.bevel(bm, geom=top_edges, offset=0.0008, segments=2)
        
    for f in bm.faces:
        f.smooth = True
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Organic_Patch")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_rect_block_mesh(center_x, center_y, width, height, z_base, thickness, rotation=0.05):
    bm = bmesh.new()
    hw, hh = width / 2.0, height / 2.0
    local_corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
    cos_r, sin_r = math.cos(rotation), math.sin(rotation)
    
    verts_bottom = []
    for lx, ly in local_corners:
        wx = center_x + lx * cos_r - ly * sin_r
        wy = center_y + lx * sin_r + ly * cos_r
        verts_bottom.append(bm.verts.new((wx, wy, z_base)))
        
    bottom_face = bm.faces.new(verts_bottom)
    res = bmesh.ops.extrude_face_region(bm, geom=[bottom_face])
    for v in res['geom']:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z += thickness
            
    top_z = z_base + thickness
    top_edges = [e for e in bm.edges if all(abs(v.co.z - top_z) < 1e-4 for v in e.verts)]
    if top_edges:
        bmesh.ops.bevel(bm, geom=top_edges, offset=0.0015, segments=2)
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Rect_Block")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_stretcher_bars_mesh(cw=0.35, ch=0.45, bar_w=0.035, bar_d=0.014, z_pos=0.006):
    bm = bmesh.new()
    for sy in [-ch + bar_w/2, ch - bar_w/2]:
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res['verts']:
            v.co.x *= (cw - 0.002)
            v.co.y *= (bar_w / 2.0)
            v.co.z = z_pos + (v.co.z + 0.5) * bar_d
            v.co.y += sy

    for sx in [-cw + bar_w/2, cw - bar_w/2]:
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res['verts']:
            v.co.x *= (bar_w / 2.0)
            v.co.y *= (ch - bar_w - 0.002)
            v.co.z = z_pos + (v.co.z + 0.5) * bar_d
            v.co.x += sx
            
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']:
        v.co.x *= (cw - bar_w)
        v.co.y *= (bar_w * 0.8 / 2.0)
        v.co.z = z_pos + (v.co.z + 0.5) * (bar_d * 0.85)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Stretcher_Bars")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_sawtooth_hanger_mesh():
    bm = bmesh.new()
    width, height, depth = 0.065, 0.014, 0.0015
    num_teeth = 7
    hw, hh = width / 2.0, height / 2.0
    
    pts = [(hw, hh), (-hw, hh), (-hw, -hh)]
    teeth_start_x = -hw + 0.010
    teeth_end_x = hw - 0.010
    tooth_w = (teeth_end_x - teeth_start_x) / num_teeth
    
    pts.append((teeth_start_x, -hh))
    for i in range(num_teeth):
        x0 = teeth_start_x + i * tooth_w
        x_mid = x0 + tooth_w * 0.5
        x1 = x0 + tooth_w
        pts.append((x_mid, -hh + 0.004))
        pts.append((x1, -hh))
        
    pts.append((hw, -hh))
    
    verts_front = [bm.verts.new((x, y, depth)) for x, y in pts]
    face_front = bm.faces.new(verts_front)
    
    res = bmesh.ops.extrude_face_region(bm, geom=[face_front])
    for v in res['geom']:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z = 0.0
            
    for rx in [-hw + 0.005, hw - 0.005]:
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            radius1=0.002,
            radius2=0.002,
            depth=0.0025,
            segments=12,
            matrix=Matrix.Translation((rx, hh * 0.2, depth * 0.5))
        )
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Sawtooth_Hanger")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_dring_mesh():
    bm = bmesh.new()
    res1 = bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.008
        v.co.y *= 0.020
        v.co.z *= 0.002
    
    bmesh.ops.create_uvsphere(
        bm,
        u_segments=12,
        v_segments=8,
        radius=0.006,
        matrix=Matrix.Translation((0, -0.010, 0.003))
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("D_Ring")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_hanging_wire_mesh(p1, p2, sag=0.07, radius=0.0012, num_steps=24, num_sides=8):
    bm = bmesh.new()
    path_verts = []
    for i in range(num_steps + 1):
        t = i / num_steps
        x = p1[0] + t * (p2[0] - p1[0])
        y = p1[1] + t * (p2[1] - p1[1]) - 4.0 * sag * t * (1.0 - t)
        z = p1[2] + t * (p2[2] - p1[2]) + 0.003 * math.sin(math.pi * t)
        path_verts.append(Vector((x, y, z)))
        
    rings = []
    for i, pt in enumerate(path_verts):
        if i == 0:
            tangent = (path_verts[1] - path_verts[0]).normalized()
        elif i == len(path_verts) - 1:
            tangent = (path_verts[-1] - path_verts[-2]).normalized()
        else:
            tangent = (path_verts[i+1] - path_verts[i-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((0, 1, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring = []
        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * radius
            v = bm.verts.new(pt + offset)
            ring.append(v)
        rings.append(ring)
        
    for i in range(num_steps):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(num_sides):
            next_s = (s + 1) % num_sides
            bm.faces.new((r1[s], r2[s], r2[next_s], r1[next_s]))
            
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Wire_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_bumpers_mesh():
    bm = bmesh.new()
    for bx in [-0.32, 0.32]:
        by = -0.42
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            radius1=0.007,
            radius2=0.007,
            depth=0.005,
            segments=16,
            matrix=Matrix.Translation((bx, by, -0.0025))
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Bumpers")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_object(mesh, name, material=None):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    return obj

def main():
    reset_scene()
    
    mat_frame = create_material("Wood_Frame", (0.76, 0.60, 0.42, 1.0), roughness=0.45)
    mat_canvas = create_material("Canvas_Teal", (0.58, 0.75, 0.76, 1.0), roughness=0.85)
    mat_orange = create_material("Orange_Block", (0.86, 0.46, 0.20, 1.0), roughness=0.6)
    mat_green_dark = create_material("Olive_Dark", (0.24, 0.34, 0.16, 1.0), roughness=0.65)
    mat_green_bright = create_material("Olive_Bright", (0.36, 0.48, 0.20, 1.0), roughness=0.65)
    mat_green_sage = create_material("Green_Sage", (0.45, 0.56, 0.40, 1.0), roughness=0.7)
    mat_green_med = create_material("Olive_Medium", (0.30, 0.42, 0.22, 1.0), roughness=0.65)
    mat_metal = create_material("Metal_Brass", (0.7, 0.65, 0.5, 1.0), metallic=0.85, roughness=0.3)
    mat_stretcher = create_material("Wood_Stretcher", (0.65, 0.50, 0.35, 1.0), roughness=0.6)
    mat_rubber = create_material("Rubber_Bumper", (0.12, 0.12, 0.12, 1.0), roughness=0.8)
    
    frame_profile = [
        (0.000, 0.008),
        (0.008, 0.008),
        (0.008, 0.028),
        (0.012, 0.034),
        (0.016, 0.032),
        (0.018, 0.034),
        (0.034, 0.034),
        (0.038, 0.028),
        (0.038, 0.000),
        (0.000, 0.000),
    ]
    
    w_inner, h_inner = 0.342, 0.442
    
    mesh_frame = build_frame_mesh(w_inner, h_inner, frame_profile)
    obj_frame = create_object(mesh_frame, "Frame", mat_frame)
    
    mesh_canvas = build_canvas_base_mesh(0.35, 0.45, 0.022, 0.006)
    obj_canvas = create_object(mesh_canvas, "Canvas_Base", mat_canvas)
    
    canvas_surface_z = 0.028
    
    mesh_rect = build_rect_block_mesh(0.08, -0.05, 0.20, 0.36, canvas_surface_z, 0.0014, rotation=0.05)
    obj_rect = create_object(mesh_rect, "Orange_Block", mat_orange)
    
    p1_harm = [(0.25, 1, 0.0), (-0.18, 2, 0.5), (0.12, 3, 1.2), (-0.08, 4, 0.3)]
    mesh_p1 = build_organic_patch_mesh(-0.12, 0.18, 0.15, p1_harm, (1.2, 0.85), 0.35, canvas_surface_z, 0.0012)
    obj_p1 = create_object(mesh_p1, "Patch_OliveDark", mat_green_dark)
    
    p2_harm = [(-0.2, 1, 0.2), (0.3, 2, -0.4), (-0.15, 3, 0.8), (0.12, 4, 0.0)]
    mesh_p2 = build_organic_patch_mesh(-0.06, -0.08, 0.13, p2_harm, (1.3, 0.9), -0.6, canvas_surface_z, 0.0016)
    obj_p2 = create_object(mesh_p2, "Patch_OliveBright", mat_green_bright)
    
    p3_harm = [(0.3, 1, 0.0), (0.15, 2, 0.8), (-0.25, 3, -0.5), (0.08, 4, 0.2)]
    mesh_p3 = build_organic_patch_mesh(-0.15, -0.25, 0.11, p3_harm, (0.9, 1.3), 0.25, canvas_surface_z, 0.0010)
    obj_p3 = create_object(mesh_p3, "Patch_GreenSage", mat_green_sage)
    
    p4_harm = [(0.18, 1, 0.4), (-0.25, 2, -0.2), (0.1, 3, 0.5), (-0.15, 4, 0.1)]
    mesh_p4 = build_organic_patch_mesh(0.15, 0.26, 0.09, p4_harm, (1.1, 1.0), -0.2, canvas_surface_z, 0.0014)
    obj_p4 = create_object(mesh_p4, "Patch_OliveMed", mat_green_med)
    
    mesh_stretcher = build_stretcher_bars_mesh(0.35, 0.45, 0.035, 0.014, 0.006)
    obj_stretcher = create_object(mesh_stretcher, "Stretcher_Bars", mat_stretcher)
    
    mesh_hanger = build_sawtooth_hanger_mesh()
    obj_hanger = create_object(mesh_hanger, "Sawtooth_Hanger", mat_metal)
    obj_hanger.location = (0, 0.425, 0.0)
    
    mesh_dring = build_dring_mesh()
    obj_dring_l = create_object(mesh_dring, "D_Ring_L", mat_metal)
    obj_dring_l.location = (-0.32, 0.15, 0.006)
    
    obj_dring_r = create_object(mesh_dring, "D_Ring_R", mat_metal)
    obj_dring_r.location = (0.32, 0.15, 0.006)
    
    mesh_wire = build_hanging_wire_mesh((-0.32, 0.14, 0.008), (0.32, 0.14, 0.008), sag=0.08)
    obj_wire = create_object(mesh_wire, "Hanging_Wire", mat_metal)
    
    mesh_bumpers = build_bumpers_mesh()
    obj_bumpers = create_object(mesh_bumpers, "Bumpers", mat_rubber)
    
    to_join = [
        obj_frame, obj_canvas, obj_rect,
        obj_p1, obj_p2, obj_p3, obj_p4,
        obj_stretcher, obj_hanger,
        obj_dring_l, obj_dring_r, obj_wire, obj_bumpers
    ]
    
    to_join = [o for o in to_join if o is not None]
    
    bpy.ops.object.select_all(action='DESELECT')
    for o in to_join:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = obj_frame
    bpy.ops.object.join()
    
    final_art = obj_frame
    final_art.name = "Framed_Wall_Art_Canvas"
    final_art.location = (0, 0, 0)

main()
