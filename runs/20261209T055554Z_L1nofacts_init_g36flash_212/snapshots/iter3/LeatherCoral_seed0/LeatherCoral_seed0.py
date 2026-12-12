import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh_data in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh_data, do_unlink=True)

def build_leather_coral_mesh():
    S = 72          # Radial sectors
    R_top = 26      # Radial rings on top surface
    R_margin = 6    # Margin curve rings for thick cushion edge
    R_under = 12    # Underside rings
    R_stalk = 10    # Stalk height rings

    verts = []
    faces = []

    def get_R_max(theta):
        # Organic multi-lobed boundary with smooth rounded lobes
        return 2.3 * (1.0 
                       + 0.18 * math.sin(4 * theta + 0.3) 
                       + 0.12 * math.cos(3 * theta - 0.6) 
                       + 0.06 * math.sin(7 * theta + 1.1))

    def get_z_top(u, theta, r_val):
        x = r_val * math.cos(theta)
        y = r_val * math.sin(theta)

        # Integrated rounded fleshy central spire (smooth Gaussian dome shape)
        r_spire = math.hypot(x - 0.08, y - 0.05)
        spire_shape = math.exp(-((r_spire / 0.55)**2.0))
        z_spire = 1.20 * spire_shape * (1.0 + 0.09 * math.sin(3 * theta + 0.5) + 0.05 * math.cos(5 * theta))

        # Thick, fleshy lobed elevation and capitulum cushion shape
        z_cushion = 0.42 * (1.0 - 0.35 * (u**2))
        z_lobes = 0.24 * (u**1.3) * (math.sin(4 * theta + 0.3) + 0.5 * math.cos(3 * theta - 0.5))
        z_edge_undul = 0.09 * (u**2.2) * math.sin(8 * theta + 0.6 * math.sin(4 * theta))
        
        # Smooth organic surface undulations
        z_noise = (0.035 * math.sin(5 * x + 2 * y) * math.cos(4 * y - 2 * x) +
                   0.018 * math.sin(10 * x) * math.cos(10 * y))

        return z_spire + z_cushion + z_lobes + z_edge_undul + z_noise

    # --- Top Surface ---
    center_z = get_z_top(0.0, 0.0, 0.0)
    verts.append(Vector((0.0, 0.0, center_z)))

    grid_top = []
    for i in range(1, R_top + 1):
        u = i / R_top
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            r = u * R_max
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = get_z_top(u, theta, r)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_top.append(ring_verts)

    for j in range(S):
        j_next = (j + 1) % S
        faces.append([0, grid_top[0][j], grid_top[0][j_next]])

    for i in range(R_top - 1):
        r_curr = grid_top[i]
        r_next = grid_top[i + 1]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([r_curr[j], r_next[j], r_next[j_next], r_curr[j_next]])

    # --- Thick Rounded Margin Lip ---
    grid_margin = []
    last_top_ring = grid_top[-1]

    for m in range(1, R_margin + 1):
        frac = m / R_margin
        phi = frac * math.pi  # 180-degree profile loop around margin edge
        ring_verts = []

        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            z_top_edge = get_z_top(1.0, theta, R_max)

            # Plump lip profile extending slightly outward then curving underneath
            r_offset = 0.15 * math.sin(phi)
            z_offset = -0.24 * (1.0 - math.cos(phi)) / 2.0

            r = R_max + r_offset
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = z_top_edge + z_offset

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_margin.append(ring_verts)

    prev_ring = last_top_ring
    for m in range(R_margin):
        curr_ring = grid_margin[m]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]])
        prev_ring = curr_ring

    # --- Underside Surface ---
    grid_under = []
    last_margin_ring = grid_margin[-1]
    stalk_top_r_ratio = 0.35
    stalk_top_z = 0.22

    for k in range(1, R_under + 1):
        v = k / R_under
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            margin_bottom_r = R_max
            z_margin_bottom = get_z_top(1.0, theta, R_max) - 0.24

            # Smooth organic curve inward toward stalk
            r = margin_bottom_r * (1.0 - v * (1.0 - stalk_top_r_ratio))
            z = z_margin_bottom * (1.0 - v) + stalk_top_z * v - 0.08 * math.sin(v * math.pi)

            x = r * math.cos(theta)
            y = r * math.sin(theta)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_under.append(ring_verts)

    prev_ring = last_margin_ring
    for k in range(R_under):
        curr_ring = grid_under[k]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]])
        prev_ring = curr_ring

    # --- Stalk (Trunk Base) ---
    grid_stalk = []
    last_under_ring = grid_under[-1]

    for st in range(1, R_stalk + 1):
        w = st / R_stalk
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            flare = 1.0 + 0.22 * (w**2)
            r = stalk_top_r_ratio * R_max * flare * (1.0 + 0.04 * math.sin(6 * theta))
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = stalk_top_z * (1.0 - w)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_stalk.append(ring_verts)

    prev_ring = last_under_ring
    for st in range(R_stalk):
        curr_ring = grid_stalk[st]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]])
        prev_ring = curr_ring

    # Bottom Base Cap at z=0
    bottom_center_idx = len(verts)
    verts.append(Vector((0.0, 0.0, 0.0)))
    last_stalk_ring = grid_stalk[-1]
    for j in range(S):
        j_next = (j + 1) % S
        faces.append([bottom_center_idx, last_stalk_ring[j_next], last_stalk_ring[j]])

    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh

def add_micro_polyps(obj):
    random.seed(101)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    # Define 8-star flared micro-polyp geometry template
    polyp_v_template = []
    for k in range(8):
        ang = k * math.pi / 4
        polyp_v_template.append(Vector((0.006 * math.cos(ang), 0.006 * math.sin(ang), 0.0)))
    for k in range(8):
        ang = k * math.pi / 4
        polyp_v_template.append(Vector((0.008 * math.cos(ang), 0.008 * math.sin(ang), 0.012)))
    for k in range(8):
        ang = k * math.pi / 4
        r_t = 0.014 if k % 2 == 0 else 0.010
        z_t = 0.024 if k % 2 == 0 else 0.019
        polyp_v_template.append(Vector((r_t * math.cos(ang), r_t * math.sin(ang), z_t)))
    polyp_v_template.append(Vector((0.0, 0.0, 0.015)))
    tip_idx = 24

    polyp_f_template = []
    for k in range(8):
        k_next = (k + 1) % 8
        polyp_f_template.append([k, k_next, 8 + k_next, 8 + k])
        polyp_f_template.append([8 + k, 8 + k_next, 16 + k_next, 16 + k])
        polyp_f_template.append([16 + k, 16 + k_next, tip_idx])

    candidate_faces = [f for f in bm.faces if f.normal.z > 0.35 and f.calc_center_median().z > 0.12]

    for face in candidate_faces:
        if random.random() > 0.50:
            continue

        center = face.calc_center_median()
        normal = face.normal.normalized()

        rot_quat = normal.to_track_quat('Z', 'Y')
        rot_matrix = rot_quat.to_matrix().to_4x4()
        rot_z = Matrix.Rotation(random.uniform(0, 2 * math.pi), 4, 'Z')
        scale_val = random.uniform(0.75, 1.30)
        scale_matrix = Matrix.Scale(scale_val, 4)

        transform_m = Matrix.Translation(center) @ rot_matrix @ rot_z @ scale_matrix

        new_bm_verts = []
        for v_loc in polyp_v_template:
            world_v = transform_m @ v_loc
            new_bm_verts.append(bm.verts.new(world_v))

        for f_indices in polyp_f_template:
            try:
                bm.faces.new([new_bm_verts[idx] for idx in f_indices])
            except ValueError:
                pass

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

def main():
    clear_scene()

    coral_mesh = build_leather_coral_mesh()
    coral_obj = bpy.data.objects.new("LeatherCoral", coral_mesh)
    bpy.context.collection.objects.link(coral_obj)

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    # Apply Subdivision Surface for smooth, rounded, fleshy lobes & organic spire
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    # Dense granular micro-polyp population on top surface
    add_micro_polyps(coral_obj)

    # Shade smooth all polygons
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True

if __name__ == "__main__":
    main()