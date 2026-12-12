import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Clear existing objects and materials from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for block in [bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.lights]:
        for item in block:
            block.remove(item)

def create_muted_green_material():
    """Create a soft, muted sage green material with high roughness to avoid glare."""
    mat = bpy.data.materials.new(name="MutedGreenReed")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    # Find Principled BSDF
    bsdf = None
    for n in nodes:
        if n.type == 'BSDF_PRINCIPLED':
            bsdf = n
            break
            
    if bsdf:
        # Soft, muted sage green base color
        bsdf.inputs['Base Color'].default_value = (0.20, 0.32, 0.18, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.90
        
        # Lower specularity to prevent harsh overexposed highlights on thin strands
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.1
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.1
            
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.2
            if 'Subsurface Color' in bsdf.inputs:
                bsdf.inputs['Subsurface Color'].default_value = (0.25, 0.38, 0.22, 1.0)
            
    return mat

def create_spikelet_bmesh(random_seed=123):
    """
    Creates a single feathery spikelet unit with multiple fine hairs and glume.
    """
    rng = random.Random(random_seed)
    bm = bmesh.new()
    
    # Central glume husk (slender spindle)
    husk_segments = 4
    husk_length = 0.012
    husk_radius = 0.001
    
    prev_ring = None
    for i in range(husk_segments + 1):
        t = i / husk_segments
        z = t * husk_length
        r = math.sin(t * math.pi * 0.85 + 0.15) * husk_radius
        
        ring_verts = []
        num_verts = 4
        for j in range(num_verts):
            angle = j * (2 * math.pi / num_verts)
            x = math.cos(angle) * r
            y = math.sin(angle) * r
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
            
        if prev_ring:
            for j in range(num_verts):
                bm.faces.new([
                    prev_ring[j],
                    prev_ring[(j + 1) % num_verts],
                    ring_verts[(j + 1) % num_verts],
                    ring_verts[j]
                ])
        prev_ring = ring_verts

    # Feathery hairs radiating outwards
    num_hairs = rng.randint(10, 16)
    for h in range(num_hairs):
        hair_angle = (h / num_hairs) * 2 * math.pi + rng.uniform(-0.2, 0.2)
        hair_tilt = rng.uniform(0.15, 0.5)
        hair_length = rng.uniform(0.02, 0.035)
        
        attach_t = rng.uniform(0.05, 0.6)
        base_pos = Vector((0, 0, attach_t * husk_length))
        
        dir_vec = Vector((
            math.cos(hair_angle) * math.sin(hair_tilt),
            math.sin(hair_angle) * math.sin(hair_tilt),
            math.cos(hair_tilt)
        )).normalized()
        
        hair_segments = 3
        curr_pos = base_pos.copy()
        prev_w_verts = None
        
        up_ref = Vector((0, 0, 1))
        if abs(dir_vec.z) > 0.9:
            up_ref = Vector((1, 0, 0))
        side_vec = dir_vec.cross(up_ref).normalized()
        
        width = 0.0006  # Slightly wider for better solid appearance and shading
        
        for s in range(hair_segments + 1):
            st = s / hair_segments
            bend_offset = dir_vec * (hair_length / hair_segments)
            bend_offset.z += st * st * 0.003
            curr_pos = curr_pos + bend_offset
            
            w = width * (1.0 - st * 0.8)
            v1 = bm.verts.new(curr_pos - side_vec * w)
            v2 = bm.verts.new(curr_pos + side_vec * w)
            
            if prev_w_verts:
                bm.faces.new([prev_w_verts[0], prev_w_verts[1], v2, v1])
            prev_w_verts = (v1, v2)
            
    return bm

def build_reed_inflorescence():
    """Generates the main stem and compact, dense plume-like inflorescence structure."""
    rng = random.Random(42)
    
    stem_total_height = 0.90
    plume_start_height = 0.32
    plume_height = stem_total_height - plume_start_height
    max_plume_radius = 0.12  # Broader compact plume profile
    
    num_main_branches = 220  # Dense cluster
    
    master_bm = bmesh.new()
    
    # 1. Main Stem (Rachis)
    stem_segments = 40
    stem_radius_base = 0.006
    stem_radius_top = 0.001
    
    stem_pts = []
    for i in range(stem_segments + 1):
        t = i / stem_segments
        z = t * stem_total_height
        x = math.sin(t * math.pi * 0.7) * 0.02 * (t ** 1.3)
        y = (1.0 - math.cos(t * math.pi * 0.5)) * 0.01 * (t ** 1.3)
        stem_pts.append(Vector((x, y, z)))

    prev_ring = None
    for i, pt in enumerate(stem_pts):
        t = i / stem_segments
        r = stem_radius_base * (1.0 - t) + stem_radius_top * t
        
        if i < stem_segments:
            tangent = (stem_pts[i+1] - pt).normalized()
        else:
            tangent = (pt - stem_pts[i-1]).normalized()
            
        rot = tangent.to_track_quat('Z', 'X').to_matrix()
        
        ring_verts = []
        sides = 8
        for j in range(sides):
            angle = j * (2 * math.pi / sides)
            local_pos = Vector((math.cos(angle) * r, math.sin(angle) * r, 0))
            world_pos = pt + rot @ local_pos
            v = master_bm.verts.new(world_pos)
            ring_verts.append(v)
            
        if prev_ring:
            for j in range(sides):
                master_bm.faces.new([
                    prev_ring[j],
                    prev_ring[(j + 1) % sides],
                    ring_verts[(j + 1) % sides],
                    ring_verts[j]
                ])
        prev_ring = ring_verts

    spikelet_template_bm = create_spikelet_bmesh(123)

    # 2. Dense Inflorescence Branches & Spikelets
    golden_angle = 137.507764 * (math.pi / 180.0)
    
    for i in range(num_main_branches):
        t_plume = i / (num_main_branches - 1)
        z_curr = plume_start_height + t_plume * plume_height
        
        stem_idx = int(z_curr / stem_total_height * stem_segments)
        stem_idx = max(0, min(stem_segments - 1, stem_idx))
        stem_pos = stem_pts[stem_idx]
        stem_tangent = (stem_pts[stem_idx + 1] - stem_pts[stem_idx]).normalized()
        
        phi = i * golden_angle + rng.uniform(-0.1, 0.1)
        
        # Conical envelope profile (widest at bottom/middle, tapering to tip)
        envelope = math.sin((t_plume ** 0.6) * math.pi * 0.85) * (1.0 - 0.65 * t_plume)
        branch_length = max_plume_radius * envelope * rng.uniform(0.85, 1.15)
        branch_length = max(0.02, branch_length)
        
        upward_angle = math.radians(35.0 * (1.0 - 0.5 * t_plume) + rng.uniform(-5, 5))
        
        radial_dir = Vector((math.cos(phi), math.sin(phi), 0))
        proj = radial_dir - stem_tangent * radial_dir.dot(stem_tangent)
        if proj.length > 0.001:
            radial_dir = proj.normalized()
        
        branch_dir = (radial_dir * math.sin(upward_angle) + stem_tangent * math.cos(upward_angle)).normalized()
        
        br_segments = 4
        br_pts = []
        br_radius_base = 0.0012 * (1.0 - 0.4 * t_plume)
        
        for b_i in range(br_segments + 1):
            bt = b_i / br_segments
            droop = Vector((0, 0, -0.015 * (bt ** 2.0)))
            pt = stem_pos + (branch_dir * (bt * branch_length)) + droop
            br_pts.append(pt)
            
        br_prev_ring = None
        for b_i, b_pt in enumerate(br_pts):
            bt = b_i / br_segments
            r_br = br_radius_base * (1.0 - 0.75 * bt)
            
            if b_i < br_segments:
                b_tangent = (br_pts[b_i + 1] - b_pt).normalized()
            else:
                b_tangent = (b_pt - br_pts[b_i - 1]).normalized()
                
            b_rot = b_tangent.to_track_quat('Z', 'X').to_matrix()
            
            ring_verts = []
            sides = 4
            for j in range(sides):
                angle = j * (2 * math.pi / sides)
                local_pos = Vector((math.cos(angle) * r_br, math.sin(angle) * r_br, 0))
                world_pos = b_pt + b_rot @ local_pos
                v = master_bm.verts.new(world_pos)
                ring_verts.append(v)
                
            if br_prev_ring:
                for j in range(sides):
                    master_bm.faces.new([
                        br_prev_ring[j],
                        br_prev_ring[(j + 1) % sides],
                        ring_verts[(j + 1) % sides],
                        ring_verts[j]
                    ])
            br_prev_ring = ring_verts

        # Secondary Spikelets along the branch
        num_sub_spikelets = max(2, int(8 * (branch_length / max_plume_radius)))
        for s_i in range(num_sub_spikelets):
            st = (s_i + 0.3) / (num_sub_spikelets + 0.3)
            sp_idx = int(st * br_segments)
            sp_pos = br_pts[min(sp_idx, len(br_pts) - 1)]
            
            sp_angle = s_i * 2.4 + rng.uniform(-0.4, 0.4)
            sp_rot_matrix = Euler((
                rng.uniform(-0.3, 0.3),
                rng.uniform(0.15, 0.45),
                sp_angle
            )).to_matrix()
            
            branch_tangent = (br_pts[-1] - br_pts[0]).normalized()
            base_rot = branch_tangent.to_track_quat('Z', 'Y').to_matrix()
            
            scale_val = rng.uniform(0.9, 1.3) * (1.0 - 0.25 * t_plume)
            scale_matrix = Matrix.Scale(scale_val, 4)
            
            transform_matrix = Matrix.Translation(sp_pos).to_4x4() @ \
                               base_rot.to_4x4() @ \
                               sp_rot_matrix.to_4x4() @ \
                               scale_matrix

            temp_bm = spikelet_template_bm.copy()
            temp_bm.transform(transform_matrix)
            
            temp_bm.to_mesh(bpy.data.meshes.new("temp"))
            temp_mesh = bpy.data.meshes["temp"]
            master_bm.from_mesh(temp_mesh)
            bpy.data.meshes.remove(temp_mesh)
            temp_bm.free()

    spikelet_template_bm.free()

    # Build mesh
    mesh_data = bpy.data.meshes.new("ReedInflorescenceMesh")
    master_bm.to_mesh(mesh_data)
    master_bm.free()
    
    reed_obj = bpy.data.objects.new("ReedInflorescence", mesh_data)
    bpy.context.collection.objects.link(reed_obj)
    
    for poly in mesh_data.polygons:
        poly.use_smooth = True
        
    mat = create_muted_green_material()
    reed_obj.data.materials.append(mat)
    
    return reed_obj

def setup_scene_lighting_and_camera():
    """Setup balanced ambient lighting and elevated perspective camera."""
    # Balanced World Lighting so colors don't blow out against black
    world = bpy.context.scene.world
    if not world:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    world.use_nodes = True
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs['Color'].default_value = (0.05, 0.06, 0.05, 1.0)
        bg_node.inputs['Strength'].default_value = 1.0
        
    # Main Key Light (Soft Sun Light)
    key_light_data = bpy.data.lights.new(name="KeySun", type='SUN')
    key_light_data.energy = 1.8
    key_light_data.angle = math.radians(25.0)
    key_light = bpy.data.objects.new(name="KeySun", object_data=key_light_data)
    bpy.context.collection.objects.link(key_light)
    key_light.rotation_euler = Euler((math.radians(45), math.radians(20), math.radians(-30)), 'XYZ')

    # Fill Light (Soft side light)
    fill_light_data = bpy.data.lights.new(name="FillSun", type='SUN')
    fill_light_data.energy = 0.8
    fill_light_data.angle = math.radians(35.0)
    fill_light = bpy.data.objects.new(name="FillSun", object_data=fill_light_data)
    bpy.context.collection.objects.link(fill_light)
    fill_light.rotation_euler = Euler((math.radians(-30), math.radians(-40), math.radians(120)), 'XYZ')

    # Camera - Slightly elevated perspective framed nicely on the plume
    cam_data = bpy.data.cameras.new("ViewCamera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("ViewCamera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    
    cam_obj.location = Vector((0.7, -0.9, 0.65))
    target = Vector((0.0, 0.0, 0.52))
    direction = target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    
    bpy.context.scene.camera = cam_obj

def main():
    clear_scene()
    build_reed_inflorescence()
    setup_scene_lighting_and_camera()

if __name__ == "__main__":
    main()