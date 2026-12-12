import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not bpy.data.collections:
        col = bpy.data.collections.new("Collection")
        bpy.context.scene.collection.children.link(col)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_flat_shorts():
    clear_scene()

    # --- 1. Main Shorts Body Mesh ---
    mesh = bpy.data.meshes.new("Shorts_Mesh")
    obj = bpy.data.objects.new("Shorts", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()

    # Grid Resolution
    nu = 20  # Across each leg half (inner to outer)
    nv = 32  # Vertical resolution (hem to waist)
    v_crotch_idx = int(nv * 0.42)  # Crotch apex line

    # Create 2D grid matrix for Left (-X) and Right (+X) sides
    grid_left = []
    grid_right = []

    for iv in range(nv + 1):
        v = iv / nv
        row_left = []
        row_right = []

        if iv <= v_crotch_idx:
            # Below or at crotch level: Leg section
            t = iv / v_crotch_idx  # 0.0 (hem) to 1.0 (crotch apex)
            
            # Inverted V cutout contour
            y_in = -0.32 + t * 0.37  # Hem at -0.32, Crotch at +0.05
            x_in_mag = 0.13 * ((1.0 - t) ** 1.6)  # Outer gap tapering to 0 at crotch
            
            # Outer leg contour
            y_out = -0.32 + t * 0.37
            x_out_mag = 0.44 + 0.03 * math.sin(t * math.pi)
        else:
            # Above crotch level: Torso section
            t = (iv - v_crotch_idx) / (nv - v_crotch_idx)  # 0.0 to 1.0 (waist)
            
            y_in = 0.05 + t * 0.30  # Center seam up to waist at +0.35
            x_in_mag = 0.0  # Left and right touch at center seam
            
            y_out = 0.05 + t * 0.30
            # Hip flare then slight taper to waist band
            x_out_mag = 0.47 - 0.08 * (t ** 1.8)

        # Waist slight curve dip towards center
        y_dip = 0.015 * (v ** 2)
        y_in += y_dip
        y_out += y_dip

        for iu in range(nu + 1):
            u = iu / nu

            # Linear interpolate across row width
            x_L = - (x_in_mag + u * (x_out_mag - x_in_mag))
            x_R = - x_L
            y = y_in + u * (y_out - y_in)

            # Natural fabric drape Z-wrinkles (flat laid texture)
            z_drape = (
                0.006 * math.sin(x_L * 14.0) * math.cos(y * 10.0) +
                0.003 * math.sin((x_L + y) * 18.0) +
                0.002 * math.cos(u * math.pi * 4.0)
            )

            # Left side vertex
            v_L = bm.verts.new((x_L, y, z_drape))
            row_left.append(v_L)

            # Right side vertex
            v_R = bm.verts.new((x_R, y, z_drape))
            row_right.append(v_R)

        grid_left.append(row_left)
        grid_right.append(row_right)

    # Build faces for left and right grids
    for iv in range(nv):
        for iu in range(nu):
            # Left side quads
            v1 = grid_left[iv][iu]
            v2 = grid_left[iv][iu + 1]
            v3 = grid_left[iv + 1][iu + 1]
            v4 = grid_left[iv + 1][iu]
            bm.faces.new((v1, v2, v3, v4))

            # Right side quads
            w1 = grid_right[iv][iu]
            w2 = grid_right[iv + 1][iu]
            w3 = grid_right[iv + 1][iu + 1]
            w4 = grid_right[iv][iu + 1]
            bm.faces.new((w1, w2, w3, w4))

    # Remove duplicate vertices along the center seam (where x=0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # --- 2. Waistband Construction ---
    # Find top edge vertices
    top_verts = [v for v in bm.verts if abs(v.co.y - 0.365) < 0.04 and v.co.y > 0.33]
    top_verts.sort(key=lambda v: v.co.x)

    # Extrude waistband upward
    res = bmesh.ops.extrude_vert_indiv(bm, verts=top_verts)
    extruded_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    
    # Position extruded waistband vertices
    for v_orig in top_verts:
        # Find corresponding extruded vert connected by edge
        for e in v_orig.link_edges:
            v_other = e.other_vert(v_orig)
            if v_other in extruded_verts:
                # Add waistband height + subtle elastic gathered ripple effect
                x_val = v_orig.co.x
                elastic_ripple = 0.0025 * math.sin(x_val * 70.0)
                v_other.co = Vector((
                    x_val,
                    v_orig.co.y + 0.05,
                    v_orig.co.z + 0.004 + elastic_ripple
                ))

    # Fill faces for waistband band
    # Group top boundary edges
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # --- 3. Slash Pockets (Left and Right Hip Detail) ---
    pocket_faces = []
    for f in bm.faces:
        center = f.calc_center()
        # Find faces in hip pocket zone
        if 0.22 < abs(center.x) < 0.42 and 0.10 < center.y < 0.28:
            pocket_faces.append(f)

    if pocket_faces:
        # Inset pocket seam line slightly
        bmesh.ops.inset_individual(bm, faces=pocket_faces, thickness=0.004, depth=0.002)

    # --- 4. Hem Fold Trim on Bottom Leg Openings ---
    hem_verts = [v for v in bm.verts if v.co.y < -0.30]
    if hem_verts:
        for v in hem_verts:
            # Slightly thicken and curve the bottom hems
            v.co.z -= 0.003
            v.co.y -= 0.004

    # Push BMesh back to mesh object
    bm.to_mesh(mesh)
    bm.free()

    # --- 5. Add Modifiers for Soft Solid Fabric Appearance ---
    # Solidify Modifier (gives fabric physical thickness)
    solid_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0035
    solid_mod.offset = 0.0

    # Subdivision Surface Modifier (softens curves and folds)
    subsurf_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 2

    # Smooth shading
    bpy.ops.object.shade_smooth()

    # --- 6. Drawstring & Grommets Detail ---
    create_drawstring()

def create_drawstring():
    # Grommets at front waistband center
    for side in [-1, 1]:
        gx = side * 0.025
        gy = 0.38
        gz = 0.008
        
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.007,
            minor_radius=0.0025,
            location=(gx, gy, gz),
            rotation=(0, 0, 0)
        )
        grommet = bpy.context.active_object
        grommet.name = f"Grommet_{'L' if side==-1 else 'R'}"
        bpy.ops.object.shade_smooth()

    # Drawstring Cords (Left & Right hanging tails + center knot)
    curve_data = bpy.data.curves.new(name="Drawstring_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.003
    curve_data.bevel_resolution = 4

    # Left cord path
    spline_L = curve_data.splines.new('BEZIER')
    spline_L.bezier_points.add(3)
    
    pts_L = [
        (-0.025, 0.38, 0.008),
        (-0.018, 0.34, 0.012),
        (-0.040, 0.26, 0.015),
        (-0.055, 0.18, 0.005)
    ]
    for i, pt in enumerate(pts_L):
        bp = spline_L.bezier_points[i]
        bp.co = Vector(pt)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    # Right cord path
    spline_R = curve_data.splines.new('BEZIER')
    spline_R.bezier_points.add(3)
    
    pts_R = [
        (0.025, 0.38, 0.008),
        (0.015, 0.33, 0.014),
        (0.035, 0.24, 0.012),
        (0.020, 0.16, 0.004)
    ]
    for i, pt in enumerate(pts_R):
        bp = spline_R.bezier_points[i]
        bp.co = Vector(pt)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    # Central Bow Loop
    spline_loop = curve_data.splines.new('BEZIER')
    spline_loop.bezier_points.add(4)
    pts_loop = [
        (-0.020, 0.375, 0.010),
        (-0.060, 0.390, 0.020),
        (0.000, 0.400, 0.022),
        (0.060, 0.390, 0.020),
        (0.020, 0.375, 0.010)
    ]
    for i, pt in enumerate(pts_loop):
        bp = spline_loop.bezier_points[i]
        bp.co = Vector(pt)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    cord_obj = bpy.data.objects.new("Drawstring", curve_data)
    bpy.context.collection.objects.link(cord_obj)

# Execute geometry construction
create_flat_shorts()
