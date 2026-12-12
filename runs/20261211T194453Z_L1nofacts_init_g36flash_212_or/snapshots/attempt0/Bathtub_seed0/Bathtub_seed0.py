import bpy
import bmesh
import math
import mathutils

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def get_hammered_noise(x, y, z, scale=22.0):
    px, py, pz = x * scale, y * scale, z * scale
    ix, iy, iz = math.floor(px), math.floor(py), math.floor(pz)
    fx, fy, fz = px - ix, py - iy, pz - iz
    
    min_d = 10.0
    for dx in (-1, 0, 1):
        cx = ix + dx
        for dy in (-1, 0, 1):
            cy = iy + dy
            for dz in (-1, 0, 1):
                cz = iz + dz
                h1 = math.sin(cx * 12.9898 + cy * 78.233 + cz * 37.719) * 43758.5453
                rx = (h1 - math.floor(h1)) * 0.7 + 0.15
                h2 = math.sin(cx * 39.346 + cy * 11.135 + cz * 83.156) * 23421.123
                ry = (h2 - math.floor(h2)) * 0.7 + 0.15
                h3 = math.sin(cx * 73.156 + cy * 52.113 + cz * 19.891) * 54321.987
                rz = (h3 - math.floor(h3)) * 0.7 + 0.15
                
                dist = math.sqrt((fx - (dx + rx))**2 + (fy - (dy + ry))**2 + (fz - (dz + rz))**2)
                if dist < min_d:
                    min_d = dist
    return min_d

def create_materials():
    # Ceramic White Material for Tub
    mat_white = bpy.data.materials.new(name="White_Ceramic")
    mat_white.use_nodes = True
    nodes = mat_white.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.95, 0.95, 0.96, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.10
        
    # Polished Chrome Material for Drain and Overflow
    mat_chrome = bpy.data.materials.new(name="Chrome_Metal")
    mat_chrome.use_nodes = True
    nodes_c = mat_chrome.node_tree.nodes
    bsdf_c = nodes_c.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Base Color'].default_value = (0.9, 0.9, 0.92, 1.0)
        bsdf_c.inputs['Metallic'].default_value = 1.0
        bsdf_c.inputs['Roughness'].default_value = 0.05
        
    return mat_white, mat_chrome

def build_bathtub():
    clear_scene()
    mat_white, mat_chrome = create_materials()
    
    mesh = bpy.data.meshes.new("FreestandingBathtubMesh")
    obj = bpy.data.objects.new("FreestandingBathtub", mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    N_THETA = 64
    
    rings_data = []
    
    # 1. Platform Base (Flat oval plinth base)
    rings_data.append((0.000, 0.620, 0.310, 0.00, 'base'))
    rings_data.append((0.035, 0.630, 0.315, 0.00, 'base'))
    rings_data.append((0.042, 0.585, 0.2925, 0.00, 'base')) # recessed reveal step
    
    # 2. Outer Shell Flare
    N_OUTER = 16
    for i in range(1, N_OUTER + 1):
        t = i / float(N_OUTER)
        z = 0.042 + t * (0.600 - 0.042)
        flare = math.sin(t * math.pi / 2.0)**0.85
        rx = 0.585 + (0.835 - 0.585) * flare
        ry = 0.2925 + (0.4175 - 0.2925) * flare
        sweep = t * t
        rings_data.append((z, rx, ry, sweep, 'outer'))
        
    # 3. Flat Top Rim
    rings_data.append((0.600, 0.835, 0.4175, 1.00, 'rim'))
    rings_data.append((0.600, 0.790, 0.3725, 1.00, 'rim'))
    rings_data.append((0.600, 0.745, 0.3275, 1.00, 'rim'))
    
    # 4. Inner Bowl Flare
    N_INNER = 16
    for i in range(1, N_INNER + 1):
        t = 1.0 - (i / float(N_INNER))
        z = 0.075 + t * (0.600 - 0.075)
        curve = t**0.70
        rx = 0.440 + (0.745 - 0.440) * curve
        ry = 0.190 + (0.3275 - 0.190) * curve
        sweep = t * t
        rings_data.append((z, rx, ry, sweep, 'inner'))
        
    # 5. Inner Bottom Floor & Drain Cutout
    rings_data.append((0.070, 0.350, 0.150, 0.00, 'floor'))
    rings_data.append((0.062, 0.220, 0.100, 0.00, 'floor'))
    rings_data.append((0.055, 0.110, 0.065, 0.00, 'floor'))
    rings_data.append((0.048, 0.045, 0.045, 0.00, 'drain_ring'))

    # Construct Vertices along concentric oval rings
    ring_verts = []
    for z_base, rx, ry, sweep, tag in rings_data:
        current_ring = []
        for j in range(N_THETA):
            theta = j * (2.0 * math.pi / N_THETA)
            x = rx * math.cos(theta)
            y = ry * math.sin(theta)
            # Subtle organic double-slipper sweep up at X ends
            z = z_base + sweep * 0.032 * math.cos(2.0 * theta)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
        ring_verts.append(current_ring)
        
    # Connect Adjacent Rings into Quad Faces
    for r in range(len(ring_verts) - 1):
        ring1 = ring_verts[r]
        ring2 = ring_verts[r + 1]
        for j in range(N_THETA):
            j_next = (j + 1) % N_THETA
            v1, v2 = ring1[j], ring1[j_next]
            v3, v4 = ring2[j_next], ring2[j]
            bm.faces.new((v1, v2, v3, v4))

    # Close Bottom of Base Platform
    base_center_v = bm.verts.new((0.0, 0.0, 0.000))
    base_ring = ring_verts[0]
    for j in range(N_THETA):
        j_next = (j + 1) % N_THETA
        bm.faces.new((base_ring[j_next], base_ring[j], base_center_v))
        
    # Construct Recessed Drain Well inside Inner Bowl Floor
    drain_ring = ring_verts[-1]
    drain_recess_verts = []
    for j in range(N_THETA):
        theta = j * (2.0 * math.pi / N_THETA)
        x = 0.045 * math.cos(theta)
        y = 0.045 * math.sin(theta)
        v = bm.verts.new((x, y, 0.038))
        drain_recess_verts.append(v)
        
    for j in range(N_THETA):
        j_next = (j + 1) % N_THETA
        bm.faces.new((drain_ring[j], drain_ring[j_next], drain_recess_verts[j_next], drain_recess_verts[j]))
        
    drain_center_v = bm.verts.new((0.0, 0.0, 0.038))
    for j in range(N_THETA):
        j_next = (j + 1) % N_THETA
        bm.faces.new((drain_recess_verts[j], drain_recess_verts[j_next], drain_center_v))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Apply Geometric Hammered Texture exclusively to Outer Shell
    bm.normal_update()
    for v in bm.verts:
        z = v.co.z
        r_xy = math.sqrt(v.co.x**2 + v.co.y**2)
        # Target outer body shell vertices (exclude flat base, inner bowl, and rim)
        if 0.045 < z < 0.58 and r_xy > 0.35:
            w = 1.0
            if z < 0.12:
                w = (z - 0.045) / (0.12 - 0.045)
            elif z > 0.48:
                w = (0.58 - z) / (0.58 - 0.48)
            w = max(0.0, min(1.0, w))
            w = w * w * (3.0 - 2.0 * w) # smooth step transition
            
            if w > 0.0:
                d = get_hammered_noise(v.co.x, v.co.y, v.co.z, scale=22.0)
                depth = (d**1.3) * 0.0035 * w
                v.co -= v.normal * depth

    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading
    for p in mesh.polygons:
        p.use_smooth = True

    obj.data.materials.append(mat_white)

    # Apply Subdivision Surface modifier for smooth geometry
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    # Add Pop-up Drain Stopper Detail
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.036,
        depth=0.008,
        location=(0.0, 0.0, 0.048)
    )
    stopper = bpy.context.active_object
    stopper.name = "DrainStopper"
    stopper.data.materials.append(mat_chrome)
    for p in stopper.data.polygons:
        p.use_smooth = True

    # Add Overflow Drain Plate Detail on upper inner wall
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0.0, 0.315, 0.505)
    )
    overflow = bpy.context.active_object
    overflow.name = "OverflowDrain"
    overflow.scale = (0.08, 0.006, 0.022)
    overflow.data.materials.append(mat_chrome)
    for p in overflow.data.polygons:
        p.use_smooth = True
        
    bev_of = overflow.modifiers.new(name="Bevel", type='BEVEL')
    bev_of.width = 0.002
    bev_of.segments = 2

    # Parent details to main tub object
    stopper.parent = obj
    overflow.parent = obj

    # Set up Camera for Three-Quarter Top-Down Angle preview
    cam_data = bpy.data.cameras.new("Camera")
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    
    # Position camera for classic 3/4 high angle view
    cam_obj.location = (1.9, -2.1, 1.6)
    
    track = cam_obj.constraints.new(type='TRACK_TO')
    track.target = obj
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

build_bathtub()