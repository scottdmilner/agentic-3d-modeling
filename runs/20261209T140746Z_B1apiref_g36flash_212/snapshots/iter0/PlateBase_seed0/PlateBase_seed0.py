import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    """Removes default objects and clears orphan data."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
        
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)

def generate_plate_profile():
    """
    Generates a precise list of (r, z, is_foot_ring) tuples defining
    the cross-section of a ceramic dinner plate from top center
    around the outer lip to bottom center.
    """
    profile = []
    
    # 1. Top surface: center (r=0.002) to outer rim top (r=0.133)
    N_top = 36
    for i in range(N_top):
        t = i / (N_top - 1)
        r = 0.002 + t * (0.133 - 0.002)
        if r < 0.075:
            # Main central basin (well)
            z = 0.0070 + 0.0006 * (r / 0.075) ** 2
        elif r < 0.095:
            # Smooth transition curve from well up to rim
            u = (r - 0.075) / (0.095 - 0.075)
            s = u * u * (3.0 - 2.0 * u)
            z = 0.0076 + s * (0.0130 - 0.0076)
        else:
            # Flared rim sloping gently upwards
            u = (r - 0.095) / (0.133 - 0.095)
            z = 0.0130 + 0.0062 * math.sin(u * math.pi * 0.5)
        profile.append((r, z, False))
        
    # 2. Outer Lip / Rounded Edge Profile
    N_lip = 8
    r_center = 0.133
    z_center = 0.0162
    lip_radius = 0.0030
    for i in range(1, N_lip):
        angle = (math.pi * 0.5) - (i / N_lip) * math.pi
        r = r_center + lip_radius * math.cos(angle)
        z = z_center + lip_radius * math.sin(angle)
        profile.append((r, z, False))
        
    # 3. Bottom surface & Foot Ring: r=0.133 back to r=0.002
    N_bot = 42
    for i in range(N_bot):
        t = i / (N_bot - 1)
        r = 0.133 - t * (0.133 - 0.002)
        
        is_foot = False
        if r > 0.082:
            # Underside of rim with ~4.5mm wall thickness
            if r >= 0.095:
                u = (r - 0.095) / (0.133 - 0.095)
                z_top_ref = 0.0130 + 0.0062 * math.sin(u * math.pi * 0.5)
            else:
                u_w = (r - 0.075) / (0.095 - 0.075)
                s_w = u_w * u_w * (3.0 - 2.0 * u_w)
                z_top_ref = 0.0076 + s_w * (0.0130 - 0.0076)
            z = z_top_ref - 0.0045
        elif r > 0.079:
            # Outer slope descending into the foot ring
            u = (r - 0.079) / (0.082 - 0.079)
            z = 0.0035 + u * (0.0080 - 0.0035)
        elif r >= 0.071:
            # Base / Foot ring (touches table surface at Z=0)
            is_foot = True
            if 0.073 <= r <= 0.077:
                z = 0.0000
            elif r > 0.077:
                u = (r - 0.077) / (0.079 - 0.077)
                z = u * u * 0.0035
            else:
                u = (0.073 - r) / (0.073 - 0.071)
                z = u * u * 0.0035
        elif r > 0.065:
            # Inner foot ring curve up to recessed bottom
            u = (r - 0.065) / (0.071 - 0.065)
            z = 0.0045 + (1.0 - u) * (0.0035 - 0.0045)
        else:
            # Recessed bottom center
            z = 0.0045 + 0.0003 * (1.0 - (r / 0.065) ** 2)
            
        profile.append((r, z, is_foot))
        
    return profile

def build_plate_mesh():
    clear_scene()
    
    # -------------------------------------------------------------------------
    # Materials Setup
    # -------------------------------------------------------------------------
    # 1. Main Pale Mint Blue-Gray Glaze Material
    mint_mat = bpy.data.materials.new(name="MintCeramicGlaze")
    nodes_mint = mint_mat.node_tree.nodes
    bsdf_mint = next(n for n in nodes_mint if n.type == 'BSDF_PRINCIPLED')
    if "Base Color" in bsdf_mint.inputs:
        bsdf_mint.inputs["Base Color"].default_value = (0.62, 0.76, 0.73, 1.0)
    if "Roughness" in bsdf_mint.inputs:
        bsdf_mint.inputs["Roughness"].default_value = 0.12
    if "Subsurface Weight" in bsdf_mint.inputs:
        bsdf_mint.inputs["Subsurface Weight"].default_value = 0.04
    if "Subsurface Radius" in bsdf_mint.inputs:
        bsdf_mint.inputs["Subsurface Radius"].default_value = (0.62, 0.76, 0.73)

    # 2. Dark Base Ring (Unglazed Ceramic Foot) Material
    dark_ring_mat = bpy.data.materials.new(name="DarkBaseRing")
    nodes_dark = dark_ring_mat.node_tree.nodes
    bsdf_dark = next(n for n in nodes_dark if n.type == 'BSDF_PRINCIPLED')
    if "Base Color" in bsdf_dark.inputs:
        bsdf_dark.inputs["Base Color"].default_value = (0.12, 0.10, 0.09, 1.0)
    if "Roughness" in bsdf_dark.inputs:
        bsdf_dark.inputs["Roughness"].default_value = 0.70

    # -------------------------------------------------------------------------
    # Geometry Construction via BMesh
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    profile = generate_plate_profile()
    SEGMENTS = 72
    
    # Generate vertices along radial slices
    verts_grid = []
    for r, z, is_foot in profile:
        row = []
        for s in range(SEGMENTS):
            angle = (2.0 * math.pi * s) / SEGMENTS
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            row.append(v)
        verts_grid.append(row)
        
    # Build quad faces between profile rings
    for i in range(len(profile) - 1):
        is_foot_segment = profile[i][2] or profile[i+1][2]
        mat_idx = 1 if is_foot_segment else 0
        
        for s in range(SEGMENTS):
            s_next = (s + 1) % SEGMENTS
            v1 = verts_grid[i][s]
            v2 = verts_grid[i][s_next]
            v3 = verts_grid[i+1][s_next]
            v4 = verts_grid[i+1][s]
            
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = mat_idx

    # Fill Top Center Cap (r ~ 0.002)
    v_top_center = bm.verts.new((0.0, 0.0, profile[0][1]))
    for s in range(SEGMENTS):
        s_next = (s + 1) % SEGMENTS
        f = bm.faces.new((v_top_center, verts_grid[0][s_next], verts_grid[0][s]))
        f.material_index = 0

    # Fill Bottom Center Cap (r ~ 0.002)
    v_bot_center = bm.verts.new((0.0, 0.0, profile[-1][1]))
    for s in range(SEGMENTS):
        s_next = (s + 1) % SEGMENTS
        f = bm.faces.new((v_bot_center, verts_grid[-1][s], verts_grid[-1][s_next]))
        f.material_index = 0

    # Clean up geometry and recalc normals
    bmesh.ops.recalc_face_normals(bm)
    
    # Create object and mesh
    mesh_data = bpy.data.meshes.new("DinnerPlateMesh")
    bm.to_mesh(mesh_data)
    bm.free()
    
    plate_obj = bpy.data.objects.new("DinnerPlate", mesh_data)
    bpy.context.collection.objects.link(plate_obj)
    
    # Assign Material Slots
    plate_obj.data.materials.append(mint_mat)
    plate_obj.data.materials.append(dark_ring_mat)
    
    # Shade Smooth
    for poly in plate_obj.data.polygons:
        poly.use_smooth = True
        
    # Add Subdivision Surface Modifier for high quality curves
    subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # Ensure active object selection
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)

build_plate_mesh()
