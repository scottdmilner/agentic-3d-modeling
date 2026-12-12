import bpy
import bmesh
import math

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
    return mat

def create_base_disc(name, radius_x, radius_y, height, radial_steps=120, ring_steps=40, mat=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    top_grid = []
    
    for r_idx in range(ring_steps + 1):
        ring_verts = []
        r_frac = r_idx / ring_steps
        effective_r = max(r_frac, 0.001)
        
        for a_idx in range(radial_steps):
            angle = 2.0 * math.pi * a_idx / radial_steps
            x = radius_x * effective_r * math.cos(angle)
            y = radius_y * effective_r * math.sin(angle)
            
            # Gentle convex dome profile for base
            dome = 0.035 * (1.0 - effective_r**2)
            z = height + dome
            
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
            
        top_grid.append(ring_verts)
        
    # Top face quads
    for r_idx in range(ring_steps):
        for a_idx in range(radial_steps):
            next_a = (a_idx + 1) % radial_steps
            v1 = top_grid[r_idx][a_idx]
            v2 = top_grid[r_idx + 1][a_idx]
            v3 = top_grid[r_idx + 1][next_a]
            v4 = top_grid[r_idx][next_a]
            bm.faces.new((v1, v2, v3, v4))
            
    # Bottom ring vertices with subtle undercut
    bottom_ring = []
    for a_idx in range(radial_steps):
        angle = 2.0 * math.pi * a_idx / radial_steps
        x = (radius_x * 0.91) * math.cos(angle)
        y = (radius_y * 0.91) * math.sin(angle)
        z = 0.0
        v = bm.verts.new((x, y, z))
        bottom_ring.append(v)
        
    # Side wall faces
    outer_top = top_grid[ring_steps]
    for a_idx in range(radial_steps):
        next_a = (a_idx + 1) % radial_steps
        v1 = outer_top[a_idx]
        v2 = bottom_ring[a_idx]
        v3 = bottom_ring[next_a]
        v4 = outer_top[next_a]
        bm.faces.new((v1, v2, v3, v4))
        
    # Bottom cap fan
    v_bottom_center = bm.verts.new((0, 0, 0.005))
    for a_idx in range(radial_steps):
        next_a = (a_idx + 1) % radial_steps
        bm.faces.new((v_bottom_center, bottom_ring[next_a], bottom_ring[a_idx]))
        
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1
    
    if mat:
        obj.data.materials.append(mat)
        
    return obj

def create_upper_disc(name, radius_x, radius_y, height, radial_steps=180, ring_steps=90, mat=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    top_grid = []
    
    # Concentric pattern parameters (eccentric center for zen garden / tree ring feel)
    c1_x, c1_y = -0.28, 0.12
    c2_x, c2_y = 0.38, -0.16
    
    for r_idx in range(ring_steps + 1):
        ring_verts = []
        r_frac = r_idx / ring_steps
        effective_r = max(r_frac, 0.001)
        
        for a_idx in range(radial_steps):
            angle = 2.0 * math.pi * a_idx / radial_steps
            x = radius_x * effective_r * math.cos(angle)
            y = radius_y * effective_r * math.sin(angle)
            
            # Ripple calculations around off-center origin
            d1 = math.sqrt((x - c1_x)**2 + (y - c1_y)**2)
            a1 = math.atan2(y - c1_y, x - c1_x)
            d1_wobble = d1 + 0.015 * math.sin(4.0 * a1) + 0.008 * math.cos(7.0 * a1)
            
            d2 = math.sqrt((x - c2_x)**2 + (y - c2_y)**2)
            a2 = math.atan2(y - c2_y, x - c2_x)
            d2_wobble = d2 + 0.012 * math.sin(3.0 * a2)
            
            # Primary tree ring / sand rake ripples
            freq1 = 14.0
            wave1 = math.cos(2.0 * math.pi * freq1 * d1_wobble)
            
            # Secondary subtle ripple interaction
            freq2 = 11.5
            wave2 = math.cos(2.0 * math.pi * freq2 * d2_wobble) * math.exp(-d2 / 0.55) * 0.35
            
            combined_wave = wave1 + wave2
            
            # Sculpted ridge profile (sharp crests, smooth valleys)
            sign_w = 1.0 if combined_wave >= 0 else -1.0
            ripple_profile = sign_w * (abs(combined_wave) ** 0.65)
            
            # Smooth fade-out near outer border of disc
            edge_w = max(0.0, 1.0 - effective_r**2) ** 0.5
            
            dome = 0.065 * (1.0 - effective_r**2)
            ripple_h = 0.022 * ripple_profile * edge_w
            
            z = height + dome + ripple_h
            
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
            
        top_grid.append(ring_verts)
        
    # Top face quads
    for r_idx in range(ring_steps):
        for a_idx in range(radial_steps):
            next_a = (a_idx + 1) % radial_steps
            v1 = top_grid[r_idx][a_idx]
            v2 = top_grid[r_idx + 1][a_idx]
            v3 = top_grid[r_idx + 1][next_a]
            v4 = top_grid[r_idx][next_a]
            bm.faces.new((v1, v2, v3, v4))
            
    # Side wall vertices
    side_mid_ring = []
    bottom_ring = []
    
    for a_idx in range(radial_steps):
        angle = 2.0 * math.pi * a_idx / radial_steps
        # Smooth rounded lip profile
        x_mid = (radius_x * 0.985) * math.cos(angle)
        y_mid = (radius_y * 0.985) * math.sin(angle)
        z_mid = height * 0.5
        v_mid = bm.verts.new((x_mid, y_mid, z_mid))
        side_mid_ring.append(v_mid)
        
        x_bot = (radius_x * 0.93) * math.cos(angle)
        y_bot = (radius_y * 0.93) * math.sin(angle)
        z_bot = 0.0
        v_bot = bm.verts.new((x_bot, y_bot, z_bot))
        bottom_ring.append(v_bot)
        
    # Outer top to mid side faces
    outer_top = top_grid[ring_steps]
    for a_idx in range(radial_steps):
        next_a = (a_idx + 1) % radial_steps
        v1 = outer_top[a_idx]
        v2 = side_mid_ring[a_idx]
        v3 = side_mid_ring[next_a]
        v4 = outer_top[next_a]
        bm.faces.new((v1, v2, v3, v4))
        
    # Mid side to bottom side faces
    for a_idx in range(radial_steps):
        next_a = (a_idx + 1) % radial_steps
        v1 = side_mid_ring[a_idx]
        v2 = bottom_ring[a_idx]
        v3 = bottom_ring[next_a]
        v4 = side_mid_ring[next_a]
        bm.faces.new((v1, v2, v3, v4))
        
    # Bottom cap fan
    v_bottom_center = bm.verts.new((0, 0, 0.01))
    for a_idx in range(radial_steps):
        next_a = (a_idx + 1) % radial_steps
        bm.faces.new((v_bottom_center, bottom_ring[next_a], bottom_ring[a_idx]))
        
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1
    
    if mat:
        obj.data.materials.append(mat)
        
    return obj

def create_pebble(name, location, scale, rotation, mat=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    
    # Deform sphere into organic river stone
    for v in bm.verts:
        x, y, z = v.co
        disp = 0.07 * math.sin(3.0 * x + 2.0 * y) + 0.04 * math.cos(5.0 * z)
        v.co.x = x * (1.0 + disp) * scale[0]
        v.co.y = y * (1.0 + disp) * scale[1]
        v.co.z = z * 0.52 * scale[2]
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    obj.rotation_euler = rotation
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1
    
    if mat:
        obj.data.materials.append(mat)
        
    return obj

def build_scene():
    clear_scene()
    
    # Materials setup
    mat_charcoal = create_material("Charcoal_Base", (0.08, 0.085, 0.09, 1.0), roughness=0.52)
    mat_cream = create_material("Cream_Upper", (0.89, 0.84, 0.75, 1.0), roughness=0.36)
    mat_stone = create_material("Slate_Pebble", (0.13, 0.14, 0.15, 1.0), roughness=0.22)
    
    # 1. Base Disc (Slightly smaller, dark charcoal)
    base_disc = create_base_disc(
        name="Charcoal_Base_Disc",
        radius_x=1.16,
        radius_y=0.83,
        height=0.16,
        mat=mat_charcoal
    )
    base_disc.location = (0.03, -0.02, 0.0)
    base_disc.rotation_euler = (0.0, 0.0, -0.08)
    
    # 2. Upper Disc (Light cream/beige with concentric zen rake / tree ring ridges)
    upper_disc = create_upper_disc(
        name="Cream_Upper_Disc",
        radius_x=1.38,
        radius_y=0.98,
        height=0.22,
        mat=mat_cream
    )
    # Position upper disc resting directly on top of base disc
    upper_disc.location = (0.0, 0.0, 0.14)
    upper_disc.rotation_euler = (0.0, 0.0, 0.18)
    
    # 3. Nature accents: Smooth polished river pebbles resting at pattern epicenters
    pebble1 = create_pebble(
        name="Zen_Stone_Primary",
        location=(-0.28, 0.12, 0.44),
        scale=(0.11, 0.09, 0.07),
        rotation=(0.1, 0.15, -0.4),
        mat=mat_stone
    )
    
    pebble2 = create_pebble(
        name="Zen_Stone_Secondary",
        location=(0.38, -0.16, 0.41),
        scale=(0.07, 0.06, 0.05),
        rotation=(-0.1, 0.2, 0.6),
        mat=mat_stone
    )
    
    # Group objects under a single empty root for clean organization
    root = bpy.data.objects.new("Decorative_Trinket_Root", None)
    bpy.context.collection.objects.link(root)
    
    base_disc.parent = root
    upper_disc.parent = root
    pebble1.parent = root
    pebble2.parent = root

build_scene()