import bpy
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_globular_cactus():
    # Parameters for the globular cactus shape
    n_rings = 100         # Vertical resolution
    n_segments = 200      # Horizontal resolution around circumference
    n_ribs = 13           # Number of vertical lobed ribs
    twist_amount = 0.5    # Total helical twist along height (radians)
    rib_depth = 0.22      # Depth of the grooves between ribs
    lobe_freq = 22        # Vertical ripple frequency along each rib
    lobe_amp = 0.035      # Amplitude of vertical lobing undulations
    
    verts = []
    faces = []
    
    # Generate vertices ring by ring from top pole to bottom pole
    for i in range(n_rings + 1):
        v = i / n_rings   # 0.0 (top) to 1.0 (bottom)
        theta = v * math.pi
        
        # Base spherical envelope with slight vertical elongation (ovoid)
        z_base = math.cos(theta)
        r_base = math.sin(theta)**0.65 * (1.0 + 0.08 * z_base)
        
        # Apex (top center) depression / crown dip
        top_dip = 0.18 * math.exp(-((theta) / 0.35)**2)
        bottom_dip = 0.1 * math.exp(-((math.pi - theta) / 0.3)**2)
        z = z_base * 1.2 - top_dip + bottom_dip
        
        # Helical twist profile along Z
        phi_twist = twist_amount * (0.5 - z_base / 2.0)
        
        # Fade rib intensity near poles to merge smoothly into apex/base
        pole_fade = math.sin(theta)**0.5
        
        # Vertical lobing undulation along the ribs
        vertical_lobe = 1.0 + lobe_amp * math.cos(lobe_freq * theta)
        
        for j in range(n_segments):
            u = j / n_segments
            phi = u * 2.0 * math.pi
            
            # Angle accounting for spiral twist
            phi_eff = phi + phi_twist
            
            # Rib cross-section profile (broad rounded lobes, sharper inward valleys)
            rib_wave = math.cos(n_ribs * phi_eff)
            if rib_wave >= 0:
                rib_profile = math.pow(rib_wave, 0.65)
            else:
                rib_profile = -math.pow(abs(rib_wave), 0.65)
            
            # Combined radial distance
            r = r_base * (1.0 + rib_depth * rib_profile * vertical_lobe * pole_fade)
            
            x = r * math.cos(phi)
            y = r * math.sin(phi)
            
            verts.append((x, y, z))
    
    # Top apex center vertex
    top_center_idx = len(verts)
    verts.append((0.0, 0.0, 1.2 - 0.18))
    
    # Bottom base center vertex
    bottom_center_idx = len(verts)
    verts.append((0.0, 0.0, -1.2 + 0.1))

    # Create quad faces for the body grid
    for i in range(n_rings):
        row1 = i * n_segments
        row2 = (i + 1) * n_segments
        for j in range(n_segments):
            next_j = (j + 1) % n_segments
            v1 = row1 + j
            v2 = row1 + next_j
            v3 = row2 + next_j
            v4 = row2 + j
            faces.append([v1, v2, v3, v4])
            
    # Top polar triangle fan
    top_row = 0
    for j in range(n_segments):
        next_j = (j + 1) % n_segments
        faces.append([top_center_idx, top_row + next_j, top_row + j])
        
    # Bottom polar triangle fan
    bot_row = n_rings * n_segments
    for j in range(n_segments):
        next_j = (j + 1) % n_segments
        faces.append([bottom_center_idx, bot_row + j, bot_row + next_j])

    # Construct object mesh
    mesh = bpy.data.meshes.new("GlobularCactusMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("GlobularCactus", mesh)
    bpy.context.collection.objects.link(obj)

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add Subdivision Surface Modifier for pristine smooth organic geometry
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Create plain white diffuse material
    mat = bpy.data.materials.new(name="PlainWhite")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = (0.9, 0.9, 0.9, 1.0)
        principled.inputs["Roughness"].default_value = 0.4
        principled.inputs["Metallic"].default_value = 0.0

    obj.data.materials.append(mat)
    
    return obj

clear_scene()
cactus_obj = create_globular_cactus()
cactus_obj.select_set(True)
bpy.context.view_layer.objects.active = cactus_obj
