import bpy
import bmesh
from mathutils import Vector, Matrix
import math

def create_door_casing():
    # Clear default scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    # Main parameters (in meters)
    door_w = 0.95         # Open doorway width
    door_h = 2.15         # Open doorway height
    wall_thickness = 0.15 # Wall / jamb depth (Y axis)
    jamb_t = 0.02         # Inner jamb wood board thickness
    
    plinth_h = 0.20       # Plinth block height
    plinth_w = 0.115      # Plinth block width
    plinth_d = 0.036      # Plinth block depth (projection from wall)
    
    # 2D Profile points for the architrave casing molding
    # u: distance outwards from doorway edge (0.0 to 0.10m)
    # v: depth projection outwards from wall surface (0.0 to 0.028m)
    profile_2d = [
        (0.000, 0.010),  # Inner reveal edge
        (0.008, 0.010),  # Inner flat step
        (0.012, 0.015),  # Inner bead start
        (0.018, 0.015),  # Inner bead crest
        (0.022, 0.010),  # Inner bead end
        (0.032, 0.012),  # Cove recess
        (0.045, 0.020),  # Ogee curve mid
        (0.060, 0.026),  # Ogee top / main fascia start
        (0.082, 0.028),  # Main fascia peak
        (0.092, 0.028),  # Outer fillet
        (0.100, 0.018),  # Outer shoulder chamfer
        (0.100, 0.000),  # Outer back corner (flush with wall)
        (0.000, 0.000),  # Inner back corner (flush with wall)
    ]

    bm = bmesh.new()

    half_w = door_w / 2.0
    half_d = wall_thickness / 2.0
    casing_max_u = profile_2d[-2][0] # 0.10m

    # -------------------------------------------------------------
    # 1. BUILD ARCHITRAVE CASINGS (FRONT & BACK)
    # -------------------------------------------------------------
    def build_casing_frame(y_sign):
        # y_sign = +1 for Front (+Y), -1 for Back (-Y)
        y_wall = half_d * y_sign

        # Define 4 cross-section keyframes (Rings) along the door frame U-path:
        # Ring 0: Left Bottom (top of left plinth)
        # Ring 1: Left Top (miter joint at top-left corner)
        # Ring 2: Right Top (miter joint at top-right corner)
        # Ring 3: Right Bottom (top of right plinth)
        
        rings = [[], [], [], []]

        for u, v in profile_2d:
            vy = y_wall + (v * y_sign)
            
            # Left side X, Right side X
            xl = -half_w - u
            xr =  half_w + u
            
            # Top miter Z increases with profile offset u for exact 45-deg miter
            z_top = door_h + u

            rings[0].append(Vector((xl, vy, plinth_h)))
            rings[1].append(Vector((xl, vy, z_top)))
            rings[2].append(Vector((xr, vy, z_top)))
            rings[3].append(Vector((xr, vy, plinth_h)))

        # Convert 3D points to bmesh vertices for each ring
        bm_rings = []
        for ring in rings:
            bm_rings.append([bm.verts.new(p) for p in ring])

        n_pts = len(profile_2d)

        # Connect rings with quads to build 3D casing segments
        for seg in range(3):
            r_start = bm_rings[seg]
            r_end = bm_rings[seg + 1]
            for i in range(n_pts):
                ni = (i + 1) % n_pts
                # Create face (winding order ensures outward normals)
                if y_sign > 0:
                    bm.faces.new([r_start[i], r_start[ni], r_end[ni], r_end[i]])
                else:
                    bm.faces.new([r_start[i], r_end[i], r_end[ni], r_start[ni]])

        # Bottom cap for Left column (Ring 0)
        v_r0 = bm_rings[0]
        if y_sign > 0:
            bm.faces.new(reversed(v_r0))
            bm.faces.new(bm_rings[3])
        else:
            bm.faces.new(v_r0)
            bm.faces.new(reversed(bm_rings[3]))

    # Create front and back architraves
    build_casing_frame(y_sign=1.0)
    build_casing_frame(y_sign=-1.0)

    # -------------------------------------------------------------
    # 2. BUILD PLINTH BLOCKS (4 CORNERS: FRONT/BACK x LEFT/RIGHT)
    # -------------------------------------------------------------
    def build_plinth_block(x_center_sign, y_sign):
        x_min = -half_w - plinth_w if x_center_sign < 0 else half_w
        x_max = -half_w if x_center_sign < 0 else half_w + plinth_w
        
        y_base = half_d * y_sign
        y_outer = y_base + (plinth_d * y_sign)
        y1 = min(y_base, y_outer)
        y2 = max(y_base, y_outer)

        # Chamfer top of plinth block
        z_base = 0.0
        z_top = plinth_h
        z_chamfer = plinth_h - 0.015

        # Create box vertices with chamfered top edge
        b_v0 = bm.verts.new(Vector((x_min, y1, z_base)))
        b_v1 = bm.verts.new(Vector((x_max, y1, z_base)))
        b_v2 = bm.verts.new(Vector((x_max, y2, z_base)))
        b_v3 = bm.verts.new(Vector((x_min, y2, z_base)))

        t_v0 = bm.verts.new(Vector((x_min, y1, z_top)))
        t_v1 = bm.verts.new(Vector((x_max, y1, z_top)))
        
        # Chamfered inner top edges
        c_y2 = y_base + ((plinth_d - 0.008) * y_sign)
        c_y1 = min(y_base, c_y2)
        c_y2 = max(y_base, c_y2)
        
        t_v2 = bm.verts.new(Vector((x_max, c_y2, z_top)))
        t_v3 = bm.verts.new(Vector((x_min, c_y2, z_top)))
        
        m_v2 = bm.verts.new(Vector((x_max, y2, z_chamfer)))
        m_v3 = bm.verts.new(Vector((x_min, y2, z_chamfer)))

        # Bottom face
        bm.faces.new([b_v0, b_v3, b_v2, b_v1])
        # Front/Back face
        bm.faces.new([b_v0, b_v1, t_v1, t_v0])
        # Sides
        bm.faces.new([b_v1, b_v2, m_v2, t_v2, t_v1])
        bm.faces.new([b_v3, b_v0, t_v0, t_v3, m_v3])
        # Outer face up to chamfer
        bm.faces.new([b_v2, b_v3, m_v3, m_v2])
        # Chamfer slope
        bm.faces.new([m_v2, m_v3, t_v3, t_v2])
        # Top cap face
        bm.faces.new([t_v0, t_v1, t_v2, t_v3])

    for x_sign in [-1.0, 1.0]:
        for y_sign in [-1.0, 1.0]:
            build_plinth_block(x_sign, y_sign)

    # -------------------------------------------------------------
    # 3. BUILD DOOR JAMB LINING & DOOR STOP MOULDING
    # -------------------------------------------------------------
    def build_box(x0, x1, y0, y1, z0, z1):
        v = [
            bm.verts.new(Vector((x0, y0, z0))),
            bm.verts.new(Vector((x1, y0, z0))),
            bm.verts.new(Vector((x1, y1, z0))),
            bm.verts.new(Vector((x0, y1, z0))),
            bm.verts.new(Vector((x0, y0, z1))),
            bm.verts.new(Vector((x1, y0, z1))),
            bm.verts.new(Vector((x1, y1, z1))),
            bm.verts.new(Vector((x0, y1, z1))),
        ]
        bm.faces.new([v[0], v[3], v[2], v[1]]) # Bottom
        bm.faces.new([v[4], v[5], v[6], v[7]]) # Top
        bm.faces.new([v[0], v[1], v[5], v[4]]) # Front
        bm.faces.new([v[2], v[3], v[7], v[6]]) # Back
        bm.faces.new([v[3], v[0], v[4], v[7]]) # Left
        bm.faces.new([v[1], v[2], v[6], v[5]]) # Right

    # Left Jamb Board
    build_box(-half_w - jamb_t, -half_w, -half_d, half_d, 0.0, door_h)
    # Right Jamb Board
    build_box(half_w, half_w + jamb_t, -half_d, half_d, 0.0, door_h)
    # Top Jamb Board
    build_box(-half_w - jamb_t, half_w + jamb_t, -half_d, half_d, door_h, door_h + jamb_t)

    # Interior Door Stop Strips (centered inside jamb)
    stop_w = 0.015  # Projection into doorway
    stop_d = 0.035  # Thickness along wall depth
    stop_y0 = -stop_d / 2.0
    stop_y1 =  stop_d / 2.0

    # Left stop
    build_box(-half_w, -half_w + stop_w, stop_y0, stop_y1, 0.0, door_h - stop_w)
    # Right stop
    build_box(half_w - stop_w, half_w, stop_y0, stop_y1, 0.0, door_h - stop_w)
    # Top stop
    build_box(-half_w, half_w, stop_y0, stop_y1, door_h - stop_w, door_h)

    # -------------------------------------------------------------
    # 4. BUILD CLASSICAL ENTABLATURE / HEADER CORNICE CAP
    # -------------------------------------------------------------
    def build_header_cornice(y_sign):
        y_wall = half_d * y_sign
        z_start = door_h + casing_max_u
        
        # Multi-tiered cornice layers (overhang, height)
        cornice_profile = [
            (0.000, 0.000),
            (0.005, 0.012), # Fillet
            (0.020, 0.028), # Cyma curve
            (0.032, 0.036), # Top crown ledge
            (0.035, 0.055), # Top cap plate
            (0.000, 0.055), # Back to wall
        ]
        
        cap_overhang_x = casing_max_u + 0.025 # Extends slightly wider than casing
        x_left = -half_w - cap_overhang_x
        x_right = half_w + cap_overhang_x

        c_verts = []
        for du, dz in cornice_profile:
            vy = y_wall + (du * y_sign)
            vz = z_start + dz
            c_verts.append((vy, vz))

        # Create sweep along X axis from x_left to x_right
        bm_left = [bm.verts.new(Vector((x_left, vy, vz))) for vy, vz in c_verts]
        bm_right = [bm.verts.new(Vector((x_right, vy, vz))) for vy, vz in c_verts]

        n_c = len(cornice_profile)
        for i in range(n_c - 1):
            ni = i + 1
            if y_sign > 0:
                bm.faces.new([bm_left[i], bm_right[i], bm_right[ni], bm_left[ni]])
            else:
                bm.faces.new([bm_left[i], bm_left[ni], bm_right[ni], bm_right[i]])

        # Side end caps for cornice
        if y_sign > 0:
            bm.faces.new(bm_left)
            bm.faces.new(reversed(bm_right))
        else:
            bm.faces.new(reversed(bm_left))
            bm.faces.new(bm_right)

    build_header_cornice(y_sign=1.0)
    build_header_cornice(y_sign=-1.0)

    # -------------------------------------------------------------
    # 5. FINALIZE MESH & OBJECT SETUP
    # -------------------------------------------------------------
    # Clean up mesh normals and remove double vertices
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("DoorCasingMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("DoorCasing", mesh)
    scene = bpy.context.scene
    scene.collection.objects.link(obj)

    # Select object and set origin to base center
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    obj.location = (0, 0, 0)

    # Mark sharp edges based on angle for clean architectural rendering
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.edges_select_sharp(sharpness=math.radians(35))
    bpy.ops.mesh.mark_sharp()
    bpy.ops.object.mode_set(mode='OBJECT')

    # Apply Smooth Shading with Weighted Normal for pristine highlights
    for poly in mesh.polygons:
        poly.use_smooth = True

    mod_wn = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    mod_wn.keep_sharp = True

    # Center camera/view on model setup complete
    return obj

create_door_casing()
