import bpy
import bmesh
import math
from mathutils import Vector

def build_cocktail_bar_table():
    # Clear default scene completely
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for m in bpy.data.meshes:
        bpy.data.meshes.remove(m)
    for c in bpy.data.cameras:
        bpy.data.cameras.remove(c)
    for l in bpy.data.lights:
        bpy.data.lights.remove(l)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

    bm = bmesh.new()

    # Helper function to generate rotational lathe geometry in BMESH
    def add_lathe(profile, segments=64):
        clean_profile = []
        for pt in profile:
            if not clean_profile or (abs(clean_profile[-1][0] - pt[0]) > 1e-5 or abs(clean_profile[-1][1] - pt[1]) > 1e-5):
                clean_profile.append(pt)
        
        rings = []
        for r, z in clean_profile:
            if abs(r) < 1e-5:
                v = bm.verts.new((0.0, 0.0, z))
                rings.append([v] * segments)
            else:
                ring = []
                for s in range(segments):
                    angle = 2.0 * math.pi * s / segments
                    x = r * math.cos(angle)
                    y = r * math.sin(angle)
                    ring.append(bm.verts.new((x, y, z)))
                rings.append(ring)
        
        for i in range(len(rings) - 1):
            r1 = rings[i]
            r2 = rings[i+1]
            
            p1_is_pole = (r1[0] == r1[1])
            p2_is_pole = (r2[0] == r2[1])
            
            if p1_is_pole and p2_is_pole:
                continue
            elif p1_is_pole:
                pole_v = r1[0]
                for s in range(segments):
                    s_next = (s + 1) % segments
                    bm.faces.new((pole_v, r2[s], r2[s_next]))
            elif p2_is_pole:
                pole_v = r2[0]
                for s in range(segments):
                    s_next = (s + 1) % segments
                    bm.faces.new((r1[s], pole_v, r1[s_next]))
            else:
                for s in range(segments):
                    s_next = (s + 1) % segments
                    bm.faces.new((r1[s], r2[s], r2[s_next], r1[s_next]))

    # 1. PEDESTAL BASE & CENTRAL STEM PROFILE
    pedestal_profile = []
    
    # Bottom floor recess & rubber pad rim
    pedestal_profile.append((0.0, 0.002))
    pedestal_profile.append((0.21, 0.002))
    pedestal_profile.append((0.22, 0.0))
    pedestal_profile.append((0.238, 0.0))
    
    # Base outer wide rounded foot rim
    pedestal_profile.append((0.242, 0.004))
    pedestal_profile.append((0.242, 0.010))
    pedestal_profile.append((0.238, 0.018))
    
    # Smooth trumpet flare from wide base to slender stem
    num_flare_pts = 24
    z_flare_start = 0.018
    z_flare_end = 0.22
    r_flare_start = 0.238
    r_flare_end = 0.024
    
    for i in range(1, num_flare_pts):
        t = i / num_flare_pts
        r = r_flare_end + (r_flare_start - r_flare_end) * ((1.0 - t) ** 3.2)
        z = z_flare_start + (z_flare_end - z_flare_start) * t
        pedestal_profile.append((r, z))
        
    # Central stem with subtle elegant waist
    num_stem_pts = 20
    z_stem_start = 0.22
    z_stem_end = 0.88
    for i in range(0, num_stem_pts + 1):
        t = i / num_stem_pts
        z = z_stem_start + (z_stem_end - z_stem_start) * t
        r = 0.024 - 0.0025 * math.sin(math.pi * t)
        pedestal_profile.append((r, z))
        
    # Upper stem flare under tabletop mounting flange
    num_top_flare = 12
    z_top_start = 0.88
    z_top_end = 1.015
    for i in range(1, num_top_flare + 1):
        t = i / num_top_flare
        z = z_top_start + (z_top_end - z_top_start) * t
        r = 0.0215 + 0.070 * (t ** 2.4)
        pedestal_profile.append((r, z))
        
    # Under-table mounting flange plate
    pedestal_profile.append((0.095, 1.015))
    pedestal_profile.append((0.095, 1.020))
    pedestal_profile.append((0.0, 1.020))
    
    add_lathe(pedestal_profile, segments=64)

    # 2. CIRCULAR TABLETOP PROFILE
    tabletop_profile = []
    z_tb_bottom = 1.020
    z_tb_top = 1.050
    r_top = 0.320  # 64 cm total diameter
    
    tabletop_profile.append((0.0, z_tb_bottom))
    tabletop_profile.append((0.295, z_tb_bottom))
    # Bottom edge chamfer
    tabletop_profile.append((0.315, z_tb_bottom + 0.003))
    tabletop_profile.append((r_top, z_tb_bottom + 0.007))
    # Outer side rim
    tabletop_profile.append((r_top, z_tb_top - 0.007))
    # Top edge chamfer
    tabletop_profile.append((0.315, z_tb_top - 0.003))
    tabletop_profile.append((0.295, z_tb_top))
    
    # Decorative subtle inlay ring on tabletop surface
    tabletop_profile.append((0.282, z_tb_top))
    tabletop_profile.append((0.280, z_tb_top - 0.0015))
    tabletop_profile.append((0.277, z_tb_top - 0.0015))
    tabletop_profile.append((0.275, z_tb_top))
    
    tabletop_profile.append((0.0, z_tb_top))
    
    add_lathe(tabletop_profile, segments=64)

    # 3. FOOTREST ASSEMBLY (STEM COLLAR, RING & SPOKES)
    z_fr = 0.280
    r_collar = 0.029
    collar_profile = [
        (0.0235, z_fr - 0.020),
        (r_collar, z_fr - 0.016),
        (r_collar, z_fr + 0.016),
        (0.0235, z_fr + 0.020)
    ]
    add_lathe(collar_profile, segments=64)

    # Footrest Ring (Torus)
    r_ring_major = 0.175
    r_ring_minor = 0.011
    major_seg = 64
    minor_seg = 16
    
    for i in range(major_seg):
        a1 = 2.0 * math.pi * i / major_seg
        a2 = 2.0 * math.pi * (i + 1) / major_seg
        cos1, sin1 = math.cos(a1), math.sin(a1)
        cos2, sin2 = math.cos(a2), math.sin(a2)
        
        ring1 = []
        ring2 = []
        for j in range(minor_seg):
            ma = 2.0 * math.pi * j / minor_seg
            mc, ms = math.cos(ma), math.sin(ma)
            
            r1 = r_ring_major + r_ring_minor * mc
            z1 = z_fr + r_ring_minor * ms
            ring1.append(bm.verts.new((r1 * cos1, r1 * sin1, z1)))
            
            r2 = r_ring_major + r_ring_minor * mc
            z2 = z_fr + r_ring_minor * ms
            ring2.append(bm.verts.new((r2 * cos2, r2 * sin2, z2)))
            
        for j in range(minor_seg):
            j_next = (j + 1) % minor_seg
            bm.faces.new((ring1[j], ring2[j], ring2[j_next], ring1[j_next]))

    # 4 Radial Support Spokes
    spoke_radius = 0.0075
    spoke_segs = 12
    num_spokes = 4
    
    for k in range(num_spokes):
        angle = 2.0 * math.pi * k / num_spokes
        ca, sa = math.cos(angle), math.sin(angle)
        
        p_start = Vector((r_collar * ca, r_collar * sa, z_fr))
        p_end = Vector(((r_ring_major - r_ring_minor) * ca, (r_ring_major - r_ring_minor) * sa, z_fr))
        
        v_dir = (p_end - p_start).normalized()
        up = Vector((0, 0, 1))
        tangent = v_dir.cross(up).normalized()
        bitangent = v_dir.cross(tangent).normalized()
        
        r1_verts = []
        r2_verts = []
        for s in range(spoke_segs):
            sa_sp = 2.0 * math.pi * s / spoke_segs
            off = (tangent * math.cos(sa_sp) + bitangent * math.sin(sa_sp)) * spoke_radius
            r1_verts.append(bm.verts.new(p_start + off))
            r2_verts.append(bm.verts.new(p_end + off))
            
        for s in range(spoke_segs):
            s_next = (s + 1) % spoke_segs
            bm.faces.new((r1_verts[s], r2_verts[s], r2_verts[s_next], r1_verts[s_next]))

    # FINALIZE MESH & OBJECT SETUP
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("CocktailBarTableMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("CocktailBarTable", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bpy.ops.object.shade_smooth()

    return obj

build_cocktail_bar_table()