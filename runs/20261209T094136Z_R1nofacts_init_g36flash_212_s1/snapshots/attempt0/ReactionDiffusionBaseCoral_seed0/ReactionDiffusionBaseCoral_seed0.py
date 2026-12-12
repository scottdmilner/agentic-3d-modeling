import bpy
import bmesh
import mathutils
from mathutils import Vector, Noise
import math
import random

def create_coral_structure():
    # ---------------------------------------------------------
    # 0. Clear Scene
    # ---------------------------------------------------------
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    # Set random seed for reproducible procedural variations
    random.seed(42)

    # ---------------------------------------------------------
    # 1. Base Spherical Mesh Generation & Spatial Warping
    # ---------------------------------------------------------
    # Create base icosphere to sample cellular seed points
    bm_ico = bmesh.new()
    bmesh.ops.create_icosphere(bm_ico, subdivisions=4, radius=1.0)
    
    bm_ico.verts.ensure_lookup_table()
    bm_ico.faces.ensure_lookup_table()

    # Displace icosphere vertices to vary spatial density (multi-scale cell sizes)
    for v in bm_ico.verts:
        p = v.co.copy()
        # Multi-frequency noise warp
        n_warp1 = Noise.noise_vector(p * 1.8) * 0.30
        n_warp2 = Noise.noise_vector(p * 4.2) * 0.12
        p_warped = (p + n_warp1 + n_warp2).normalized()
        v.co = p_warped

    bm_ico.normal_update()

    # ---------------------------------------------------------
    # 2. Dual Mesh Construction (Organic Voronoi Cells)
    # ---------------------------------------------------------
    bm_dual = bmesh.new()
    
    # Map each face of the warped icosphere to a vertex in the dual mesh
    face_to_dual_vert = {}
    for f in bm_ico.faces:
        dv = bm_dual.verts.new(f.calc_center_median())
        face_to_dual_vert[f] = dv

    # For each vertex in the icosphere, order surrounding faces radially to form dual polygons
    for v in bm_ico.verts:
        link_faces = v.link_faces
        if len(link_faces) < 3:
            continue
        
        v_co = v.co
        v_norm = v.normal
        if v_norm.length < 1e-5:
            continue
        v_norm = v_norm.normalized()
        
        # Reference vector orthogonal to v_norm for polar angle calculation
        ref_vec = link_faces[0].calc_center_median() - v_co
        ref_vec = ref_vec - v_norm * ref_vec.dot(v_norm)
        if ref_vec.length < 1e-5:
            continue
        ref_vec = ref_vec.normalized()
        binormal = v_norm.cross(ref_vec).normalized()
        
        def face_angle(f):
            f_vec = f.calc_center_median() - v_co
            f_vec = (f_vec - v_norm * f_vec.dot(v_norm)).normalized()
            x = f_vec.dot(ref_vec)
            y = f_vec.dot(binormal)
            return math.atan2(y, x)
            
        sorted_faces = sorted(link_faces, key=face_angle)
        dual_verts = [face_to_dual_vert[f] for f in sorted_faces]
        
        try:
            bm_dual.faces.new(dual_verts)
        except ValueError:
            pass

    bm_ico.free()

    bm_dual.verts.ensure_lookup_table()
    bm_dual.faces.ensure_lookup_table()
    bm_dual.normal_update()

    # ---------------------------------------------------------
    # 3. Dome Shape Deformation & Undercut Profile
    # ---------------------------------------------------------
    def deform_to_dome(dir_vec):
        d = dir_vec.normalized()
        x, y, z = d.x, d.y, d.z
        
        # Zenith angle from top zenith (0 at top, pi at bottom)
        zenith = math.acos(max(-1.0, min(1.0, z)))
        
        # Multi-scale 3D organic lobe noise
        n_macro = Noise.fractal(d * 1.5, H=0.6, lacunarity=2.0, octaves=4)
        n_med = Noise.fractal(d * 4.2, H=0.5, lacunarity=2.1, octaves=3)
        n_fine = Noise.noise(d * 9.0) * 0.04
        
        lobe_disp = n_macro * 0.38 + n_med * 0.12 + n_fine
        
        # Dome profile formulation
        if zenith < math.pi * 0.52:
            progress = zenith / (math.pi * 0.52)
            r_base = 2.4 * math.sin(progress * (math.pi / 2)) ** 0.65
            z_base = 1.8 * math.cos(progress * (math.pi / 2))
        else:
            # Undercut at base (curves inward creating dark shadow region at bottom)
            progress = (zenith - math.pi * 0.52) / (math.pi * 0.48)
            progress = min(1.0, max(0.0, progress))
            
            r_base = 2.4 * (1.0 - 0.40 * (progress ** 1.4))
            z_base = -0.35 * (progress ** 0.85)
            
        horiz = Vector((x, y))
        if horiz.length > 1e-6:
            horiz.normalize()
        else:
            horiz = Vector((1, 0))
            
        r_final = max(0.1, r_base + lobe_disp)
        pz = max(0.0, z_base + 0.35 + lobe_disp * 0.3)
        
        px = horiz.x * r_final
        py = horiz.y * r_final
        
        return Vector((px, py, pz))

    # Apply dome deformation to dual mesh vertices
    for v in bm_dual.verts:
        v.co = deform_to_dome(v.co)

    bm_dual.normal_update()

    # ---------------------------------------------------------
    # 4. Deep Pitted Cell & Interconnecting Ridge Construction
    # ---------------------------------------------------------
    bm_coral = bmesh.new()

    # Map shared dual mesh vertices to target coral mesh vertices
    dual_vert_map = {}
    for v in bm_dual.verts:
        dual_vert_map[v] = bm_coral.verts.new(v.co)

    bm_coral.verts.ensure_lookup_table()

    # Construct concave corallite pits and raised ridges for each cellular face
    for f in bm_dual.faces:
        C = f.calc_center_median()
        N = f.normal.copy()
        if N.length < 1e-5:
            continue
        N.normalize()
        
        outer_verts = [dual_vert_map[v] for v in f.verts]
        num_v = len(outer_verts)
        if num_v < 3:
            continue

        # Cell size & depth noise modulation
        cell_noise = Noise.fractal(C * 2.8, H=0.5, lacunarity=2.0, octaves=3)
        cn = max(0.0, min(1.0, (cell_noise + 0.8) * 0.6))
        
        # Smoothly fade pit depth near base (Z < 0.3) to seal bottom smoothly
        height_fade = min(1.0, max(0.0, C.z / 0.35))
        
        ridge_margin = 0.20 + 0.10 * cn
        pit_depth_1 = (0.16 + 0.08 * cn) * height_fade
        pit_depth_2 = (0.10 + 0.06 * cn) * height_fade
        
        # Inner pit ring vertices
        inner_verts = []
        for v_orig in f.verts:
            v_dir = v_orig.co - C
            p_in = C + v_dir * (1.0 - ridge_margin) - N * pit_depth_1
            v_inner = bm_coral.verts.new(p_in)
            inner_verts.append(v_inner)
            
        # Deep center vertex for septa / concave cell floor
        p_deep = C - N * (pit_depth_1 + pit_depth_2)
        v_deep = bm_coral.verts.new(p_deep)
        
        # Build cell wall quads (interconnecting ridges to inner cell walls)
        for i in range(num_v):
            i_next = (i + 1) % num_v
            v_out1 = outer_verts[i]
            v_out2 = outer_verts[i_next]
            v_in2 = inner_verts[i_next]
            v_in1 = inner_verts[i]
            
            try:
                bm_coral.faces.new([v_out1, v_out2, v_in2, v_in1])
            except ValueError:
                pass

        # Build radiating concave cell floor triangles (septa structure)
        for i in range(num_v):
            i_next = (i + 1) % num_v
            v_in1 = inner_verts[i]
            v_in2 = inner_verts[i_next]
            
            try:
                bm_coral.faces.new([v_in1, v_in2, v_deep])
            except ValueError:
                pass

    bm_dual.free()

    bm_coral.verts.ensure_lookup_table()
    bm_coral.faces.ensure_lookup_table()
    bm_coral.normal_update()

    # ---------------------------------------------------------
    # 5. Convert to Object & Add Modifiers
    # ---------------------------------------------------------
    mesh = bpy.data.meshes.new("Coral_Mesh")
    coral_obj = bpy.data.objects.new("Coral_Structure", mesh)
    bpy.context.collection.objects.link(coral_obj)

    bm_coral.to_mesh(mesh)
    bm_coral.free()

    # Enable smooth shading across all polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision Surface Modifier (sculpts sharp polyhedral pits into smooth organic corallites)
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Procedural Micro-Porous Texture Displacement
    porous_tex = bpy.data.textures.new(name="Coral_Porous_Tex", type='CLOUDS')
    porous_tex.noise_scale = 0.05
    porous_tex.noise_depth = 3

    displace = coral_obj.modifiers.new(name="MicroPorous_Detail", type='DISPLACE')
    displace.texture = porous_tex
    displace.strength = 0.018
    displace.mid_level = 0.5

    # ---------------------------------------------------------
    # 6. Coral Surface Material
    # ---------------------------------------------------------
    mat = bpy.data.materials.new(name="Organic_White_Coral")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    principled = nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = (0.94, 0.93, 0.89, 1.0)
        principled.inputs["Roughness"].default_value = 0.38
        if "Subsurface Weight" in principled.inputs:
            principled.inputs["Subsurface Weight"].default_value = 0.15
            
    coral_obj.data.materials.append(mat)
    
    # Position object neatly at scene center
    coral_obj.location = (0, 0, 0)

create_coral_structure()
