import bpy
import bmesh
import math
from mathutils import Vector

def build_broad_ovate_leaf():
    # Clear default scene objects
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    # Dimensions and parametric controls
    L_pet = 1.1        # Petiole (stem) length
    L_blade = 3.4      # Leaf blade length
    W_max = 2.5        # Max width (broad ovate proportion)
    v_max_w = 0.30     # Position of max width (lower third for ovate classification)

    # Grid sampling resolution
    N_v = 64  # Divisions along length
    N_u = 33  # Divisions across width (odd number for exact center line)

    # ---------------------------------------------------------
    # 1. BLADE GEOMETRY GENERATION
    # ---------------------------------------------------------
    blade_mesh = bpy.data.meshes.new("LeafBlade_Mesh")
    blade_obj = bpy.data.objects.new("LeafBlade", blade_mesh)
    bpy.context.collection.objects.link(blade_obj)

    bm = bmesh.new()

    # Secondary vein specifications (8 pairs branching outward)
    num_veins = 8
    vein_configs = []
    for k in range(num_veins):
        frac = (k + 1) / (num_veins + 1)
        v_start = 0.05 + 0.82 * (frac ** 0.85)
        sweep = 0.16 * (1.0 - 0.25 * frac)
        vein_configs.append((v_start, sweep))

    def get_blade_width(v):
        """Returns half-width at normalized length v in [0, 1]"""
        if v <= 0.0 or v >= 1.0:
            return 0.0
        a, b = 0.58, 0.88
        raw = (v ** a) * ((1.0 - v) ** b)
        peak_raw = (v_max_w ** a) * ((1.0 - v_max_w) ** b)
        return (W_max / 2.0) * (raw / peak_raw)

    def get_surface_point(u_norm, v):
        """Calculates 3D position (x, y, z) with realistic organic cupping & veins."""
        w = get_blade_width(v)
        u_sign = 1.0 if u_norm >= 0 else -1.0
        u_abs = abs(u_norm)
        
        # Non-linear lateral distribution for smoother margins
        x = u_sign * (u_abs ** 0.92) * w
        y = L_pet + v * L_blade

        # Surface curvature components
        z_arch = -0.30 * (v ** 1.4) + 0.05 * math.sin(math.pi * v)  # Gentle longitudinal droop
        z_cup = 0.16 * (u_norm ** 2) * math.sin(math.pi * v) ** 0.6  # Transverse cupping (dish shape)
        z_wave = 0.018 * math.sin(7.0 * math.pi * v + 0.3) * (u_abs ** 3)  # Subtle edge undulation
        z_groove = -0.014 * math.exp(-((x / 0.07) ** 2))  # Upper midrib depression

        # Secondary lateral veins displacement
        z_vein = 0.0
        if w > 0.01 and u_abs > 0.03:
            for v_start, sweep in vein_configs:
                if v >= v_start:
                    t_vein = u_abs
                    v_vein_pos = v_start + sweep * (t_vein ** 1.25)
                    dv = v - v_vein_pos
                    dist = abs(dv) * L_blade
                    width_v = 0.038 * (1.0 - 0.45 * t_vein)
                    if dist < width_v:
                        h = 0.012 * (math.cos(math.pi * dist / (2.0 * width_v)) ** 2) * (1.0 - 0.5 * t_vein)
                        z_vein = max(z_vein, h)

        z = z_arch + z_cup + z_wave + z_groove + z_vein
        return Vector((x, y, z))

    # Generate vertex grid
    grid_verts = []
    for i in range(N_v):
        v = i / (N_v - 1)
        row = []
        for j in range(N_u):
            u_norm = (j / (N_u - 1) - 0.5) * 2.0
            pt = get_surface_point(u_norm, v)
            vert = bm.verts.new(pt)
            row.append(vert)
        grid_verts.append(row)

    # Build quad faces
    for i in range(N_v - 1):
        for j in range(N_u - 1):
            v0 = grid_verts[i][j]
            v1 = grid_verts[i][j+1]
            v2 = grid_verts[i+1][j+1]
            v3 = grid_verts[i+1][j]
            if (v0.co - v1.co).length > 1e-5 or (v3.co - v2.co).length > 1e-5:
                try:
                    bm.faces.new((v0, v1, v2, v3))
                except ValueError:
                    pass

    # Merge tip and base vertices cleanly
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)
    bm.to_mesh(blade_mesh)
    bm.free()

    # Add thickness via Solidify modifier
    mod_solid = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.009
    mod_solid.offset = 0

    # ---------------------------------------------------------
    # 2. PETIOLE & MIDRIB GEOMETRY GENERATION
    # ---------------------------------------------------------
    midrib_mesh = bpy.data.meshes.new("Midrib_Mesh")
    midrib_obj = bpy.data.objects.new("Midrib", midrib_mesh)
    bpy.context.collection.objects.link(midrib_obj)

    bm_m = bmesh.new()
    N_rings = 75
    N_sides = 12

    spine_points = []
    radii = []

    for k in range(N_rings):
        t = k / (N_rings - 1)
        y_pos = t * (L_pet + L_blade)

        if y_pos <= L_pet:
            # Petiole section: tapers from base to blade junction
            r = 0.070 - 0.022 * (y_pos / L_pet)
            z_arch = -0.04 * (1.0 - y_pos / L_pet)
        else:
            # Midrib section: tapers along blade to tip
            v = (y_pos - L_pet) / L_blade
            r = 0.048 * ((1.0 - v) ** 1.15) + 0.005
            z_arch = -0.30 * (v ** 1.4) + 0.05 * math.sin(math.pi * v)

        pt = Vector((0.0, y_pos, z_arch - r * 0.35))
        spine_points.append(pt)
        radii.append(r)

    ring_verts = []
    for k in range(N_rings):
        center = spine_points[k]
        r = radii[k]

        if k < N_rings - 1:
            tangent = (spine_points[k+1] - center).normalized()
        else:
            tangent = (center - spine_points[k-1]).normalized()

        normal = Vector((1.0, 0.0, 0.0))
        binormal = tangent.cross(normal).normalized()
        normal = binormal.cross(tangent).normalized()

        current_ring = []
        for s in range(N_sides):
            angle = 2.0 * math.pi * s / N_sides
            r_scale_z = 0.78 if math.sin(angle) > 0 else 1.0  # Flatten top
            
            local_x = r * math.cos(angle)
            local_z = r * r_scale_z * math.sin(angle)

            pos = center + normal * local_x + binormal * local_z
            v = bm_m.verts.new(pos)
            current_ring.append(v)

        ring_verts.append(current_ring)

    for k in range(N_rings - 1):
        for s in range(N_sides):
            s_next = (s + 1) % N_sides
            v0 = ring_verts[k][s]
            v1 = ring_verts[k][s_next]
            v2 = ring_verts[k+1][s_next]
            v3 = ring_verts[k+1][s]
            bm_m.faces.new((v0, v1, v2, v3))

    bm_m.faces.new(reversed(ring_verts[0]))  # Base cap
    bm_m.to_mesh(midrib_mesh)
    bm_m.free()

    # ---------------------------------------------------------
    # 3. ASSEMBLY & MODIFIERS
    # ---------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    blade_obj.select_set(True)
    midrib_obj.select_set(True)
    bpy.context.view_layer.objects.active = blade_obj

    # Apply solidify modifier before combining
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # Combine blade and midrib into single object
    bpy.ops.object.join()
    leaf_obj = bpy.context.active_object
    leaf_obj.name = "Broad_Ovate_Leaf"

    # Smooth surface subdivision modifier
    mod_subsurf = leaf_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_subsurf.levels = 2
    mod_subsurf.render_levels = 2

    # Enable smooth shading
    for poly in leaf_obj.data.polygons:
        poly.use_smooth = True

    # Center origin and orient for optimal three-quarter display perspective
    leaf_obj.select_set(True)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    leaf_obj.location = Vector((0.0, 0.0, 0.0))
    leaf_obj.rotation_euler = (math.radians(22), math.radians(-15), math.radians(30))

build_broad_ovate_leaf()