import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Remove default scene objects."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def set_bsdf_input(bsdf, input_name, value):
    """Safely set a BSDF node input if it exists."""
    if input_name in bsdf.inputs:
        bsdf.inputs[input_name].default_value = value

def create_materials():
    """Create materials for fabric shade, dark metal frame, gold trim, and bulb."""
    mats = {}

    # 1. Translucent Pinkish-White Fabric Material
    mat_fabric = bpy.data.materials.new(name="Fabric_PinkishWhite")
    mat_fabric.use_nodes = True
    bsdf = mat_fabric.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_input(bsdf, 'Base Color', (0.96, 0.90, 0.92, 1.0))
        set_bsdf_input(bsdf, 'Roughness', 0.55)
        set_bsdf_input(bsdf, 'Subsurface Weight', 0.35)
        set_bsdf_input(bsdf, 'Subsurface Scale', 0.05)
        set_bsdf_input(bsdf, 'Subsurface Radius', (0.98, 0.76, 0.80))
        set_bsdf_input(bsdf, 'Transmission Weight', 0.25)
    mats['fabric'] = mat_fabric

    # 2. Dark Metal Material (Rod, Canopy, Wire Frame)
    mat_metal = bpy.data.materials.new(name="Dark_Metal")
    mat_metal.use_nodes = True
    bsdf = mat_metal.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_input(bsdf, 'Base Color', (0.04, 0.04, 0.045, 1.0))
        set_bsdf_input(bsdf, 'Metallic', 0.92)
        set_bsdf_input(bsdf, 'Roughness', 0.25)
    mats['metal'] = mat_metal

    # 3. Muted Gold Trim Material
    mat_gold = bpy.data.materials.new(name="Gold_Trim")
    mat_gold.use_nodes = True
    bsdf = mat_gold.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_input(bsdf, 'Base Color', (0.75, 0.58, 0.28, 1.0))
        set_bsdf_input(bsdf, 'Metallic', 0.85)
        set_bsdf_input(bsdf, 'Roughness', 0.35)
    mats['gold'] = mat_gold

    # 4. Light Bulb Glass / Emission
    mat_bulb = bpy.data.materials.new(name="Bulb_WarmLight")
    mat_bulb.use_nodes = True
    bsdf = mat_bulb.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_input(bsdf, 'Base Color', (1.0, 0.95, 0.85, 1.0))
        set_bsdf_input(bsdf, 'Emission Color', (1.0, 0.88, 0.7, 1.0))
        set_bsdf_input(bsdf, 'Emission Strength', 4.0)
    mats['bulb'] = mat_bulb

    return mats

def apply_smooth_shading(obj):
    """Set polygon smooth shading on a mesh object."""
    if obj and obj.type == 'MESH':
        for p in obj.data.polygons:
            p.use_smooth = True

def build_fabric_shade(mats):
    """Procedurally generate a flared fabric shade with draped folds and scalloped bottom hem."""
    mesh = bpy.data.meshes.new("FabricShadeMesh")
    obj = bpy.data.objects.new("FabricShade", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Parameters
    N_scallops = 12
    Nu = 192  # radial resolution (divisible by N_scallops)
    Nv = 40   # vertical resolution
    
    H = 0.38            # Total height
    R_bottom = 0.35     # Base mean radius
    R_top = 0.14        # Top mean radius
    A_fold = 0.025      # Radial depth of draped folds
    A_scallop = 0.028   # Vertical amplitude of scallops

    grid_verts = []

    for i in range(Nv + 1):
        v = i / Nv  # 0 at bottom, 1 at top
        row = []
        
        # Flare profile curvature (bell-shape curve)
        r_profile = R_bottom + (R_top - R_bottom) * (v**0.82) - 0.02 * math.sin(math.pi * v)
        
        # Attenuate fold amplitude towards top
        fold_amp = A_fold * ((1.0 - 0.55 * v) ** 1.2)
        scallop_z_amp = A_scallop * ((1.0 - v) ** 1.8)

        for j in range(Nu):
            u = j / Nu
            theta = 2.0 * math.pi * u
            
            # Harmonic fold modulation
            wave = math.cos(N_scallops * theta)
            
            r = r_profile + fold_amp * wave
            z = v * H + scallop_z_amp * wave
            
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            
            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid_verts.append(row)

    # Build Quad Faces
    for i in range(Nv):
        for j in range(Nu):
            j_next = (j + 1) % Nu
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j_next]
            v3 = grid_verts[i + 1][j_next]
            v4 = grid_verts[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(mesh)
    bm.free()

    apply_smooth_shading(obj)
    obj.data.materials.append(mats['fabric'])

    # Add Modifiers for thickness and silky smoothness
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.003
    mod_solid.offset = 0.0

    mod_subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_subsurf.levels = 2
    mod_subsurf.render_levels = 2

    return obj, N_scallops, Nu, R_bottom, A_fold, A_scallop

def build_scallop_piping_and_tassels(mats, N_scallops, Nu, R_bottom, A_fold, A_scallop):
    """Create decorative fabric piping trim along the scalloped bottom and drop tassels."""
    curve_data = bpy.data.curves.new("ScallopTrimCurve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.004
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new('POLY')
    spline.use_cyclic_u = True
    spline.points.add(Nu - 1)

    for j in range(Nu):
        u = j / Nu
        theta = 2.0 * math.pi * u
        wave = math.cos(N_scallops * theta)
        
        r = (R_bottom + A_fold * wave) * 1.002
        z = A_scallop * wave
        
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        spline.points[j].co = (x, y, z, 1.0)

    trim_obj = bpy.data.objects.new("ScallopPiping", curve_data)
    trim_obj.data.materials.append(mats['gold'])
    bpy.context.collection.objects.link(trim_obj)

    # Convert curve to mesh
    bpy.context.view_layer.objects.active = trim_obj
    trim_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    trim_obj.select_set(False)

    # Hanging Tassels / Beads at Scallop Dips
    for k in range(N_scallops):
        theta_dip = (2 * k + 1) * math.pi / N_scallops
        r_dip = R_bottom - A_fold
        z_dip = -A_scallop
        
        x_dip = r_dip * math.cos(theta_dip)
        y_dip = r_dip * math.sin(theta_dip)

        # Drop bead
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.006, 
            location=(x_dip, y_dip, z_dip - 0.014)
        )
        bead = bpy.context.active_object
        bead.name = f"TasselBead_{k}"
        bead.scale = (0.7, 0.7, 1.8)
        bead.data.materials.append(mats['gold'])
        apply_smooth_shading(bead)

        # Cap above bead
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.0035,
            depth=0.012,
            location=(x_dip, y_dip, z_dip - 0.005)
        )
        cap = bpy.context.active_object
        cap.name = f"TasselCap_{k}"
        cap.data.materials.append(mats['gold'])
        apply_smooth_shading(cap)

def build_spider_wire_frame(mats, z_top=0.38, r_top=0.14):
    """Build thin metallic wire spider frame visible at top of shade."""
    # Outer Frame Ring
    bpy.ops.mesh.primitive_torus_add(
        major_radius=r_top,
        minor_radius=0.0025,
        major_segments=48,
        minor_segments=12,
        location=(0, 0, z_top)
    )
    outer_ring = bpy.context.active_object
    outer_ring.name = "WireFrame_OuterRing"
    outer_ring.data.materials.append(mats['metal'])
    apply_smooth_shading(outer_ring)

    # Central Hub Ring
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.018,
        depth=0.02,
        location=(0, 0, z_top)
    )
    hub = bpy.context.active_object
    hub.name = "WireFrame_Hub"
    hub.data.materials.append(mats['metal'])
    apply_smooth_shading(hub)

    # Radial Wire Spokes (4 spokes)
    num_spokes = 4
    for i in range(num_spokes):
        angle = i * (2.0 * math.pi / num_spokes)
        spoke_len = r_top - 0.018
        mid_r = 0.018 + spoke_len / 2.0
        
        sx = mid_r * math.cos(angle)
        sy = mid_r * math.sin(angle)

        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.002,
            depth=spoke_len,
            location=(sx, sy, z_top)
        )
        spoke = bpy.context.active_object
        spoke.name = f"WireFrame_Spoke_{i}"
        spoke.rotation_euler = (math.pi / 2.0, 0, angle + math.pi / 2.0)
        spoke.data.materials.append(mats['metal'])
        apply_smooth_shading(spoke)

def build_internal_fixture_and_bulb(mats, z_top=0.38):
    """Build internal light socket and warm bulb inside shade."""
    # Socket Housing
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.022,
        depth=0.06,
        location=(0, 0, z_top - 0.03)
    )
    socket = bpy.context.active_object
    socket.name = "LightSocket"
    socket.data.materials.append(mats['metal'])
    apply_smooth_shading(socket)

    # Socket Decorative Ring
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.024,
        minor_radius=0.003,
        location=(0, 0, z_top - 0.05)
    )
    s_ring = bpy.context.active_object
    s_ring.name = "SocketRing"
    s_ring.data.materials.append(mats['gold'])
    apply_smooth_shading(s_ring)

    # Glass Bulb
    bpy.ops.mesh.primitive_uv_sphere_add(
        radius=0.038,
        location=(0, 0, z_top - 0.11)
    )
    bulb = bpy.context.active_object
    bulb.name = "LightBulb"
    bulb.scale = (1.0, 1.0, 1.25)
    bulb.data.materials.append(mats['bulb'])
    apply_smooth_shading(bulb)

def build_suspension_rod_and_canopy(mats, z_shade_top=0.38, z_ceiling=1.25):
    """Build dark vertical suspension rod and turned ceiling canopy."""
    # Decorative Collar above Shade
    bpy.ops.mesh.primitive_cone_add(
        radius1=0.025,
        radius2=0.012,
        depth=0.03,
        location=(0, 0, z_shade_top + 0.015)
    )
    collar = bpy.context.active_object
    collar.name = "RodCollar"
    collar.data.materials.append(mats['metal'])
    apply_smooth_shading(collar)

    # Central Suspension Rod
    rod_len = z_ceiling - (z_shade_top + 0.03)
    rod_z = z_shade_top + 0.03 + rod_len / 2.0
    
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0075,
        depth=rod_len,
        location=(0, 0, rod_z)
    )
    rod = bpy.context.active_object
    rod.name = "SuspensionRod"
    rod.data.materials.append(mats['metal'])
    apply_smooth_shading(rod)

    # Ceiling Canopy Base Plate
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.075,
        depth=0.01,
        location=(0, 0, z_ceiling - 0.005)
    )
    canopy_base = bpy.context.active_object
    canopy_base.name = "CanopyBase"
    canopy_base.data.materials.append(mats['metal'])
    apply_smooth_shading(canopy_base)

    # Canopy Turned Cup
    bpy.ops.mesh.primitive_cone_add(
        radius1=0.02,
        radius2=0.055,
        depth=0.035,
        location=(0, 0, z_ceiling - 0.025)
    )
    canopy_cup = bpy.context.active_object
    canopy_cup.name = "CanopyCup"
    canopy_cup.data.materials.append(mats['metal'])
    apply_smooth_shading(canopy_cup)

def main():
    clear_scene()
    mats = create_materials()

    # 1. Main Fabric Shade
    shade_obj, n_scallops, nu, r_bot, a_fold, a_scallop = build_fabric_shade(mats)

    # 2. Bottom Scalloped Trim & Tassels
    build_scallop_piping_and_tassels(mats, n_scallops, nu, r_bot, a_fold, a_scallop)

    # 3. Top Wire Spider Frame
    build_spider_wire_frame(mats, z_top=0.38, r_top=0.14)

    # 4. Internal Fixture & Warm Bulb
    build_internal_fixture_and_bulb(mats, z_top=0.38)

    # 5. Vertical Suspension Rod & Ceiling Mount
    build_suspension_rod_and_canopy(mats, z_shade_top=0.38, z_ceiling=1.25)

if __name__ == "__main__":
    main()
