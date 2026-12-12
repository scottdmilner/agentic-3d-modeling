import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Clear existing objects and reset cursor position."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def generate_pad_bmesh(height, width, thickness, bend, segments=24, rings=24):
    """
    Generate a single cladode (pad) bmesh centered along Z from 0 to height.
    Forms a smooth, flattened oval shape pinched at the base and tapered at the edges.
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_subsegments=segments, v_subsegments=rings, radius=1.0)
    
    for v in bm.verts:
        # Normalized height from 0.0 (base) to 1.0 (top)
        z_norm = (v.co.z + 1.0) * 0.5
        
        # Profile envelopes: wide upper-middle body, pinched base, rounded top
        w_env = math.sin(math.pi * math.pow(z_norm, 0.65)) * (1.0 - 0.12 * z_norm)
        t_env = math.sin(math.pi * math.pow(z_norm, 0.55)) * (1.0 - 0.15 * z_norm)
        
        # Taper Y near lateral edges X to form a natural pinched pad rim
        x_rel = v.co.x
        edge_factor = math.sqrt(max(0.02, 1.0 - 0.45 * x_rel * x_rel))
        
        # Squeeze base connection area tightly
        if z_norm < 0.1:
            base_taper = (z_norm / 0.1) * 0.5 + 0.5
            w_env *= base_taper
            t_env *= base_taper
            
        new_x = v.co.x * (width * 0.5) * w_env
        new_y = v.co.y * (thickness * 0.5) * t_env * edge_factor
        new_z = z_norm * height
        
        # Add subtle natural planar bend along height
        new_y += bend * (z_norm ** 2)
        
        v.co = Vector((new_x, new_y, new_z))
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def build_prickly_pear():
    clear_scene()

    # Hierarchy definition for stacked pads:
    # (id, parent_id, attach_ux, attach_uz, height, width, thickness, rot_deg, bend)
    # attach_ux: -1.0 (left rim) to 1.0 (right rim)
    # attach_uz: height fraction along parent where child attaches (0.80 - 0.98)
    pads_data = [
        # Base Trunk Pad
        (0,  None,  0.00, 0.00, 1.25, 0.70, 0.16, (0, 0, 0),        0.04),
        
        # First Tier Branches
        (1,  0,    -0.45, 0.86, 1.05, 0.60, 0.14, (12, -15, 28),   0.03),
        (2,  0,     0.42, 0.88, 1.10, 0.62, 0.14, (-8, 14, -25),  -0.03),
        (3,  0,     0.02, 0.96, 0.98, 0.55, 0.13, (-16, 4, 5),     0.02),
        
        # Second Tier Branches (Left Side)
        (4,  1,    -0.42, 0.84, 0.85, 0.50, 0.12, (15, -12, 32),   0.02),
        (5,  1,     0.35, 0.88, 0.80, 0.46, 0.12, (-10, 15, -15), -0.02),
        
        # Second Tier Branches (Right Side)
        (6,  2,     0.44, 0.85, 0.90, 0.52, 0.12, (10, 18, -32),  -0.03),
        (7,  2,    -0.32, 0.90, 0.82, 0.48, 0.12, (-14, -8, 12),   0.02),
        
        # Second Tier Branch (Center)
        (8,  3,     0.10, 0.88, 0.78, 0.45, 0.11, (-18, -10, -10), 0.02),
        
        # Third Tier Top Pads & Buds
        (9,   4,   -0.32, 0.82, 0.68, 0.40, 0.10, (8, -18, 24),    0.02),
        (10,  4,    0.30, 0.85, 0.52, 0.33, 0.09, (-5, 10, -8),   -0.01),
        (11,  6,    0.35, 0.82, 0.70, 0.42, 0.10, (14, 22, -26),  -0.02),
        (12,  6,   -0.25, 0.86, 0.50, 0.32, 0.08, (-8, -10, 12),   0.01),
        (13,  7,    0.15, 0.84, 0.64, 0.38, 0.09, (6, 12, -15),   -0.02),
        (14,  8,   -0.20, 0.85, 0.58, 0.35, 0.09, (10, -15, 18),   0.01),
        (15,  5,    0.20, 0.80, 0.45, 0.29, 0.08, (12, -8, 15),    0.01),
    ]

    world_transforms = {}
    pad_dims = {}
    pad_bends = {}

    final_bm = bmesh.new()

    for pad_id, parent_id, u_x, u_z, h, w, t, rot_deg, bend in pads_data:
        pad_dims[pad_id] = (h, w, t)
        pad_bends[pad_id] = bend
        
        # Create pad geometry
        bm_pad = generate_pad_bmesh(h, w, t, bend)

        if parent_id is None:
            # Root pad at scene origin
            M_world = Matrix.Identity(4)
        else:
            # Attach relative to parent's upper contour line
            M_parent = world_transforms[parent_id]
            h_p, w_p, t_p = pad_dims[parent_id]
            bend_p = pad_bends[parent_id]

            # Calculate precise attachment point on parent pad edge
            z_att = u_z * h_p
            w_env = math.sin(math.pi * math.pow(u_z, 0.65)) * (1.0 - 0.12 * u_z)
            x_att = u_x * (w_p * 0.5) * w_env
            y_att = bend_p * (u_z ** 2)

            P_local = Vector((x_att, y_att, z_att))

            # Rotation matrix relative to parent alignment
            rot_rad = [math.radians(a) for a in rot_deg]
            R_child = Euler(rot_rad, 'XYZ').to_matrix().to_4x4()
            T_child = Matrix.Translation(P_local)

            M_world = M_parent @ T_child @ R_child

        world_transforms[pad_id] = M_world

        # Transform vertices into world space and merge into master bmesh
        bm_pad.transform(M_world)
        
        # Mark all faces as smooth
        for f in bm_pad.faces:
            f.smooth = True
            
        final_bm.from_mesh(bm_pad)
        bm_pad.free()

    # Recalculate combined mesh normals
    bmesh.ops.recalc_face_normals(final_bm, faces=final_bm.faces)

    # Convert bmesh to mesh object
    mesh_data = bpy.data.meshes.new("PricklyPear_Mesh")
    final_bm.to_mesh(mesh_data)
    final_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh_data)
    bpy.context.collection.objects.link(cactus_obj)
    
    # Set active object
    bpy.context.view_layer.objects.active = cactus_obj
    cactus_obj.select_set(True)

    # Smooth shading operator pass
    bpy.ops.object.shade_smooth()

    # Plain white diffuse material setup
    mat = bpy.data.materials.new(name="PlainWhiteMaterial")
    if mat.node_tree:
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.40
    
    cactus_obj.data.materials.append(mat)

if __name__ == "__main__":
    build_prickly_pear()
