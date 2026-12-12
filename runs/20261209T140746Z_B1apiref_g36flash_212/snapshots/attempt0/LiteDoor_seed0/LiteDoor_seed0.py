import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def reset_scene():
    bpy.context.scene.cursor.location = (0, 0, 0)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)

def create_box_bmesh(bm, min_pt, max_pt):
    x0, y0, z0 = min_pt
    x1, y1, z1 = max_pt
    v0 = bm.verts.new((x0, y0, z0))
    v1 = bm.verts.new((x1, y0, z0))
    v2 = bm.verts.new((x1, y1, z0))
    v3 = bm.verts.new((x0, y1, z0))
    v4 = bm.verts.new((x0, y0, z1))
    v5 = bm.verts.new((x1, y0, z1))
    v6 = bm.verts.new((x1, y1, z1))
    v7 = bm.verts.new((x0, y1, z1))
    
    faces = [
        bm.faces.new((v0, v3, v2, v1)), # Bottom
        bm.faces.new((v4, v5, v6, v7)), # Top
        bm.faces.new((v0, v1, v5, v4)), # Front (-Y)
        bm.faces.new((v2, v3, v7, v6)), # Back (+Y)
        bm.faces.new((v0, v4, v7, v3)), # Left (-X)
        bm.faces.new((v1, v2, v6, v5))  # Right (+X)
    ]
    return faces

def add_recessed_panel_from_verts(bm, corner_verts, dir_y, y_face):
    # corner_verts: [BL, BR, TR, TL] on the door face
    margin1 = 0.015
    margin2 = 0.035
    
    y_recess = y_face - dir_y * 0.010
    y_raised = y_face - dir_y * 0.003
    
    # Calculate center of 4 verts
    center = sum((v.co for v in corner_verts), Vector()) / 4.0
    
    v1_list = []
    v2_list = []
    
    for v in corner_verts:
        # Vector towards center
        dir_c = (center - v.co)
        dir_c.y = 0.0
        dir_c.normalize()
        
        p1 = v.co + dir_c * (margin1 * math.sqrt(2.0))
        p1.y = y_recess
        v1_list.append(bm.verts.new(p1))
        
        p2 = v.co + dir_c * (margin2 * math.sqrt(2.0))
        p2.y = y_raised
        v2_list.append(bm.verts.new(p2))
        
    flip = (dir_y < 0)
    
    def add_ring(r_out, r_in):
        for i in range(4):
            ni = (i + 1) % 4
            if flip:
                bm.faces.new((r_in[i], r_in[ni], r_out[ni], r_out[i]))
            else:
                bm.faces.new((r_out[i], r_out[ni], r_in[ni], r_in[i]))

    add_ring(corner_verts, v1_list)
    add_ring(v1_list, v2_list)
    
    if flip:
        bm.faces.new((v2_list[3], v2_list[2], v2_list[1], v2_list[0]))
    else:
        bm.faces.new((v2_list[0], v2_list[1], v2_list[2], v2_list[3]))

def build_door_leaf(bm):
    x_grid = [-0.45, -0.35, -0.18, -0.04, 0.04, 0.18, 0.35, 0.45]
    z_grid = [0.005, 0.15, 0.90, 1.05, 1.58, 1.70]
    
    y_front = 0.0225
    y_back = -0.0225
    
    verts_front = []
    verts_back = []
    
    # Rows 0..5
    for r, z in enumerate(z_grid):
        row_f, row_b = [], []
        for c, x in enumerate(x_grid):
            vf = bm.verts.new((x, y_front, z))
            vb = bm.verts.new((x, y_back, z))
            row_f.append(vf)
            row_b.append(vb)
        verts_front.append(row_f)
        verts_back.append(row_b)
        
    # Row 6 (Inner Arch) & Row 7 (Outer Arch)
    r_in, r_out = 0.30, 0.45
    z_center = 1.70
    
    row6_f, row6_b = [], []
    row7_f, row7_b = [], []
    
    for c, x in enumerate(x_grid):
        norm_x = max(-1.0, min(1.0, x / 0.45))
        theta = math.acos(norm_x)
        
        xi = r_in * math.cos(theta)
        zi = z_center + r_in * math.sin(theta)
        row6_f.append(bm.verts.new((xi, y_front, zi)))
        row6_b.append(bm.verts.new((xi, y_back, zi)))
        
        xo = x
        zo = z_center + r_out * math.sin(theta)
        row7_f.append(bm.verts.new((xo, y_front, zo)))
        row7_b.append(bm.verts.new((xo, y_back, zo)))
        
    verts_front.append(row6_f)
    verts_back.append(row6_b)
    verts_front.append(row7_f)
    verts_back.append(row7_b)
    
    def add_q(v_list, r1, c1, r2, c2, r3, c3, r4, c4, flip=False):
        v1, v2 = v_list[r1][c1], v_list[r2][c2]
        v3, v4 = v_list[r3][c3], v_list[r4][c4]
        if flip:
            return bm.faces.new((v4, v3, v2, v1))
        else:
            return bm.faces.new((v1, v2, v3, v4))

    # Grid faces
    for r in range(7):
        for c in range(7):
            # Window lite opening (r=3, c in [2, 3, 4])
            if r == 3 and c in [2, 3, 4]:
                continue
            # Lower panels (r=1, c in [1, 2] or [4, 5]) handled separately
            if r == 1 and c in [1, 2, 4, 5]:
                continue
                
            add_q(verts_front, r, c, r, c+1, r+1, c+1, r+1, c, flip=False)
            add_q(verts_back, r, c, r, c+1, r+1, c+1, r+1, c, flip=True)

    # Add lower recessed panels
    # Left Panel: c=1 to c=3
    add_recessed_panel_from_verts(bm, [verts_front[1][1], verts_front[1][3], verts_front[2][3], verts_front[2][1]], 1.0, y_front)
    add_recessed_panel_from_verts(bm, [verts_back[1][1], verts_back[1][3], verts_back[2][3], verts_back[2][1]], -1.0, y_back)
    
    # Right Panel: c=4 to c=6
    add_recessed_panel_from_verts(bm, [verts_front[1][4], verts_front[1][6], verts_front[2][6], verts_front[2][4]], 1.0, y_front)
    add_recessed_panel_from_verts(bm, [verts_back[1][4], verts_back[1][6], verts_back[2][6], verts_back[2][4]], -1.0, y_back)

    # Outer perimeter bridging
    # Bottom
    for c in range(7):
        bm.faces.new((verts_front[0][c], verts_front[0][c+1], verts_back[0][c+1], verts_back[0][c]))
    # Left & Right vertical edges
    for r in range(5):
        bm.faces.new((verts_front[r+1][0], verts_front[r][0], verts_back[r][0], verts_back[r+1][0]))
        bm.faces.new((verts_front[r][7], verts_front[r+1][7], verts_back[r+1][7], verts_back[r][7]))
    # Top arch outer rim
    for c in range(7):
        bm.faces.new((verts_front[7][c], verts_front[7][c+1], verts_back[7][c+1], verts_back[7][c]))

    # Rectangular Lite Window Rim bridging
    for c in range(2, 5):
        # Bottom rim of lite
        bm.faces.new((verts_front[3][c+1], verts_front[3][c], verts_back[3][c], verts_back[3][c+1]))
        # Top rim of lite
        bm.faces.new((verts_front[4][c], verts_front[4][c+1], verts_back[4][c+1], verts_back[4][c]))
    # Left rim of lite (c=2)
    bm.faces.new((verts_front[3][2], verts_front[4][2], verts_back[4][2], verts_back[3][2]))
    # Right rim of lite (c=5)
    bm.faces.new((verts_front[4][5], verts_front[3][5], verts_back[3][5], verts_back[4][5]))

def build_lite_molding_and_glass(bm):
    # Window lite opening: X [-0.18, 0.18], Z [1.05, 1.58]
    # Moldings on front & back
    for y_sign in [1.0, -1.0]:
        y_door = y_sign * 0.0225
        y_out = y_sign * 0.032
        y_in = y_sign * 0.015
        
        # Outer trim flange on door face
        x_o0, x_o1 = -0.21, 0.21
        z_o0, z_o1 = 1.02, 1.61
        
        # Inset opening
        x_i0, x_i1 = -0.145, 0.145
        z_i0, z_i1 = 1.085, 1.545
        
        # Step 0: Door face overlap loop
        v_f0 = [bm.verts.new((x_o0, y_door, z_o0)), bm.verts.new((x_o1, y_door, z_o0)),
                bm.verts.new((x_o1, y_door, z_o1)), bm.verts.new((x_o0, y_door, z_o1))]
        # Step 1: Raised outer bead
        v_f1 = [bm.verts.new((x_o0 + 0.01, y_out, z_o0 + 0.01)), bm.verts.new((x_o1 - 0.01, y_out, z_o0 + 0.01)),
                bm.verts.new((x_o1 - 0.01, y_out, z_o1 - 0.01)), bm.verts.new((x_o0 + 0.01, y_out, z_o1 - 0.01))]
        # Step 2: Inner rebate edge
        v_f2 = [bm.verts.new((x_i0, y_in, z_i0)), bm.verts.new((x_i1, y_in, z_i0)),
                bm.verts.new((x_i1, y_in, z_i1)), bm.verts.new((x_i0, y_in, z_i1))]
        
        flip = (y_sign < 0)
        def add_ring(r_out, r_in):
            for i in range(4):
                ni = (i + 1) % 4
                if flip:
                    bm.faces.new((r_in[i], r_in[ni], r_out[ni], r_out[i]))
                else:
                    bm.faces.new((r_out[i], r_out[ni], r_in[ni], r_in[i]))
        add_ring(v_f0, v_f1)
        add_ring(v_f1, v_f2)

    # Glass Pane inside opening
    create_box_bmesh(bm, (-0.15, -0.003, 1.09), (0.15, 0.003, 1.54))

def build_jamb_and_casing(bm):
    # Wall Jamb Frame
    # Left post: X [-0.53, -0.455], Z [0.0, 1.70], Y [-0.065, 0.065]
    create_box_bmesh(bm, (-0.53, -0.065, 0.0), (-0.455, 0.065, 1.70))
    # Right post: X [0.455, 0.53], Z [0.0, 1.70], Y [-0.065, 0.065]
    create_box_bmesh(bm, (0.455, -0.065, 0.0), (0.53, 0.065, 1.70))
    
    # Arched Header Jamb
    segments = 32
    r_in = 0.455
    r_out = 0.53
    y0, y1 = -0.065, 0.065
    z_center = 1.70
    
    v_in_f, v_in_b = [], []
    v_out_f, v_out_b = [], []
    
    for i in range(segments + 1):
        theta = math.pi * i / segments
        cos_t = math.cos(theta)
        sin_t = math.sin(theta)
        
        xi, zi = r_in * cos_t, z_center + r_in * sin_t
        xo, zo = r_out * cos_t, z_center + r_out * sin_t
        
        v_in_f.append(bm.verts.new((xi, y1, zi)))
        v_in_b.append(bm.verts.new((xi, y0, zi)))
        v_out_f.append(bm.verts.new((xo, y1, zo)))
        v_out_b.append(bm.verts.new((xo, y0, zo)))
        
    for i in range(segments):
        # Front face
        bm.faces.new((v_in_f[i], v_out_f[i], v_out_f[i+1], v_in_f[i+1]))
        # Back face
        bm.faces.new((v_in_b[i+1], v_out_b[i+1], v_out_b[i], v_in_b[i]))
        # Inner soffit
        bm.faces.new((v_in_f[i+1], v_in_b[i+1], v_in_b[i], v_in_f[i]))
        # Outer rim
        bm.faces.new((v_out_f[i], v_out_b[i], v_out_b[i+1], v_out_f[i+1]))

    # Front Architrave Casing Trim (Decorated profile on front of jamb)
    # Left Casing: X [-0.61, -0.525], Z [0.0, 1.70], Y [0.065, 0.09]
    create_box_bmesh(bm, (-0.61, 0.065, 0.0), (-0.525, 0.09, 1.70))
    # Right Casing: X [0.525, 0.61], Z [0.0, 1.70], Y [0.065, 0.09]
    create_box_bmesh(bm, (0.525, 0.065, 0.0), (0.61, 0.09, 1.70))
    
    # Arched Casing Header
    rc_in, rc_out = 0.525, 0.61
    yc0, yc1 = 0.065, 0.09
    
    vc_in_f, vc_in_b = [], []
    vc_out_f, vc_out_b = [], []
    
    for i in range(segments + 1):
        theta = math.pi * i / segments
        cos_t, sin_t = math.cos(theta), math.sin(theta)
        
        xi, zi = rc_in * cos_t, z_center + rc_in * sin_t
        xo, zo = rc_out * cos_t, z_center + rc_out * sin_t
        
        vc_in_f.append(bm.verts.new((xi, yc1, zi)))
        vc_in_b.append(bm.verts.new((xi, yc0, zi)))
        vc_out_f.append(bm.verts.new((xo, yc1, zo)))
        vc_out_b.append(bm.verts.new((xo, yc0, zo)))
        
    for i in range(segments):
        bm.faces.new((vc_in_f[i], vc_out_f[i], vc_out_f[i+1], vc_in_f[i+1]))
        bm.faces.new((vc_in_b[i+1], vc_out_b[i+1], vc_out_b[i], vc_in_b[i]))
        bm.faces.new((vc_out_f[i], vc_out_b[i], vc_out_b[i+1], vc_out_f[i+1]))

    # Threshold / Door Sill
    create_box_bmesh(bm, (-0.63, -0.09, -0.035), (0.63, 0.09, 0.0))

def build_cylinder_bmesh(bm, radius, height, axis_dir, center_pos, segments=16):
    axis_dir = Vector(axis_dir).normalized()
    up = Vector((0, 0, 1)) if abs(axis_dir.z) < 0.9 else Vector((1, 0, 0))
    u = axis_dir.cross(up).normalized()
    v = axis_dir.cross(u).normalized()
    
    top_verts = []
    bot_verts = []
    
    half_h = height * 0.5
    top_center = Vector(center_pos) + axis_dir * half_h
    bot_center = Vector(center_pos) - axis_dir * half_h
    
    for i in range(segments):
        theta = 2.0 * math.pi * i / segments
        offset = (u * math.cos(theta) + v * math.sin(theta)) * radius
        top_verts.append(bm.verts.new(top_center + offset))
        bot_verts.append(bm.verts.new(bot_center + offset))
        
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((top_verts[i], top_verts[ni], bot_verts[ni], bot_verts[i]))
        
    bm.faces.new(reversed(top_verts))
    bm.faces.new(bot_verts)

def build_hardware(bm):
    # Escutcheon Plates & Handles (Front & Back)
    for y_sign in [1.0, -1.0]:
        y_base = y_sign * 0.0225
        y_top = y_sign * 0.0285
        
        x_c, z_c = 0.375, 0.96
        w, h = 0.046, 0.22
        
        # Escutcheon Plate
        create_box_bmesh(bm, (x_c - w*0.5, min(y_base, y_top), z_c - h*0.5),
                             (x_c + w*0.5, max(y_base, y_top), z_c + h*0.5))
        
        # Lever Handle Stem
        stem_center = (x_c, y_sign * 0.045, 1.00)
        build_cylinder_bmesh(bm, radius=0.009, height=0.035, axis_dir=(0, y_sign, 0), center_pos=stem_center, segments=12)
        
        # Lever Handle Arm
        handle_center = (x_c - 0.055, y_sign * 0.062, 1.00)
        create_box_bmesh(bm, (handle_center[0] - 0.06, handle_center[1] - 0.007, handle_center[2] - 0.010),
                             (handle_center[0] + 0.06, handle_center[1] + 0.007, handle_center[2] + 0.010))
                             
    # Hinges on left frame (-X)
    for z_h in [0.25, 0.95, 1.65]:
        hinge_center = (-0.453, 0.018, z_h)
        # Hinge Barrel
        build_cylinder_bmesh(bm, radius=0.008, height=0.09, axis_dir=(0, 0, 1), center_pos=hinge_center, segments=14)
        # Hinge Leaf Plate
        create_box_bmesh(bm, (-0.475, 0.014, z_h - 0.04), (-0.450, 0.022, z_h + 0.04))

def main():
    reset_scene()
    
    # Create master bmesh
    bm = bmesh.new()
    
    # Construct complete geometry
    build_door_leaf(bm)
    build_lite_molding_and_glass(bm)
    build_jamb_and_casing(bm)
    build_hardware(bm)
    
    # Remove any double vertices and recalculate normals
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0001)
    bm.normal_update()
    
    # Create object & assign mesh
    mesh = bpy.data.meshes.new("Dark_Navy_Arched_Door_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj = bpy.data.objects.new("Dark_Navy_Arched_Door", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Set active object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Add smooth shading and subtle architectural edge highlight bevel
    bpy.ops.object.shade_smooth()
    
    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0015
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35.0)

if __name__ == "__main__":
    main()
