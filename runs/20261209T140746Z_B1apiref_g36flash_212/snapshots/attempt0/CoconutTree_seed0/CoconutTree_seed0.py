import bpy
import bmesh
import mathutils
from mathutils import Vector, Matrix, Euler
import math
import random

def create_coconut_palm():
    # 1. Clear default scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    
    scene = bpy.context.scene
    if "Collection" not in bpy.data.collections:
        main_coll = bpy.data.collections.new("Collection")
        scene.collection.children.link(main_coll)
    else:
        main_coll = bpy.data.collections["Collection"]
        
    scene.cursor.location = (0, 0, 0)

    # Master BMesh
    bm = bmesh.new()

    # ---------------------------------------------------------
    # 2. TRUNK GENERATION
    # ---------------------------------------------------------
    def trunk_path(t):
        """Parametric curve for palm trunk with natural sweep and lean."""
        x = 1.1 * (t ** 1.3) + 0.3 * math.sin(t * math.pi * 1.1)
        y = 0.35 * (t ** 2)
        z = 8.5 * t
        return Vector((x, y, z))

    def trunk_tangent(t, delta=0.001):
        t0 = max(0.0, t - delta)
        t1 = min(1.0, t + delta)
        p0 = trunk_path(t0)
        p1 = trunk_path(t1)
        return (p1 - p0).normalized()

    def trunk_radius(t):
        """Calculates radius with base flare, gradual taper, top flare, and ring ridges."""
        r_base = 0.45 * math.exp(-t * 9.0)
        r_main = 0.28 * (1.0 - 0.25 * t)
        r_top = 0.09 * math.exp((t - 1.0) * 12.0) if t > 0.82 else 0.0
        r = r_main + r_base + r_top
        
        # Periodic bark ring ridges (leaf scar rings)
        num_rings = 48.0
        ring_wave = math.sin(t * num_rings * 2.0 * math.pi)
        # Asymmetric ring profile: steep top edge, sloped bottom
        ridge = 0.022 * math.pow(max(0.0, ring_wave), 0.6)
        return r + ridge

    num_trunk_steps = 140
    num_trunk_radial = 24

    trunk_vert_rings = []
    
    for i in range(num_trunk_steps + 1):
        t = i / float(num_trunk_steps)
        pos = trunk_path(t)
        tangent = trunk_tangent(t)
        
        # Build local coordinate frame
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.95:
            up = Vector((1, 0, 0))
        side = tangent.cross(up).normalized()
        normal = side.cross(tangent).normalized()
        
        rad = trunk_radius(t)
        ring_verts = []
        
        for j in range(num_trunk_radial):
            angle = (j / float(num_trunk_radial)) * 2.0 * math.pi
            
            # Subtle radial noise for rough bark surface
            noise = 1.0 + 0.025 * math.sin(angle * 7.0 + t * 30.0) + 0.015 * math.cos(angle * 13.0)
            r_final = rad * noise
            
            offset = (side * math.cos(angle) + normal * math.sin(angle)) * r_final
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
            
        trunk_vert_rings.append(ring_verts)

    # Bridge trunk rings into quads
    for i in range(num_trunk_steps):
        r1 = trunk_vert_rings[i]
        r2 = trunk_vert_rings[i+1]
        for j in range(num_trunk_radial):
            jn = (j + 1) % num_trunk_radial
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

    # Bottom cap
    bm.faces.new(reversed(trunk_vert_rings[0]))
    
    trunk_top_pos = trunk_path(1.0)
    trunk_top_dir = trunk_tangent(1.0)

    # ---------------------------------------------------------
    # 3. CROWN FIBER BASE (Rough fibrous sheath around frond roots)
    # ---------------------------------------------------------
    num_sheaths = 14
    for i in range(num_sheaths):
        angle = (i / float(num_sheaths)) * 2.0 * math.pi + random.uniform(-0.1, 0.1)
        z_offset = random.uniform(-0.4, 0.1)
        base_p = trunk_path(0.94) + trunk_top_dir * z_offset
        
        # Orientation matrix along trunk top
        rot_z = Matrix.Rotation(angle, 4, trunk_top_dir)
        rad_dir = rot_z @ Vector((1, 0, 0))
        
        # Build fibrous woven scale/mat
        v0 = bm.verts.new(base_p + rad_dir * 0.24 - trunk_top_dir * 0.1)
        v1 = bm.verts.new(base_p + rad_dir * 0.35 + trunk_top_dir * 0.25)
        v2 = bm.verts.new(base_p + rad_dir * 0.18 + trunk_top_dir * 0.6 + Vector((random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), 0)))
        v3 = bm.verts.new(base_p + rad_dir * 0.12 - trunk_top_dir * 0.05)
        
        bm.faces.new([v0, v1, v2, v3])

    # ---------------------------------------------------------
    # 4. PALM FRONDS (FEATHER PINNATE LEAVES)
    # ---------------------------------------------------------
    def generate_frond(stem_length, curveness, num_leaflets, droop_factor):
        """Creates a single palm frond mesh centered at origin along +Y axis."""
        f_bm = bmesh.new()
        
        stem_steps = 35
        stem_verts_left = []
        stem_verts_right = []
        stem_positions = []
        stem_tangents = []
        
        # 4a. Build central stem (Rachis)
        for i in range(stem_steps + 1):
            s = i / float(stem_steps)
            
            # Parabolic curve path with drooping tip
            y = s * stem_length
            z = math.sin(s * math.pi * 0.45) * curveness * stem_length - math.pow(s, 2.3) * droop_factor * stem_length
            x = math.sin(s * math.pi) * 0.15 * (1.0 - s)  # slight horizontal arch
            
            pos = Vector((x, y, z))
            stem_positions.append(pos)
            
            # Stem cross-section width tapering from thick base to thin tip
            w = 0.045 * (1.0 - 0.88 * s)
            h = 0.05 * (1.0 - 0.85 * s)
            
            vl = f_bm.verts.new(pos + Vector((-w, 0, -h * 0.5)))
            vr = f_bm.verts.new(pos + Vector((w, 0, -h * 0.5)))
            vt = f_bm.verts.new(pos + Vector((0, 0, h * 0.5)))
            
            stem_verts_left.append(vl)
            stem_verts_right.append(vr)
            
            if i > 0:
                p_prev = stem_positions[i-1]
                stem_tangents.append((pos - p_prev).normalized())
        stem_tangents.append(stem_tangents[-1])

        # Stem skinning
        for i in range(stem_steps):
            f_bm.faces.new([stem_verts_left[i], stem_verts_right[i], stem_verts_right[i+1], stem_verts_left[i+1]])

        # 4b. Generate Pinnate Leaflets along Rachis
        for i in range(2, stem_steps - 1):
            s = i / float(stem_steps)
            pos = stem_positions[i]
            tangent = stem_tangents[i]
            
            # Local reference frame for leaflets
            side = Vector((1, 0, 0))
            up = tangent.cross(side).normalized()
            side = up.cross(tangent).normalized()
            
            # Leaflet length profile (short at base, longest in middle, sharp taper at tip)
            if s < 0.2:
                l_factor = (s / 0.2) ** 0.8
            else:
                l_factor = math.sin((1.0 - (s - 0.2) / 0.8) * math.pi * 0.5) ** 0.7
                
            leaflet_len = 0.95 * l_factor * (1.0 + random.uniform(-0.05, 0.05))
            leaflet_width = 0.038 * (1.0 - 0.5 * s)
            
            # Angle of leaflets spreading out from stem
            spread_angle = math.radians(52.0 + 15.0 * s)
            # V-shape dihedral fold angle of palm leaflets
            v_fold_angle = math.radians(25.0)
            
            for side_dir in [-1, 1]:  # Left and Right leaflets
                # Compute direction vector for leaflet growth
                rot_spread = Matrix.Rotation(side_dir * spread_angle, 4, up)
                rot_v = Matrix.Rotation(-v_fold_angle if side_dir > 0 else v_fold_angle, 4, tangent)
                
                leaf_dir = (rot_spread @ rot_v @ side).normalized()
                
                # Leaflet droop under gravity
                leaf_droop = Vector((0, 0, -0.25 * (l_factor ** 1.5)))
                leaf_tip_dir = (leaf_dir + leaf_droop).normalized()
                
                # Leaflet geometry (3-vertex triangular blade with center fold ridge)
                p_base_inner = pos + side * (side_dir * 0.02)
                p_base_outer = pos + side * (side_dir * 0.02) + tangent * (leaflet_width * 0.5)
                p_mid = p_base_inner + leaf_tip_dir * (leaflet_len * 0.55) - up * 0.015
                p_tip = p_base_inner + leaf_tip_dir * leaflet_len - up * 0.04
                
                v_bi = f_bm.verts.new(p_base_inner)
                v_bo = f_bm.verts.new(p_base_outer)
                v_m  = f_bm.verts.new(p_mid)
                v_t  = f_bm.verts.new(p_tip)
                
                # Two faces for folded leaf profile
                f_bm.faces.new([v_bi, v_bo, v_m])
                f_bm.faces.new([v_bo, v_t, v_m])
                f_bm.faces.new([v_bi, v_m, v_t])

        return f_bm

    # ---------------------------------------------------------
    # 5. ASSEMBLE CROWN OF FRONDS
    # ---------------------------------------------------------
    # Crown arrangement parameters (Golden Ratio spiral distribution)
    num_fronds = 24
    golden_angle = 137.507764 * (math.pi / 180.0)
    
    # Define frond tiers for realistic vertical crown depth
    # (upper young fronds point up, middle spread out, lower old fronds droop down)
    for i in range(num_fronds):
        frac = i / float(num_fronds - 1)  # 0 (top/youngest) to 1 (bottom/oldest)
        
        # Radial orientation around Z axis
        yaw = i * golden_angle + random.uniform(-0.08, 0.08)
        
        # Pitch angle based on age/tier
        if frac < 0.25:
            # Top fronds: steep upward angle
            pitch = math.radians(random.uniform(48.0, 68.0))
            curveness = 0.35
            droop = 0.25
            length = random.uniform(3.6, 4.0)
        elif frac < 0.70:
            # Middle fronds: spreading outward
            pitch = math.radians(random.uniform(12.0, 35.0))
            curveness = 0.42
            droop = 0.45
            length = random.uniform(4.2, 4.6)
        else:
            # Bottom fronds: heavy downward droop
            pitch = math.radians(random.uniform(-25.0, 5.0))
            curveness = 0.48
            droop = 0.75
            length = random.uniform(3.8, 4.3)
            
        roll = math.radians(random.uniform(-10.0, 10.0))

        # Generate individual frond bmesh
        frond_bm = generate_frond(
            stem_length=length,
            curveness=curveness,
            num_leaflets=60,
            droop_factor=droop
        )
        
        # Compute transform matrix to attach frond to crown summit
        # Alignment with top of curved trunk
        t_up = trunk_top_dir
        t_side = Vector((1, 0, 0))
        t_forward = t_side.cross(t_up).normalized()
        t_side = t_up.cross(t_forward).normalized()
        
        trunk_align_mat = Matrix((
            (t_side.x, t_forward.x, t_up.x, 0),
            (t_side.y, t_forward.y, t_up.y, 0),
            (t_side.z, t_forward.z, t_up.z, 0),
            (0, 0, 0, 1)
        ))
        
        # Spiral placement offset along stem attachment point
        vert_attach_offset = Vector((0, 0, -0.35 * frac + random.uniform(-0.05, 0.05)))
        
        rot_mat = Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(pitch, 4, 'X') @ Matrix.Rotation(roll, 4, 'Y')
        trans_mat = Matrix.Translation(trunk_top_pos + vert_attach_offset)
        
        full_transform = trans_mat @ trunk_align_mat @ rot_mat
        
        # Transform and merge frond into main BMesh
        frond_bm.transform(full_transform)
        for v in frond_bm.verts:
            bm.verts.new(v.co)
        
        # Copy faces
        frond_bm.verts.ensure_lookup_table()
        vert_map = {v_old: v_new for v_old, v_new in zip(frond_bm.verts, bm.verts[-len(frond_bm.verts):])}
        for f in frond_bm.faces:
            bm.faces.new([vert_map[v] for v in f.verts])
            
        frond_bm.free()

    # ---------------------------------------------------------
    # 6. COCONUT CLUSTERS
    # ---------------------------------------------------------
    def create_coconut(center, scale=0.16):
        """Creates an ovoid coconut nut with slight triangular ridging."""
        c_bm = bmesh.new()
        u_steps = 12
        v_steps = 10
        
        c_verts = []
        for iv in range(v_steps + 1):
            v_frac = iv / float(v_steps)
            phi = v_frac * math.pi
            
            row = []
            for iu in range(u_steps):
                u_frac = iu / float(u_steps)
                theta = u_frac * 2.0 * math.pi
                
                # Ovoid ellipsoid shape
                rad_z = scale * 1.25 * math.cos(phi)
                r_xy = scale * math.sin(phi)
                
                # Triangular cross section characteristic of coconuts
                tri_ridge = 1.0 + 0.07 * math.cos(3.0 * theta)
                
                x = r_xy * math.cos(theta) * tri_ridge
                y = r_xy * math.sin(theta) * tri_ridge
                z = rad_z
                
                v = c_bm.verts.new(center + Vector((x, y, z)))
                row.append(v)
            c_verts.append(row)
            
        for iv in range(v_steps):
            r1 = c_verts[iv]
            r2 = c_verts[iv+1]
            for iu in range(u_steps):
                iun = (iu + 1) % u_steps
                c_bm.faces.new([r1[iu], r1[iun], r2[iun], r2[iu]])
                
        return c_bm

    # Generate 3 clusters of 2-4 coconuts hanging under crown
    num_clusters = 3
    for c_idx in range(num_clusters):
        cluster_angle = (c_idx / float(num_clusters)) * 2.0 * math.pi + 0.5
        cluster_base = trunk_top_pos + Vector((
            0.22 * math.cos(cluster_angle),
            0.22 * math.sin(cluster_angle),
            -0.2
        ))
        
        nuts_in_cluster = random.randint(2, 4)
        for n_idx in range(nuts_in_cluster):
            nut_offset = Vector((
                random.uniform(-0.12, 0.12),
                random.uniform(-0.12, 0.12),
                random.uniform(-0.18, -0.05)
            ))
            nut_center = cluster_base + nut_offset
            
            # Stem branch connecting nut to trunk
            v_stem_start = bm.verts.new(cluster_base)
            v_stem_end = bm.verts.new(nut_center + Vector((0, 0, 0.1)))
            
            nut_bm = create_coconut(nut_center, scale=random.uniform(0.14, 0.17))
            
            # Merge nut into master BMesh
            for v in nut_bm.verts:
                bm.verts.new(v.co)
            nut_bm.verts.ensure_lookup_table()
            v_map = {v_old: v_new for v_old, v_new in zip(nut_bm.verts, bm.verts[-len(nut_bm.verts):])}
            for f in nut_bm.faces:
                bm.faces.new([v_map[v] for v in f.verts])
            nut_bm.free()

    # ---------------------------------------------------------
    # 7. FINALIZE MESH OBJECT
    # ---------------------------------------------------------
    # Clean up geometry and compute smooth normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh_data = bpy.data.meshes.new("CoconutPalmMesh")
    bm.to_mesh(mesh_data)
    bm.free()
    
    palm_object = bpy.data.objects.new("Coconut_Palm_Tree", mesh_data)
    main_coll.objects.link(palm_object)
    
    # Activate and select object
    bpy.context.view_layer.objects.active = palm_object
    palm_object.select_set(True)
    
    # Enable smooth shading for organic look
    bpy.ops.object.shade_smooth()

create_coconut_palm()
