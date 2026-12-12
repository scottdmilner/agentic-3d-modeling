import bpy
import math
import bmesh

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_white_material():
    mat = bpy.data.materials.new(name="PlainWhite")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Pure clean white base with soft matte response
    node_bsdf.inputs['Base Color'].default_value = (0.92, 0.92, 0.92, 1.0)
    node_bsdf.inputs['Roughness'].default_value = 0.35
    
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat

def generate_globular_cactus():
    clear_scene()
    
    # Mesh resolution
    n_rings = 140
    n_segments = 216
    n_ribs = 13
    
    # Geometry shape parameters
    height = 2.2
    radius_max = 1.3
    twist_amount = 0.35      # Subtle organic spiral wrap
    rib_depth = 0.22          # Pronounced lobed depth
    vertical_lobing_freq = 14 # Vertical undulations along ribs
    vertical_lobing_amp = 0.03
    
    verts = []
    faces = []
    
    # Generate ring vertices
    for i in range(n_rings):
        # Parametric t from bottom (0) to top (1)
        # Using sine distribution to cluster points at poles
        u = i / (n_rings - 1)
        t = 0.5 - 0.5 * math.cos(u * math.pi)
        
        # Vertical height position (-H/2 to H/2)
        v = (t - 0.5) * 2.0  # -1.0 to 1.0
        z_base = (t - 0.5) * height
        
        # Ovoid / melon body envelope
        # Slightly squashed sphere profile with slightly wider upper-middle section
        envelope = math.sin(t * math.pi) ** 0.55 * (1.0 - 0.12 * v)
        r_envelope = radius_max * envelope
        
        # Apical depression at the top pole (center dips inward)
        apical_dip = 0.0
        if v > 0.6:
            dip_factor = (v - 0.6) / 0.4
            apical_dip = -0.25 * (dip_factor ** 2.5)
            
        z = z_base + apical_dip
        
        # Rib damping near the absolute poles
        pole_damping = math.sin(t * math.pi) ** 0.7
        
        # Spiral twist offset as height increases
        twist = v * twist_amount
        
        for j in range(n_segments):
            angle = (j / n_segments) * 2.0 * math.pi
            
            # Rib angle phase
            rib_angle = n_ribs * (angle + twist)
            
            # Sharp/lobed rib profile using Fourier components
            # Peak is sharp/convex, valley is broad/concave
            rib_profile = (
                math.cos(rib_angle)
                + 0.28 * math.cos(2 * rib_angle)
                - 0.08 * math.cos(3 * rib_angle)
            )
            
            # Lobed vertical undulation along each rib
            lobed_wave = 1.0 + vertical_lobing_amp * math.cos(vertical_lobing_freq * math.pi * v)
            
            # Final radius for this vertex
            r = r_envelope + (rib_depth * r_envelope * rib_profile * pole_damping * lobed_wave)
            
            # Avoid negative radius near pole
            r = max(r, 0.001)
            
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            
            verts.append((x, y, z))

    # Add top and bottom center pole vertices
    bot_pole_z = -height * 0.5
    top_pole_z = height * 0.5 - 0.25
    
    verts.append((0.0, 0.0, bot_pole_z))
    bot_pole_idx = len(verts) - 1
    
    verts.append((0.0, 0.0, top_pole_z))
    top_pole_idx = len(verts) - 1
    
    # Build grid quads
    for i in range(n_rings - 1):
        r1 = i * n_segments
        r2 = (i + 1) * n_segments
        for j in range(n_segments):
            j_next = (j + 1) % n_segments
            
            v1 = r1 + j
            v2 = r1 + j_next
            v3 = r2 + j_next
            v4 = r2 + j
            
            faces.append((v1, v2, v3, v4))
            
    # Bottom cap triangles
    for j in range(n_segments):
        j_next = (j + 1) % n_segments
        faces.append((bot_pole_idx, j_next, j))
        
    # Top cap triangles
    top_ring_start = (n_rings - 1) * n_segments
    for j in range(n_segments):
        j_next = (j + 1) % n_segments
        faces.append((top_pole_idx, top_ring_start + j, top_ring_start + j_next))

    # Construct object in Blender
    mesh = bpy.data.meshes.new("GlobularCactusMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    obj = bpy.data.objects.new("GlobularCactus", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Set smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Apply Subdivision Surface modifier for ultra-clean organic curves
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # Assign plain white material
    mat = create_white_material()
    obj.data.materials.append(mat)
    
    # Ensure active object state
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

generate_globular_cactus()