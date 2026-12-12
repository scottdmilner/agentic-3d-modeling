import bpy
import bmesh
import mathutils
import math
import random

def clear_scene():
    """Clear default objects and reset 3D cursor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_material(name, color, roughness=0.5, metallic=0.0):
    """Create a basic principled material."""
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = metallic
    return mat

def create_bowl():
    """Create a wide, shallow, modern fruit bowl with a wide rim and low cylindrical profile."""
    # Profile defined in (radius, height) coordinates
    profile = [
        (0.000, 0.018), # Center floor inner
        (0.060, 0.020), # Floor inner flat area
        (0.140, 0.028), # Wall inner upward sweep
        (0.200, 0.045), # Upper inner wall
        (0.235, 0.062), # Inner rim edge
        (0.270, 0.065), # Flat wide rim top
        (0.275, 0.060), # Outer rim bevel
        (0.245, 0.040), # Outer body curve upper
        (0.180, 0.020), # Outer body curve lower
        (0.125, 0.008), # Foot outer top transition
        (0.125, 0.000), # Foot outer bottom corner
        (0.110, 0.000), # Foot inner bottom corner
        (0.110, 0.010), # Foot inner top transition
        (0.000, 0.010), # Base center bottom exterior
    ]
    
    bm = bmesh.new()
    segments = 64
    rings = []
    
    # Generate vertices in concentric rings
    for px, pz in profile:
        ring = []
        if px == 0.0:
            v = bm.verts.new((0, 0, pz))
            ring.append(v)
        else:
            for i in range(segments):
                ang = 2.0 * math.pi * i / segments
                vx = px * math.cos(ang)
                vy = px * math.sin(ang)
                v = bm.verts.new((vx, vy, pz))
                ring.append(v)
        rings.append(ring)
        
    # Connect rings with quad faces (or triangle fans at radial center)
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r+1]
        if len(r1) == 1:
            v_center = r1[0]
            for i in range(segments):
                v1 = r2[i]
                v2 = r2[(i + 1) % segments]
                bm.faces.new([v_center, v2, v1])
        elif len(r2) == 1:
            v_center = r2[0]
            for i in range(segments):
                v1 = r1[i]
                v2 = r1[(i + 1) % segments]
                bm.faces.new([v_center, v1, v2])
        else:
            for i in range(segments):
                v1 = r1[i]
                v2 = r1[(i + 1) % segments]
                v3 = r2[(i + 1) % segments]
                v4 = r2[i]
                bm.faces.new([v1, v2, v3, v4])
                
    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("BowlMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    bowl_obj = bpy.data.objects.new("WideShallowBowl", mesh)
    bpy.context.collection.objects.link(bowl_obj)
    
    # Dark matte exterior material
    dark_mat = create_material("DarkMatteBowl", (0.05, 0.05, 0.06, 1.0), roughness=0.85, metallic=0.05)
    bowl_obj.data.materials.append(dark_mat)
    
    # Subdivision modifier for smooth curved profile
    subsurf = bowl_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    return bowl_obj

def create_apple_mesh(radius):
    """Generate an apple mesh with top/bottom dimples and a curved stem."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=26, v_segments=18, radius=radius)
    
    for v in bm.verts:
        x, y, z = v.co
        norm_z = z / radius
        
        # Top dimple
        if norm_z > 0.3:
            factor = (norm_z - 0.3) / 0.7
            v.co.z -= radius * 0.28 * (factor ** 2)
            v.co.x *= (1.0 - 0.12 * factor)
            v.co.y *= (1.0 - 0.12 * factor)
        # Bottom 5-lobe dimple
        elif norm_z < -0.3:
            factor = (-norm_z - 0.3) / 0.7
            v.co.z += radius * 0.22 * (factor ** 2)
            ang = math.atan2(y, x)
            lobe = 1.0 + 0.04 * math.sin(5 * ang)
            v.co.x *= lobe
            v.co.y *= lobe

        # Subtle organic surface asymmetry
        v.co.x += math.sin(z * 35.0 + x * 20.0) * 0.012 * radius
        v.co.y += math.cos(z * 35.0 + y * 20.0) * 0.012 * radius

    # Stem geometry
    stem_start = mathutils.Vector((0, 0, radius * 0.55))
    curve_dir = mathutils.Vector((0.08 * radius, 0.04 * radius, 0.35 * radius))
    steps = 5
    stem_r = radius * 0.045
    
    prev_ring = []
    for s in range(steps + 1):
        t = s / steps
        center = stem_start + curve_dir * t + mathutils.Vector((t * t * 0.03 * radius, 0, 0))
        curr_r = stem_r * (1.0 - 0.25 * t)
        
        ring = []
        for i in range(8):
            ang = 2.0 * math.pi * i / 8
            vx = center.x + curr_r * math.cos(ang)
            vy = center.y + curr_r * math.sin(ang)
            vz = center.z
            v = bm.verts.new((vx, vy, vz))
            ring.append(v)
            
        if prev_ring:
            for i in range(8):
                v1 = prev_ring[i]
                v2 = prev_ring[(i+1)%8]
                v3 = ring[(i+1)%8]
                v4 = ring[i]
                bm.faces.new([v1, v2, v3, v4])
        prev_ring = ring
    if prev_ring:
        bm.faces.new(prev_ring)

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("AppleMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_orange_mesh(radius):
    """Generate an orange mesh with peel micro-texture and calyx detail."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=26, v_segments=18, radius=radius)
    
    for v in bm.verts:
        # Slight spherical flattening on Z
        v.co.z *= 0.93
        
        # Micro peel texture displacement
        disp = (math.sin(v.co.x * 140.0) * math.cos(v.co.y * 140.0) * math.sin(v.co.z * 140.0)) * 0.014 * radius
        v.co += v.normal * disp
        
        # Top stem attachment point indentation
        dist_top = (v.co - mathutils.Vector((0, 0, radius * 0.93))).length
        if dist_top < radius * 0.25:
            v.co -= v.normal * (radius * 0.07 * (1.0 - dist_top / (radius * 0.25)))

    # Calyx disk at top
    calyx_center = mathutils.Vector((0, 0, radius * 0.86))
    calyx_verts = []
    for i in range(5):
        ang = 2.0 * math.pi * i / 5
        r_tip = radius * 0.075
        vx = calyx_center.x + r_tip * math.cos(ang)
        vy = calyx_center.y + r_tip * math.sin(ang)
        vz = calyx_center.z + 0.001 * radius
        calyx_verts.append(bm.verts.new((vx, vy, vz)))
    bm.faces.new(calyx_verts)

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("OrangeMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_plum_mesh(radius):
    """Generate a smooth prolate plum mesh with a subtle side groove."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=radius)
    
    for v in bm.verts:
        x, y, z = v.co
        v.co.z *= 1.08
        v.co.x *= 0.95
        
        # Side groove indentation along one side
        ang = math.atan2(y, x)
        if abs(ang) < math.pi * 0.5:
            groove_factor = math.cos(ang) ** 4
            v.co -= mathutils.Vector((x, y, 0)).normalized() * (0.045 * radius * groove_factor)

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("PlumMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def get_bowl_inner_z(x, y):
    """Calculate Z height of the interior bowl surface for physics relaxation."""
    r = math.sqrt(x * x + y * y)
    if r > 0.23:
        r = 0.23
    return 0.018 + 0.044 * ((r / 0.235) ** 1.8)

def arrange_fruits():
    """Generates a natural loose arrangement of stacked spherical fruits inside the bowl."""
    random.seed(101)
    fruits_data = []
    types = ['apple_red', 'orange', 'apple_green', 'plum']

    # Layer 1 (Bottom resting layer)
    fruits_data.append({'pos': [0.0, 0.0, 0.06], 'r': 0.044, 'type': 'apple_red'})
    for i in range(8):
        ang = 2.0 * math.pi * i / 8 + random.uniform(-0.1, 0.1)
        dist = random.uniform(0.10, 0.12)
        x = dist * math.cos(ang)
        y = dist * math.sin(ang)
        r = random.uniform(0.038, 0.045)
        ftype = types[i % len(types)]
        fruits_data.append({'pos': [x, y, 0.07], 'r': r, 'type': ftype})

    # Layer 2 (Middle stacked layer)
    for i in range(7):
        ang = 2.0 * math.pi * i / 7 + 0.4 + random.uniform(-0.1, 0.1)
        dist = random.uniform(0.06, 0.09)
        x = dist * math.cos(ang)
        y = dist * math.sin(ang)
        r = random.uniform(0.038, 0.046)
        ftype = types[(i + 1) % len(types)]
        fruits_data.append({'pos': [x, y, 0.12], 'r': r, 'type': ftype})

    # Layer 3 (Top mound peak layer)
    for i in range(4):
        ang = 2.0 * math.pi * i / 4 + 0.2
        dist = random.uniform(0.02, 0.05)
        x = dist * math.cos(ang)
        y = dist * math.sin(ang)
        r = random.uniform(0.036, 0.043)
        ftype = types[(i + 2) % len(types)]
        fruits_data.append({'pos': [x, y, 0.16], 'r': r, 'type': ftype})

    # Gravity and collision relaxation solver loop
    for _ in range(140):
        # Apply slight downward gravity push
        for f in fruits_data:
            f['pos'][2] -= 0.0008

        # Bowl interior surface collision constraint
        for f in fruits_data:
            x, y, z = f['pos']
            r_fruit = f['r']
            bz = get_bowl_inner_z(x, y)
            if z - r_fruit < bz:
                f['pos'][2] = bz + r_fruit

            # Contain within bowl inner rim
            dist_xy = math.sqrt(x * x + y * y)
            max_r = 0.215 - r_fruit
            if dist_xy > max_r and dist_xy > 1e-5:
                factor = max_r / dist_xy
                f['pos'][0] *= factor
                f['pos'][1] *= factor

        # Fruit-to-fruit sphere collision resolution
        for i in range(len(fruits_data)):
            for j in range(i + 1, len(fruits_data)):
                f1 = fruits_data[i]
                f2 = fruits_data[j]
                
                p1 = mathutils.Vector(f1['pos'])
                p2 = mathutils.Vector(f2['pos'])
                
                diff = p2 - p1
                dist = diff.length
                min_dist = f1['r'] + f2['r']
                
                if dist < min_dist and dist > 1e-6:
                    overlap = min_dist - dist
                    disp = diff.normalized() * (overlap * 0.5)
                    
                    f1['pos'][0] -= disp.x
                    f1['pos'][1] -= disp.y
                    f1['pos'][2] -= disp.z
                    
                    f2['pos'][0] += disp.x
                    f2['pos'][1] += disp.y
                    f2['pos'][2] += disp.z

    # Final pass: Ensure no fruits cut into the bowl floor
    for f in fruits_data:
        x, y, z = f['pos']
        bz = get_bowl_inner_z(x, y)
        if z - f['r'] < bz:
            f['pos'][2] = bz + f['r']

    # Pre-create materials
    materials = {
        'apple_red': create_material("AppleRed", (0.75, 0.04, 0.05, 1.0), roughness=0.18),
        'apple_green': create_material("AppleGreen", (0.22, 0.65, 0.08, 1.0), roughness=0.20),
        'orange': create_material("OrangePeel", (0.95, 0.38, 0.02, 1.0), roughness=0.45),
        'plum': create_material("PlumSkin", (0.18, 0.03, 0.25, 1.0), roughness=0.25)
    }

    # Instantiate fruit objects in scene
    mesh_cache = {}
    fruit_collection = bpy.data.collections.new("Fruits")
    bpy.context.scene.collection.children.link(fruit_collection)
    
    for idx, f in enumerate(fruits_data):
        ftype = f['type']
        radius = f['r']
        key = (ftype, round(radius, 4))
        
        if key not in mesh_cache:
            if 'apple' in ftype:
                mesh_cache[key] = create_apple_mesh(radius)
            elif ftype == 'orange':
                mesh_cache[key] = create_orange_mesh(radius)
            else:
                mesh_cache[key] = create_plum_mesh(radius)
                
        mesh = mesh_cache[key]
        obj = bpy.data.objects.new(f"{ftype.capitalize()}_{idx+1}", mesh)
        fruit_collection.objects.link(obj)
        
        obj.location = mathutils.Vector(f['pos'])
        
        # Varied organic orientation
        rot_x = random.uniform(-0.4, 0.4)
        rot_y = random.uniform(-0.4, 0.4)
        rot_z = random.uniform(0.0, 2.0 * math.pi)
        obj.rotation_euler = (rot_x, rot_y, rot_z)
        
        # Slight scale variation
        sx = random.uniform(0.96, 1.04)
        sy = random.uniform(0.96, 1.04)
        sz = random.uniform(0.96, 1.04)
        obj.scale = (sx, sy, sz)
        
        # Material assignment
        if ftype in materials:
            obj.data.materials.append(materials[ftype])
        
        # Subsurf modifier for refined fruit curves
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 1

def setup_camera_and_lighting():
    """Setup camera at elevated three-quarter view and soft warm lighting."""
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    
    # Elevated 3/4 perspective looking down at the fruit bowl
    cam_obj.location = (0.50, -0.50, 0.38)
    target = mathutils.Vector((0.0, 0.0, 0.07))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    # Key light
    key_light = bpy.data.lights.new(name="KeyLight", type='SUN')
    key_light.energy = 3.5
    key_light.color = (1.0, 0.96, 0.90)
    key_obj = bpy.data.objects.new(name="KeyLight", object_data=key_light)
    bpy.context.scene.collection.objects.link(key_obj)
    key_obj.rotation_euler = (math.radians(45), math.radians(20), math.radians(35))
    
    # Fill light
    fill_light = bpy.data.lights.new(name="FillLight", type='SUN')
    fill_light.energy = 1.2
    fill_light.color = (0.85, 0.90, 1.0)
    fill_obj = bpy.data.objects.new(name="FillLight", object_data=fill_light)
    bpy.context.scene.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (math.radians(55), math.radians(-30), math.radians(-50))

def main():
    clear_scene()
    create_bowl()
    arrange_fruits()
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()
