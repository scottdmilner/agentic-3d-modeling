import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def organic_noise(p):
    """Deterministic multi-frequency organic noise."""
    x, y, z = p.x, p.y, p.z
    n1 = math.sin(x * 2.3 + y * 1.7) * math.cos(z * 2.1 + x * 0.9)
    n2 = math.sin(y * 4.5 - z * 3.1) * math.cos(x * 4.1 + y * 1.3) * 0.5
    n3 = math.sin(z * 8.7 + x * 7.3) * math.cos(y * 8.1 - z * 5.2) * 0.25
    return n1 + n2 + n3

def deform_point_to_dome(p_unit):
    """Deform a point on unit sphere to the base organic coral dome shape."""
    d = p_unit.normalized()
    nx, ny, nz = d.x, d.y, d.z

    zenith = math.acos(max(-1.0, min(1.0, nz)))

    # Organic macro-lobe distortion
    lobe = 0.14 * organic_noise(d * 1.6) + 0.05 * organic_noise(d * 3.8)

    # Radial and height profiles for classic coral dome structure with undercut base
    if zenith <= math.pi * 0.52:
        prog = zenith / (math.pi * 0.52)
        r_base = 2.1 * math.sin(prog * (math.pi / 2)) ** 0.7
        z_base = 1.65 * math.cos(prog * (math.pi / 2))
    else:
        prog = (zenith - math.pi * 0.52) / (math.pi * 0.48)
        prog = min(1.0, max(0.0, prog))
        r_base = 2.1 * (1.0 - 0.40 * (prog ** 1.2))
        z_base = -0.42 * (prog ** 0.85)

    horiz = Vector((nx, ny))
    if horiz.length > 1e-6:
        horiz.normalize()
    else:
        horiz = Vector((1.0, 0.0))

    r_final = max(0.1, r_base + lobe)
    pz = z_base + lobe * 0.25

    return Vector((horiz.x * r_final, horiz.y * r_final, pz))

def generate_cell_centers(num_seeds=650):
    """Generate uniform cell centers across the entire dome using a Fibonacci spiral."""
    seeds = []
    golden_ratio = (1 + 5**0.5) / 2
    golden_angle = 2 * math.pi * (1 - 1 / golden_ratio)

    z_min = -0.3
    z_max = 1.0

    for i in range(num_seeds):
        t = i / (num_seeds - 1)
        z = z_max - t * (z_max - z_min)
        radius = math.sqrt(max(0.0, 1.0 - z * z))
        theta = golden_angle * i

        x = radius * math.cos(theta)
        y = radius * math.sin(theta)

        p_unit = Vector((x, y, z))
        p_dome = deform_point_to_dome(p_unit)
        seeds.append(p_dome)

    return seeds

def create_coral_dome():
    # ---------------------------------------------------------
    # 0. Clear Existing Scene Geometry
    # ---------------------------------------------------------
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    random.seed(42)

    # ---------------------------------------------------------
    # 1. Base Mesh Creation
    # ---------------------------------------------------------
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    bm.verts.ensure_lookup_table()

    # ---------------------------------------------------------
    # 2. Deform Icosphere into Dome Shape
    # ---------------------------------------------------------
    unit_positions = [v.co.copy().normalized() for v in bm.verts]
    for idx, v in enumerate(bm.verts):
        v.co = deform_point_to_dome(unit_positions[idx])

    bm.verts.ensure_lookup_table()
    bm.normal_update()

    # ---------------------------------------------------------
    # 3. Generate Cell Centers Uniformly Over Dome (Including Apex)
    # ---------------------------------------------------------
    cell_seeds = generate_cell_centers(num_seeds=650)

    kd_cells = mathutils.kdtree.KDTree(len(cell_seeds))
    for idx, p_dome in enumerate(cell_seeds):
        kd_cells.insert(p_dome, idx)
    kd_cells.balance()

    # ---------------------------------------------------------
    # 4. Sculpt Deep Cellular Pits, Raised Ridges & Internal Septa
    # ---------------------------------------------------------
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    r_avg_cell = 0.175

    for v in bm.verts:
        co = v.co.copy()
        norm = v.normal.copy()
        if norm.length < 1e-5:
            continue
        norm.normalize()

        near = kd_cells.find_n(co, 2)
        if len(near) < 2:
            continue

        c1_pos, idx1, d1 = near[0]
        c2_pos, idx2, d2 = near[1]

        # Voronoi boundary parameter
        w = d2 - d1

        cell_noise = organic_noise(c1_pos * 1.5)

        # Deep pits and high raised organic ridges
        pit_depth_max = 0.22 + 0.05 * cell_noise
        ridge_height_max = 0.16 + 0.04 * cell_noise

        # Sharp organic ridge wall along Voronoi boundary
        ridge_factor = math.exp(-((w / 0.038) ** 2))

        # Deep concave pit floor towards cell center
        d_norm = min(1.0, d1 / (r_avg_cell * 1.1))
        pit_factor = (1.0 - d_norm ** 2) ** 2.2 if d_norm < 1.0 else 0.0

        # Radial septa plates radiating within corallite pits
        v_rel = co - c1_pos
        c1_norm = c1_pos.normalized()
        ref = Vector((0.0, 0.0, 1.0)) if abs(c1_norm.z) < 0.85 else Vector((1.0, 0.0, 0.0))
        u_tan = c1_norm.cross(ref).normalized()
        v_tan = c1_norm.cross(u_tan).normalized()

        angle = math.atan2(v_rel.dot(v_tan), v_rel.dot(u_tan))
        num_septa = 12 + (idx1 % 4) * 2
        septa_factor = math.cos(num_septa * angle) * d_norm * (1.0 - d_norm) * 0.045

        # Secondary micro-cellular texture for organic detail
        micro_noise = 0.012 * organic_noise(co * 8.0)

        # Base fade out for undercutting bottom rim
        fade = max(0.0, min(1.0, (co.z + 0.38) / 0.35))

        displacement = (ridge_height_max * ridge_factor - pit_depth_max * pit_factor + septa_factor + micro_noise) * fade

        v.co = co + norm * displacement

    bm.normal_update()

    # ---------------------------------------------------------
    # 5. Build Final Mesh & Object Setup
    # ---------------------------------------------------------
    mesh = bpy.data.meshes.new("Coral_Dome_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("Coral_Structure", mesh)
    bpy.context.collection.objects.link(coral_obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    coral_obj.location = (0, 0, 0)

create_coral_dome()