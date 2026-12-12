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
    
    for block in [bpy.data.meshes, bpy.data.materials, bpy.data.curves]:
        for item in block:
            block.remove(item)

def create_muted_green_material():
    """Create a soft, muted green material for the reed plume."""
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
        # Soft, muted olive/sage green color (Linear RGB)
        bsdf.inputs['Base Color'].default_value = (0.22, 0.30, 0.18, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.75
        
        # Add slight sheen/subsurface if available in standard inputs
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.15
            if 'Subsurface Color' in bsdf.inputs:
                bsdf.inputs['Subsurface Color'].default_value = (0.30, 0.38, 0.22, 1.0)
        elif 'Subsurface' in bsdf.inputs:
            bsdf.inputs['Subsurface'].default_value = 0.15
            
    return mat

def create_spikelet_bmesh(random_seed=0):
    """
    Creates a single spikelet unit with a small glume husk and fine feathery hairs.
    Returns a bmesh object.
    """
    rng = random.Random(random_seed)
    bm = bmesh.new()
    
    # Central glume husk (slender spindle shape)
    husk_segments = 5
    husk_length = 0.006  # 6mm
    husk_radius = 0.0006 # 0.6mm
    
    prev_ring = None
    for i in range(husk_segments + 1):
        t = i / husk_segments
        z = t * husk_length
        # Radius profile: sharp tip, slightly wider base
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

    # Feathery hairs radiating from the base and middle of the glume
    num_hairs = rng.randint(6, 10)
    for h in range(num_hairs):
        hair_angle = (h / num_hairs) * 2 * math.pi + rng.uniform(-0.3, 0.3)
        hair_tilt = rng.uniform(0.2, 0.6) # Radiate outward
        hair_length = rng.uniform(0.012, 0.022) # 12 - 22mm
        
        # Attach point along husk
        attach_t = rng.uniform(0.1, 0.5)
        base_pos = Vector((0, 0, attach_t * husk_length))
        
        # Hair trajectory direction
        dir_vec = Vector((
            math.cos(hair_angle) * math.sin(hair_tilt),
            math.sin(hair_angle) * math.sin(hair_tilt),
            math.cos(hair_tilt)
        )).normalized()
        
        # Create a tapering ribbon/hair
        hair_segments = 3
        curr_pos = base_pos.copy()
        prev_w_verts = None
        
        # Perpendicular vector for width
        up_ref = Vector((0, 0, 1))
        if abs(dir_vec.z) > 0.9:
            up_ref = Vector((1, 0, 0))
        side_vec = dir_vec.cross(up_ref).normalized()
        
        width = 0.00025 # Very fine hair
        
        for s in range(hair_segments + 1):
            st = s / hair_segments
            # Hair bends slightly upward/outward under flexibility
            bend_offset = dir_vec * (hair_length / hair_segments)
            bend_offset.z += st * st * 0.002 # Slight curve upwards
            curr_pos = curr_pos + bend_offset
            
            w = width * (1.0 - st * 0.85)
            v1 = bm.verts.new(curr_pos - side_vec * w)
            v2 = bm.verts.new(curr_pos + side_vec * w)
            
            if prev_w_verts:
                bm.faces.new([prev_w_verts[0], prev_w_verts[1], v2, v1])
            prev_w_verts = (v1, v2)
            
    return bm

def build_reed_inflorescence():
    """Generates the main stem, plume branches, and feathery spikelet geometry."""
    rng = random.Random(42)
    
    # Parameters for overall structure
    stem_total_height = 0.85     # Total height in meters
    plume_start_height = 0.38    # Where the conical plume begins
    plume_height = stem_total_height - plume_start_height
    max_plume_radius = 0.075     # Maximum spread radius of plume
    
    num_main_branches = 140      # Dense cluster of branches
    
    # Main BMesh to aggregate everything
    master_bm = bmesh.new()
    
    # -------------------------------------------------------------
    # 1. Main Stem (Rachis) Creation
    # -------------------------------------------------------------
    stem_segments = 40
    stem_radius_base = 0.0045   # 4.5mm base
    stem_radius_top = 0.0008    # 0.8mm top
    
    # Slight natural curve for the main stem
    stem_pts = []
    for i in range(stem_segments + 1):
        t = i / stem_segments
        z = t * stem_total_height
        # Subtle organic s-curve / bend
        x = math.sin(t * math.pi * 0.8) * 0.025 * (t ** 1.5)
        y = (1.0 - math.cos(t * math.pi * 0.5)) * 0.015 * (t ** 1.5)
        stem_pts.append(Vector((x, y, z)))

    prev_ring = None
    for i, pt in enumerate(stem_pts):
        t = i / stem_segments
        r = stem_radius_base * (1.0 - t) + stem_radius_top * t
        
        # Tangent vector for ring orientation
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

    # Pre-generate a template spikelet bmesh
    spikelet_template_bm = create_spikelet_bmesh(seed_val := 123)

    # -------------------------------------------------------------
    # 2. Inflorescence Branches & Spikelets
    # -------------------------------------------------------------
    for i in range(num_main_branches):
        # Progress along the plume region (0.0 to 1.0)
        t_plume = i / (num_main_branches - 1)
        
        # Position along main stem
        z_curr = plume_start_height + t_plume * plume_height
        
        # Find position and orientation on main stem
        stem_idx = int(z_curr / stem_total_height * stem_segments)
        stem_idx = max(0, min(stem_segments - 1, stem_idx))
        stem_pos = stem_pts[stem_idx]
        stem_tangent = (stem_pts[stem_idx + 1] - stem_pts[stem_idx]).normalized()
        
        # Golden ratio spiral angle + jitter for dense uniform distribution
        golden_angle = 137.507764 * (math.pi / 180.0)
        phi = i * golden_angle + rng.uniform(-0.15, 0.15)
        
        # Conical envelope shape profile:
        # Starts narrow at base of plume, expands quickly, tapers tightly at top
        envelope = math.sin((t_plume ** 0.75) * math.pi) * (1.0 - 0.7 * t_plume)
        branch_length = (max_plume_radius * 1.8) * envelope * rng.uniform(0.75, 1.1)
        branch_length = max(0.015, branch_length) # Minimum branch length
        
        # Upward angle: lower branches spread out more (~45°), upper branches are more vertical (~15°)
        upward_angle = math.radians(45.0 * (1.0 - 0.65 * t_plume) + rng.uniform(-4, 4))
        
        # Calculate branch direction vector
        radial_dir = Vector((math.cos(phi), math.sin(phi), 0))
        # Align radial dir perpendicular to stem tangent
        proj = radial_dir - stem_tangent * radial_dir.dot(stem_tangent)
        if proj.length > 0.001:
            radial_dir = proj.normalized()
        
        # Blend radial direction with stem tangent direction (upwards)
        branch_dir = (radial_dir * math.sin(upward_angle) + stem_tangent * math.cos(upward_angle)).normalized()
        
        # Create Primary Branch stem (thin cylinder)
        br_segments = 5
        br_pts = []
        br_radius_base = 0.0009 * (1.0 - 0.5 * t_plume)
        
        for b_i in range(br_segments + 1):
            bt = b_i / br_segments
            # Slightly droop outwards near the end of the branch
            droop = Vector((0, 0, -0.012 * (bt ** 2.0)))
            pt = stem_pos + (branch_dir * (bt * branch_length)) + droop
            br_pts.append(pt)
            
        # Draw branch geometry
        br_prev_ring = None
        for b_i, b_pt in enumerate(br_pts):
            bt = b_i / br_segments
            r_br = br_radius_base * (1.0 - 0.8 * bt)
            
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

        # Place Secondary Spikelets along the branch
        num_sub_spikelets = max(2, int(7 * (branch_length / max_plume_radius)))
        for s_i in range(num_sub_spikelets):
            st = (s_i + 0.5) / num_sub_spikelets
            
            # Position along branch
            sp_idx = int(st * br_segments)
            sp_pos = br_pts[min(sp_idx, len(br_pts) - 1)]
            
            # Spikelet orientation: aligned with branch but splayed outwards
            sp_angle = s_i * 2.4 + rng.uniform(-0.5, 0.5)
            sp_rot_matrix = Euler((
                rng.uniform(-0.4, 0.4),
                rng.uniform(0.2, 0.6), # splay outwards
                sp_angle
            )).to_matrix()
            
            # Compute final transform matrix for spikelet unit
            branch_tangent = (br_pts[-1] - br_pts[0]).normalized()
            base_rot = branch_tangent.to_track_quat('Z', 'Y').to_matrix()
            
            scale_val = rng.uniform(0.85, 1.25) * (1.0 - 0.3 * t_plume)
            scale_matrix = Matrix.Scale(scale_val, 4)
            
            transform_matrix = Matrix.Translation(sp_pos).to_4x4() @ \
                               base_rot.to_4x4() @ \
                               sp_rot_matrix.to_4x4() @ \
                               scale_matrix

            # Instancing spikelet bmesh into master bmesh
            temp_bm = spikelet_template_bm.copy()
            temp_bm.transform(transform_matrix)
            
            # Merge temp_bm into master_bm
            temp_bm.to_mesh(bpy.data.meshes.new("temp"))
            temp_mesh = bpy.data.meshes["temp"]
            master_bm.from_mesh(temp_mesh)
            bpy.data.meshes.remove(temp_mesh)
            temp_bm.free()

    spikelet_template_bm.free()

    # Create mesh object from master bmesh
    mesh_data = bpy.data.meshes.new("ReedInflorescenceMesh")
    master_bm.to_mesh(mesh_data)
    master_bm.free()
    
    reed_obj = bpy.data.objects.new("ReedInflorescence", mesh_data)
    bpy.context.collection.objects.link(reed_obj)
    
    # Smooth shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True
        
    # Assign material
    mat = create_muted_green_material()
    reed_obj.data.materials.append(mat)
    
    # Orient/Center slightly for ideal rendering view
    reed_obj.select_set(True)
    bpy.context.view_layer.objects.active = reed_obj
    
    return reed_obj

def setup_scene_view():
    """Setup camera and light for presentation rendered from a slightly elevated perspective."""
    # Create camera
    cam_data = bpy.data.cameras.new("ViewCamera")
    cam_data.lens = 65
    cam_obj = bpy.data.objects.new("ViewCamera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    
    # Elevated perspective looking down at the plume center (~0.5m height)
    cam_obj.location = Vector((0.75, -0.85, 0.65))
    
    # Target center of the plume
    target = Vector((0.0, 0.0, 0.50))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    bpy.context.scene.camera = cam_obj
    
    # Add key lighting (Soft sun/directional light for natural foliage look)
    light_data = bpy.data.lights.new(name="SunLight", type='SUN')
    light_data.energy = 3.5
    light_data.angle = math.radians(15.0) # Soft shadows
    light_obj = bpy.data.objects.new(name="SunLight", object_data=light_data)
    bpy.context.collection.objects.link(light_obj)
    light_obj.location = Vector((2.0, -2.0, 4.0))
    light_obj.rotation_euler = Euler((math.radians(40), math.radians(15), math.radians(-20)), 'XYZ')

def main():
    clear_scene()
    build_reed_inflorescence()
    setup_scene_view()

if __name__ == "__main__":
    main()