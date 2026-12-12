import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)
    
    # Remove unused data blocks
    for block in [bpy.data.meshes, bpy.data.materials, bpy.data.curves]:
        for item in block:
            if item.users == 0:
                block.remove(item)

def create_materials():
    # 1. Body Material: Matte periwinkle blue-gray with procedural cloud-like variation
    mat_body = bpy.data.materials.new(name="FishBody")
    mat_body.use_nodes = True
    nodes_body = mat_body.node_tree.nodes
    links_body = mat_body.node_tree.links
    nodes_body.clear()

    out_body = nodes_body.new('ShaderNodeOutputMaterial')
    bsdf_body = nodes_body.new('ShaderNodeBsdfPrincipled')
    noise_body = nodes_body.new('ShaderNodeTexNoise')
    ramp_body = nodes_body.new('ShaderNodeValToRGB')

    noise_body.inputs['Scale'].default_value = 5.0
    noise_body.inputs['Detail'].default_value = 3.0
    noise_body.inputs['Roughness'].default_value = 0.5

    # Color ramp: Soft cloud-like periwinkle variation
    ramp_body.color_ramp.elements[0].position = 0.25
    ramp_body.color_ramp.elements[0].color = (0.38, 0.44, 0.56, 1.0) # Deep periwinkle blue-gray
    ramp_body.color_ramp.elements[1].position = 0.75
    ramp_body.color_ramp.elements[1].color = (0.54, 0.60, 0.70, 1.0) # Light periwinkle blue-gray

    links_body.new(noise_body.outputs['Factor'], ramp_body.inputs['Fac'])
    links_body.new(ramp_body.outputs['Color'], bsdf_body.inputs['Base Color'])

    bsdf_body.inputs['Roughness'].default_value = 0.55 # Smooth matte surface
    bsdf_body.inputs['Specular IOR Level'].default_value = 0.35

    links_body.new(bsdf_body.outputs['BSDF'], out_body.inputs['Surface'])

    # 2. Fin Ray Material: Golden-brown striped pattern
    mat_ray = bpy.data.materials.new(name="FinRay")
    mat_ray.use_nodes = True
    nodes_ray = mat_ray.node_tree.nodes
    links_ray = mat_ray.node_tree.links
    nodes_ray.clear()

    out_ray = nodes_ray.new('ShaderNodeOutputMaterial')
    bsdf_ray = nodes_ray.new('ShaderNodeBsdfPrincipled')
    noise_ray = nodes_ray.new('ShaderNodeTexNoise')
    ramp_ray = nodes_ray.new('ShaderNodeValToRGB')

    noise_ray.inputs['Scale'].default_value = 16.0
    noise_ray.inputs['Detail'].default_value = 2.0

    ramp_ray.color_ramp.elements[0].position = 0.2
    ramp_ray.color_ramp.elements[0].color = (0.48, 0.28, 0.08, 1.0) # Rich dark golden brown
    ramp_ray.color_ramp.elements[1].position = 0.8
    ramp_ray.color_ramp.elements[1].color = (0.75, 0.50, 0.18, 1.0) # Warm light golden brown

    links_ray.new(noise_ray.outputs['Factor'], ramp_ray.inputs['Fac'])
    links_ray.new(ramp_ray.outputs['Color'], bsdf_ray.inputs['Base Color'])

    bsdf_ray.inputs['Roughness'].default_value = 0.35
    bsdf_ray.inputs['Specular IOR Level'].default_value = 0.5

    links_ray.new(bsdf_ray.outputs['BSDF'], out_ray.inputs['Surface'])

    # 3. Fin Webbing Material: Muted semi-translucent periwinkle tint
    mat_web = bpy.data.materials.new(name="FinWebbing")
    mat_web.use_nodes = True
    nodes_web = mat_web.node_tree.nodes
    links_web = mat_web.node_tree.links
    nodes_web.clear()

    out_web = nodes_web.new('ShaderNodeOutputMaterial')
    bsdf_web = nodes_web.new('ShaderNodeBsdfPrincipled')

    bsdf_web.inputs['Base Color'].default_value = (0.45, 0.50, 0.60, 1.0)
    bsdf_web.inputs['Roughness'].default_value = 0.3
    bsdf_web.inputs['Specular IOR Level'].default_value = 0.4

    links_web.new(bsdf_web.outputs['BSDF'], out_web.inputs['Surface'])

    # 4. Eye Material: Glossy black
    mat_eye = bpy.data.materials.new(name="FishEye")
    mat_eye.use_nodes = True
    nodes_eye = mat_eye.node_tree.nodes
    links_eye = mat_eye.node_tree.links
    nodes_eye.clear()

    out_eye = nodes_eye.new('ShaderNodeOutputMaterial')
    bsdf_eye = nodes_eye.new('ShaderNodeBsdfPrincipled')

    bsdf_eye.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
    bsdf_eye.inputs['Roughness'].default_value = 0.05
    bsdf_eye.inputs['Specular IOR Level'].default_value = 0.9

    links_eye.new(bsdf_eye.outputs['BSDF'], out_eye.inputs['Surface'])

    return mat_body, mat_ray, mat_web, mat_eye

def build_fish_body(mat_body):
    bm = bmesh.new()
    # High resolution sphere base
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)

    # Deform UV sphere into laterally compressed classic oval fish body
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        
        # Y is longitudinal (-1.1 tail to +1.0 snout)
        y_norm = y # [-1, 1]
        
        # Height factor along Y
        z_factor = math.cos(y_norm * math.pi * 0.46) ** 0.65
        if y_norm < -0.5: # Slim down caudal peduncle
            t = (-0.5 - y_norm) / 0.5
            z_factor = z_factor * (1.0 - 0.65 * t)
            
        # Lateral compression (Width factor)
        z_norm = max(-1.0, min(1.0, z))
        x_thickness_z = math.cos(z_norm * math.pi * 0.45)
        
        height_scale = 0.68
        width_scale = 0.22
        length_scale = 1.05
        
        # Snout tapering towards pointed tip
        if y_norm > 0.4:
            t = (y_norm - 0.4) / 0.6
            height_scale *= (1.0 - 0.52 * t)
            width_scale *= (1.0 - 0.58 * t)
            
        # Slight belly depth offset
        z_shift = -0.06 * (1.0 - y_norm**2)
        
        new_y = y_norm * length_scale
        new_z = z * height_scale + z_shift
        new_x = x * width_scale * x_thickness_z
        
        # Pointed mouth opening indent at snout tip
        if new_y > 0.85 and abs(new_z + 0.04) < 0.12:
            dist_to_tip = math.sqrt((new_y - 1.05)**2 + (new_z + 0.04)**2 + new_x**2)
            if dist_to_tip < 0.18:
                new_y -= (0.18 - dist_to_tip) * 0.55
                
        # Eye socket indentation
        for eye_side in [-1.0, 1.0]:
            eye_pos = Vector((eye_side * 0.15, 0.62, 0.10))
            dist_eye = (Vector((new_x, new_y, new_z)) - eye_pos).length
            if dist_eye < 0.12:
                socket_indent = (0.12 - dist_eye) * 0.35
                new_x -= eye_side * socket_indent
                
        v.co = Vector((new_x, new_y, new_z))
        v.smooth = True

    mesh = bpy.data.meshes.new("FishBodyMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FishBody", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_body)

    # Add Subdivision Surface modifier for smooth periwinkle body
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    return obj

def build_eyes(mat_eye):
    eye_objs = []
    for side in [1.0, -1.0]:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.065)
        
        for v in bm.verts:
            # Flatten slightly on lateral axis
            v.co.x *= 0.6
            v.co += Vector((side * 0.155, 0.62, 0.10))
            v.smooth = True
            
        mesh = bpy.data.meshes.new(f"EyeMesh_{side}")
        bm.to_mesh(mesh)
        bm.free()
        
        obj = bpy.data.objects.new(f"Eye_{side}", mesh)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mat_eye)
        eye_objs.append(obj)
    return eye_objs

def build_fin(name, ray_paths, mat_web, mat_ray, ray_radius=0.011):
    """
    Procedurally constructs a fin consisting of 3D ribbed fin rays and stretched webbing membrane.
    """
    bm = bmesh.new()
    num_samples = 18
    resampled_rays = []

    # Resample all ray paths evenly
    for path in ray_paths:
        lengths = [0.0]
        for i in range(len(path)-1):
            lengths.append(lengths[-1] + (path[i+1] - path[i]).length)
        total_len = lengths[-1]

        resample = []
        for s in range(num_samples):
            t = s / (num_samples - 1)
            target_len = t * total_len
            idx = 0
            while idx < len(lengths)-1 and lengths[idx+1] < target_len:
                idx += 1
            if idx >= len(lengths)-1:
                resample.append(path[-1].copy())
            else:
                seg_t = (target_len - lengths[idx]) / max(1e-5, (lengths[idx+1] - lengths[idx]))
                pt = path[idx].lerp(path[idx+1], seg_t)
                resample.append(pt)
        resampled_rays.append(resample)

    # 1. Create Webbing Membrane (Material Index 0)
    web_vert_grid = []
    for ray in resampled_rays:
        row = []
        for pt in ray:
            v = bm.verts.new(pt)
            v.smooth = True
            row.append(v)
        web_vert_grid.append(row)

    bm.verts.ensure_lookup_table()

    web_faces = []
    for r in range(len(resampled_rays) - 1):
        for p in range(num_samples - 1):
            v1 = web_vert_grid[r][p]
            v2 = web_vert_grid[r+1][p]
            v3 = web_vert_grid[r+1][p+1]
            v4 = web_vert_grid[r][p+1]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True
            f.material_index = 0
            web_faces.append(f)

    # 2. Create 3D Ribbed Fin Rays (Material Index 1)
    ray_faces = []
    num_sides = 6

    for ray in resampled_rays:
        prev_ring = None
        for p_idx in range(len(ray)):
            pt = ray[p_idx]
            t_factor = p_idx / (num_samples - 1)
            
            # Taper toward tip
            rad = ray_radius * (1.0 - 0.6 * t_factor)
            
            # Ribbing effect: alternate diameter at intervals along each ray
            if (p_idx % 2) == 1:
                rad *= 1.35 # Rib bump knot

            # Compute tangent & frame
            if p_idx < len(ray) - 1:
                tangent = (ray[p_idx+1] - pt).normalized()
            else:
                tangent = (pt - ray[p_idx-1]).normalized()

            up = Vector((0, 0, 1))
            if abs(tangent.dot(up)) > 0.9:
                up = Vector((1, 0, 0))
            side = tangent.cross(up).normalized()
            up_norm = side.cross(tangent).normalized()

            ring_verts = []
            for i in range(num_sides):
                angle = 2 * math.pi * i / num_sides
                offset = (side * math.cos(angle) + up_norm * math.sin(angle)) * rad
                v = bm.verts.new(pt + offset)
                v.smooth = True
                ring_verts.append(v)

            if prev_ring:
                for i in range(num_sides):
                    v1 = prev_ring[i]
                    v2 = prev_ring[(i+1)%num_sides]
                    v3 = ring_verts[(i+1)%num_sides]
                    v4 = ring_verts[i]
                    f = bm.faces.new((v1, v2, v3, v4))
                    f.smooth = True
                    f.material_index = 1
                    ray_faces.append(f)

            prev_ring = ring_verts

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_web)
    obj.data.materials.append(mat_ray)

    return obj

def generate_all_fins(mat_web, mat_ray):
    fin_objs = []

    # 1. Large Fan-shaped Dorsal Fin
    dorsal_rays = []
    num_dorsal = 14
    for i in range(num_dorsal):
        frac = i / (num_dorsal - 1)
        base_y = 0.28 - frac * 0.72
        base_z = 0.41 + 0.08 * math.sin(frac * math.pi)
        base_pt = Vector((0.0, base_y, base_z))
        
        # High curved crest
        height = 0.48 * math.sin((frac**0.65) * math.pi * 0.88) + 0.12
        sweep = -0.12 - 0.22 * frac
        
        tip_pt = base_pt + Vector((0.0, sweep, height))
        mid_pt = base_pt.lerp(tip_pt, 0.5) + Vector((0.0, -0.04, 0.06))
        dorsal_rays.append([base_pt, mid_pt, tip_pt])
        
    fin_objs.append(build_fin("DorsalFin", dorsal_rays, mat_web, mat_ray, ray_radius=0.012))

    # 2. Large Caudal (Tail) Fin with fan/forked spread
    caudal_rays = []
    num_caudal = 16
    for i in range(num_caudal):
        frac = i / (num_caudal - 1)
        angle = (frac - 0.5) * math.pi * 0.56
        
        base_z = (0.5 - frac) * 0.16
        base_pt = Vector((0.0, -1.02, base_z))
        
        length = 0.58 + 0.18 * (abs(frac - 0.5) ** 1.2)
        dir_y = -math.cos(angle)
        dir_z = math.sin(angle)
        
        tip_pt = base_pt + Vector((0.0, dir_y * length, dir_z * length))
        mid_pt = base_pt.lerp(tip_pt, 0.5) + Vector((0.0, -0.04, 0.0))
        caudal_rays.append([base_pt, mid_pt, tip_pt])
        
    fin_objs.append(build_fin("CaudalFin", caudal_rays, mat_web, mat_ray, ray_radius=0.011))

    # 3. Small Anal Fin
    anal_rays = []
    num_anal = 9
    for i in range(num_anal):
        frac = i / (num_anal - 1)
        base_y = -0.18 - frac * 0.42
        base_z = -0.41 + 0.06 * frac
        base_pt = Vector((0.0, base_y, base_z))
        
        height = 0.28 * (1.0 - 0.45 * frac)
        sweep = -0.12 - 0.12 * frac
        
        tip_pt = base_pt + Vector((0.0, sweep, -height))
        mid_pt = base_pt.lerp(tip_pt, 0.5)
        anal_rays.append([base_pt, mid_pt, tip_pt])
        
    fin_objs.append(build_fin("AnalFin", anal_rays, mat_web, mat_ray, ray_radius=0.010))

    # 4. Paired Pectoral Fins (Left & Right)
    for side in [1.0, -1.0]:
        pec_rays = []
        num_pec = 9
        base_origin = Vector((side * 0.19, 0.34, -0.06))
        
        for i in range(num_pec):
            frac = i / (num_pec - 1)
            spread_angle = (frac - 0.2) * 0.55
            
            dx = side * (0.38 + 0.12 * math.cos(spread_angle))
            dy = -0.36 - 0.12 * math.sin(spread_angle)
            dz = -0.16 + 0.22 * (frac - 0.5)
            
            dir_vec = Vector((dx, dy, dz)).normalized() * (0.32 + 0.08 * math.sin(frac * math.pi))
            base_pt = base_origin + Vector((side * 0.01 * frac, -0.025 * frac, -0.015 * frac))
            tip_pt = base_pt + dir_vec
            mid_pt = base_pt.lerp(tip_pt, 0.5) + Vector((side * 0.02, -0.02, 0.0))
            
            pec_rays.append([base_pt, mid_pt, tip_pt])
            
        side_name = "R" if side > 0 else "L"
        fin_objs.append(build_fin(f"PectoralFin_{side_name}", pec_rays, mat_web, mat_ray, ray_radius=0.009))

    # 5. Paired Pelvic Fins (Left & Right)
    for side in [1.0, -1.0]:
        pel_rays = []
        num_pel = 7
        base_origin = Vector((side * 0.07, 0.10, -0.43))
        
        for i in range(num_pel):
            frac = i / (num_pel - 1)
            dx = side * (0.09 + 0.06 * frac)
            dy = -0.22 - 0.06 * frac
            dz = -0.26 + 0.03 * frac
            
            dir_vec = Vector((dx, dy, dz)).normalized() * 0.26
            base_pt = base_origin + Vector((side * 0.006 * frac, -0.02 * frac, 0.0))
            tip_pt = base_pt + dir_vec
            mid_pt = base_pt.lerp(tip_pt, 0.5)
            
            pel_rays.append([base_pt, mid_pt, tip_pt])
            
        side_name = "R" if side > 0 else "L"
        fin_objs.append(build_fin(f"PelvicFin_{side_name}", pel_rays, mat_web, mat_ray, ray_radius=0.008))

    return fin_objs

def main():
    clear_scene()
    
    # 1. Setup procedural materials
    mat_body, mat_ray, mat_web, mat_eye = create_materials()
    
    # 2. Build fish body
    body_obj = build_fish_body(mat_body)
    
    # 3. Build eyes
    eye_objs = build_eyes(mat_eye)
    
    # 4. Build fins with ribbed golden-brown rays
    fin_objs = generate_all_fins(mat_web, mat_ray)
    
    # 5. Group into unified hierarchy
    all_children = eye_objs + fin_objs
    for child in all_children:
        child.parent = body_obj
        
    # Ensure active object is the main fish body sitting centered at origin
    bpy.context.view_layer.objects.active = body_obj
    body_obj.select_set(True)

if __name__ == "__main__":
    main()