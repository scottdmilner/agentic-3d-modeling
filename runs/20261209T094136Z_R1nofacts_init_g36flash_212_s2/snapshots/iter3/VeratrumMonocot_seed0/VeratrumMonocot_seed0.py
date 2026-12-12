import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Set random seed for reproducibility
random.seed(42)

# Clear default scene reliably
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Create Materials with rich muted green tones
def create_materials():
    # Leaf material: Deep muted olive green
    mat_leaf = bpy.data.materials.new(name="Mat_Veratrum_Leaf")
    mat_leaf.use_nodes = True
    bsdf_leaf = mat_leaf.node_tree.nodes.get("Principled BSDF")
    if bsdf_leaf:
        bsdf_leaf.inputs["Base Color"].default_value = (0.11, 0.19, 0.08, 1.0)
        bsdf_leaf.inputs["Roughness"].default_value = 0.35

    # Stem material: Slightly lighter muted green
    mat_stem = bpy.data.materials.new(name="Mat_Veratrum_Stem")
    mat_stem.use_nodes = True
    bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs["Base Color"].default_value = (0.17, 0.27, 0.12, 1.0)
        bsdf_stem.inputs["Roughness"].default_value = 0.40

    # Floret material: Pale muted yellow-green for open star florets
    mat_floret = bpy.data.materials.new(name="Mat_Veratrum_Floret")
    mat_floret.use_nodes = True
    bsdf_floret = mat_floret.node_tree.nodes.get("Principled BSDF")
    if bsdf_floret:
        bsdf_floret.inputs["Base Color"].default_value = (0.36, 0.44, 0.20, 1.0)
        bsdf_floret.inputs["Roughness"].default_value = 0.45

    # Bud material: Slightly darker yellow-green
    mat_bud = bpy.data.materials.new(name="Mat_Veratrum_Bud")
    mat_bud.use_nodes = True
    bsdf_bud = mat_bud.node_tree.nodes.get("Principled BSDF")
    if bsdf_bud:
        bsdf_bud.inputs["Base Color"].default_value = (0.24, 0.35, 0.14, 1.0)
        bsdf_bud.inputs["Roughness"].default_value = 0.40

    return mat_leaf, mat_stem, mat_floret, mat_bud

mat_leaf, mat_stem, mat_floret, mat_bud = create_materials()

# Generate a broad, longitudinally pleated leaf (accordion ribbing)
def build_leaf(name, length=0.65, max_width=0.20, pleat_count=7, arch_amount=0.30):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    rows = 32
    cols = pleat_count * 2 + 1

    grid = []
    for r in range(rows):
        u = r / (rows - 1)
        
        # Broad elliptical profile with sheathing base and pointed tip
        if u < 0.15:
            w_env = 0.35 + 0.65 * (u / 0.15)
        else:
            w_env = math.sin(math.pi * ((1.0 - u) / 0.85) ** 0.65)
        w_env = max(0.005, w_env)

        # Natural leaf droop arc along length
        y = u * length
        z_arch = -arch_amount * (u ** 2.0) + 0.04 * math.sin(u * math.pi)

        row_verts = []
        for c in range(cols):
            v = (c / (cols - 1)) - 0.5
            x = v * max_width * w_env

            # Sharp parallel longitudinal pleats (accordion structure typical of Veratrum)
            pleat = math.cos(c * math.pi) * 0.016 * w_env * (1.0 - 0.7 * (v**2))
            
            # Central longitudinal channel
            center_fold = -0.012 * (1.0 - abs(v)*2) * w_env

            # Basal sheathing curve
            sheath = (1.0 - u/0.25) * 0.022 * (1.0 - (2*v)**2) if u < 0.25 else 0.0

            pos = Vector((x, y, z_arch + pleat + center_fold + sheath))
            vert = bm.verts.new(pos)
            row_verts.append(vert)
        grid.append(row_verts)

    # Construct quad mesh grid
    for r in range(rows - 1):
        for c in range(cols - 1):
            v1 = grid[r][c]
            v2 = grid[r][c+1]
            v3 = grid[r+1][c+1]
            v4 = grid[r+1][c]
            bm.faces.new((v1, v2, v3, v4))

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_leaf)

    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.0018
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1

    return obj

# Create dense basal leaf rosette
def create_leafy_base():
    base_group = []
    num_leaves = 16
    golden_angle = 2.39996 # ~137.5 degrees

    for i in range(num_leaves):
        t = i / (num_leaves - 1)
        length = 0.72 - t * 0.28
        width = 0.22 - t * 0.09
        arch = 0.38 - t * 0.18

        leaf_obj = build_leaf(f"Leaf_{i}", length=length, max_width=width, pleat_count=7, arch_amount=arch)
        
        angle = i * golden_angle + random.uniform(-0.05, 0.05)
        tilt = math.radians(75.0 - t * 52.0)
        z_pos = t * 0.22

        leaf_obj.location = Vector((0, 0, z_pos))
        leaf_obj.rotation_mode = 'XYZ'
        leaf_obj.rotation_euler = Euler((tilt, 0, angle), 'ZXY')

        base_group.append(leaf_obj)

    return base_group

# Prototype star floret mesh (distinct 6 star-shaped tepals, center stamens, and pedicel stem)
def build_floret_mesh(mat):
    bm = bmesh.new()
    
    num_tepals = 6
    tepal_length = 0.024
    tepal_width = 0.008

    # Create 6 outward spreading star-shaped tepals
    for i in range(num_tepals):
        angle = i * (2 * math.pi / num_tepals)
        rot_m = Matrix.Rotation(angle, 3, 'Z')

        # Vertices defining a single dished star tepal
        p0 = rot_m @ Vector((0, 0, 0))
        p1 = rot_m @ Vector((tepal_width * 0.4, tepal_length * 0.3, 0.001))
        p2 = rot_m @ Vector((tepal_width * 0.5, tepal_length * 0.65, 0.003))
        p3 = rot_m @ Vector((0, tepal_length, 0.004))  # Tepal tip
        p4 = rot_m @ Vector((-tepal_width * 0.5, tepal_length * 0.65, 0.003))
        p5 = rot_m @ Vector((-tepal_width * 0.4, tepal_length * 0.3, 0.001))

        v0 = bm.verts.new(p0)
        v1 = bm.verts.new(p1)
        v2 = bm.verts.new(p2)
        v3 = bm.verts.new(p3)
        v4 = bm.verts.new(p4)
        v5 = bm.verts.new(p5)

        bm.faces.new((v0, v1, v2, v3, v4, v5))

        # Tiny stamen filament + anther cap for each tepal
        stamen_tip = rot_m @ Vector((0, tepal_length * 0.35, 0.006))
        bmesh.ops.create_icosphere(
            bm, subdivisions=1, radius=0.0012,
            matrix=Matrix.Translation(stamen_tip)
        )

    # Central ovary cone
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=6,
        radius1=0.0035, radius2=0.0008, depth=0.008,
        matrix=Matrix.Translation((0, 0, 0.004))
    )

    # Basal pedicel stem attached to floret bottom
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=6,
        radius1=0.0015, radius2=0.0015, depth=0.016,
        matrix=Matrix.Translation((0, 0, -0.008))
    )

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("FloretMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    return mesh

# Prototype flower bud mesh
def build_bud_mesh(mat):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0045)
    for v in bm.verts:
        v.co.z *= 2.2
        if v.co.z > 0:
            sc = max(0.1, 1.0 - v.co.z * 12.0)
            v.co.x *= sc
            v.co.y *= sc

    # Pedicel for bud
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=6,
        radius1=0.0012, radius2=0.0012, depth=0.012,
        matrix=Matrix.Translation((0, 0, -0.006))
    )

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BudMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    return mesh

# Build long arching stalk with dense raceme panicle florets
def build_flower_stalk():
    bm_stem = bmesh.new()
    
    num_pts = 60
    stem_height = 1.35

    # Main stalk points: continuous, graceful outward arching curve
    points = []
    radii = []
    tangents = []

    for i in range(num_pts):
        t = i / (num_pts - 1)
        z = t * stem_height
        
        # Arching curvature extending outward and swaying smoothly
        arch_x = 0.32 * (t ** 1.35) + 0.03 * math.sin(t * math.pi * 2.0)
        arch_y = 0.18 * (t ** 1.6)
        r = 0.015 * (1.0 - 0.72 * t)
        
        points.append(Vector((arch_x, arch_y, z)))
        radii.append(r)

    # Tangents computation along stem
    for i in range(num_pts):
        p_prev = points[max(i-1, 0)]
        p_next = points[min(i+1, num_pts-1)]
        tan = (p_next - p_prev).normalized()
        tangents.append(tan)

    # Extrude main central stem tube
    prev_ring = None
    segments = 12
    for i, pt in enumerate(points):
        r = radii[i]
        rot_q = Vector((0, 0, 1)).rotation_difference(tangents[i])

        ring_verts = []
        for s in range(segments):
            angle = s * (2 * math.pi / segments)
            lp = Vector((r * math.cos(angle), r * math.sin(angle), 0))
            wp = pt + (rot_q @ lp)
            v = bm_stem.verts.new(wp)
            ring_verts.append(v)

        if prev_ring:
            for s in range(segments):
                v1 = prev_ring[s]
                v2 = prev_ring[(s + 1) % segments]
                v3 = ring_verts[(s + 1) % segments]
                v4 = ring_verts[s]
                bm_stem.faces.new((v1, v2, v3, v4))
        prev_ring = ring_verts

    for f in bm_stem.faces:
        f.smooth = True

    stem_mesh = bpy.data.meshes.new("FlowerStalk")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()

    stem_obj = bpy.data.objects.new("FlowerStalk", stem_mesh)
    stem_obj.data.materials.append(mat_stem)
    
    mod_sub = stem_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1

    floret_mesh = build_floret_mesh(mat_floret)
    bud_mesh = build_bud_mesh(mat_bud)

    stalk_elements = [stem_obj]

    # Generate dense side raceme branches (panicle structure in upper 65% of stem)
    num_branches = 14
    for b in range(num_branches):
        tb = 0.35 + 0.48 * (b / num_branches)
        idx = int(tb * (num_pts - 1))
        attach_pt = points[idx]
        stem_dir = tangents[idx]

        # Branching outwards spiraling around stem
        branch_azimuth = b * 2.39996 + random.uniform(-0.1, 0.1)
        
        # Local radial vector perpendicular to stem
        up_ref = Vector((0, 0, 1)) if abs(stem_dir.z) < 0.9 else Vector((1, 0, 0))
        rad_x = stem_dir.cross(up_ref).normalized()
        rad_y = stem_dir.cross(rad_x).normalized()
        dir_radial = (rad_x * math.cos(branch_azimuth) + rad_y * math.sin(branch_azimuth)).normalized()

        # Branch points angled outward and upward
        branch_dir = (dir_radial * 0.85 + stem_dir * 0.55).normalized()
        branch_len = (0.22 - (tb - 0.35) * 0.24) * random.uniform(0.9, 1.1)
        branch_len = max(0.06, branch_len)

        bm_br = bmesh.new()
        br_pts = []
        br_segs = 12
        for k in range(br_segs):
            tk = k / (br_segs - 1)
            # Curve branch slightly upwards then drooping at tip
            p_br = attach_pt + branch_dir * (tk * branch_len) + Vector((0, 0, 0.02 * math.sin(tk * math.pi)))
            br_pts.append(p_br)

        # Build thin branch cylinder
        prev_br_ring = None
        for k, pt_b in enumerate(br_pts):
            r_b = 0.0035 * (1.0 - 0.60 * (k / (br_segs - 1)))
            p_next_b = br_pts[min(k+1, br_segs-1)]
            p_prev_b = br_pts[max(k-1, 0)]
            tang_b = (p_next_b - p_prev_b).normalized() if (p_next_b - p_prev_b).length > 0.0001 else Vector((0,0,1))
            rot_q_b = Vector((0,0,1)).rotation_difference(tang_b)

            ring = []
            for s in range(6):
                a_s = s * (2 * math.pi / 6)
                lp = Vector((r_b * math.cos(a_s), r_b * math.sin(a_s), 0))
                wp = pt_b + (rot_q_b @ lp)
                ring.append(bm_br.verts.new(wp))

            if prev_br_ring:
                for s in range(6):
                    bm_br.faces.new((prev_br_ring[s], prev_br_ring[(s+1)%6], ring[(s+1)%6], ring[s]))
            prev_br_ring = ring

        for f in bm_br.faces:
            f.smooth = True

        br_mesh = bpy.data.meshes.new(f"RacemeBranch_{b}")
        bm_br.to_mesh(br_mesh)
        bm_br.free()
        br_obj = bpy.data.objects.new(f"RacemeBranch_{b}", br_mesh)
        br_obj.data.materials.append(mat_stem)
        stalk_elements.append(br_obj)

        # Populate dense star florets & buds along each side branch
        num_branch_florets = int(12 + (1.0 - (tb - 0.35)) * 14)
        for f_idx in range(num_branch_florets):
            tf = (f_idx + 1) / (num_branch_florets + 1)
            f_pt_idx = int(tf * (br_segs - 1))
            pos = br_pts[f_pt_idx]

            # Use star florets along lower/middle branch, buds near tips
            use_bud = (tf > 0.78) or (tb > 0.75 and tf > 0.50)
            inst_mesh = bud_mesh if use_bud else floret_mesh
            
            fl_inst = bpy.data.objects.new("Floret", inst_mesh)
            
            # Spiral position around branch
            f_angle = f_idx * 2.39996 + random.uniform(-0.2, 0.2)
            offset = Vector((math.cos(f_angle), math.sin(f_angle), random.uniform(-0.5, 0.5))).normalized() * 0.003
            fl_inst.location = pos + offset

            # Orient floret pointing outward
            rot_z = f_angle
            rot_tilt = random.uniform(0.3, 1.2)
            fl_inst.rotation_euler = Euler((rot_tilt, random.uniform(-0.3, 0.3), rot_z), 'ZXY')

            sc = random.uniform(0.85, 1.15) * (1.0 - tf * 0.35)
            fl_inst.scale = Vector((sc, sc, sc))
            stalk_elements.append(fl_inst)

    # Populate terminal central spike (dense florets clustered along main stalk upper section)
    terminal_start_idx = int(num_pts * 0.65)
    for i in range(terminal_start_idx, num_pts):
        pt_main = points[i]
        t_main = i / (num_pts - 1)
        
        # Dense spiral clusters on central stem
        florets_at_ring = 3 if t_main < 0.90 else 2
        for r_i in range(florets_at_ring):
            use_bud = t_main > 0.92
            inst_mesh = bud_mesh if use_bud else floret_mesh

            fl_inst = bpy.data.objects.new("Floret_Terminal", inst_mesh)
            
            ring_angle = (i * 2.39996) + r_i * (2 * math.pi / florets_at_ring) + random.uniform(-0.15, 0.15)
            rad_vec = Vector((math.cos(ring_angle), math.sin(ring_angle), random.uniform(-0.2, 0.2))).normalized()
            
            fl_inst.location = pt_main + rad_vec * (radii[i] + 0.002)
            fl_inst.rotation_euler = Euler((random.uniform(0.4, 1.1), random.uniform(-0.4, 0.4), ring_angle), 'ZXY')

            sc = random.uniform(0.80, 1.10) * (1.0 - (t_main - 0.65) * 0.8)
            sc = max(0.45, sc)
            fl_inst.scale = Vector((sc, sc, sc))
            stalk_elements.append(fl_inst)

    return stalk_elements

# Assemble complete plant into scene
collection = bpy.context.collection

# 1. Base Rosette of ribbed leaves
rosette_leaves = create_leafy_base()
for leaf in rosette_leaves:
    collection.objects.link(leaf)

# 2. Arching Stalk & Clustered Star Raceme Florets
stalk_objects = build_flower_stalk()
for elem in stalk_objects:
    collection.objects.link(elem)
