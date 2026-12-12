import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def build_herbivorous_quadruped():
    # Set seed for reproducible organic fur distribution
    random.seed(42)

    # 1. Clear default scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

    bpy.context.scene.cursor.location = (0, 0, 0)

    # 2. Create BMesh for construction
    bm = bmesh.new()

    # Helper: add deformed icosphere ellipsoid
    def add_ellipsoid(center, radii, subdivisions=2):
        res = bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)
        verts = res['verts']
        for v in verts:
            v.co.x *= radii[0]
            v.co.y *= radii[1]
            v.co.z *= radii[2]
            v.co += center
        return verts

    # Helper: add tapered cylindrical limb segment
    def add_limb_segment(p1, p2, r1, r2, segments=10):
        v_dir = p2 - p1
        length = v_dir.length
        if length < 1e-4:
            return
        z_axis = Vector((0, 0, 1))
        rot_q = z_axis.rotation_difference(v_dir.normalized())
        rot_m = rot_q.to_matrix().to_4x4()

        verts = []
        rings = 5
        for ring in range(rings + 1):
            t = ring / rings
            r = r1 * (1 - t) + r2 * t
            center = p1 + v_dir * t
            ring_verts = []
            for i in range(segments):
                angle = 2 * math.pi * i / segments
                x = math.cos(angle) * r
                y = math.sin(angle) * r
                local_pt = Vector((x, y, 0))
                world_pt = rot_m @ local_pt + center
                v = bm.verts.new(world_pt)
                ring_verts.append(v)
            verts.append(ring_verts)

        for ring in range(rings):
            r1_v = verts[ring]
            r2_v = verts[ring + 1]
            for i in range(segments):
                ni = (i + 1) % segments
                bm.faces.new([r1_v[i], r1_v[ni], r2_v[ni], r2_v[i]])

    # Helper: add broad rounded paw with padded toes
    def add_paw(center, radii, side):
        add_ellipsoid(center, radii, subdivisions=2)
        toe_angles = [-0.55, -0.18, 0.18, 0.55]
        for angle in toe_angles:
            toe_x = center.x + math.sin(angle) * radii[0] * 1.15
            toe_y = center.y + math.cos(angle) * radii[1] * 1.15
            toe_z = center.z - radii[2] * 0.25
            toe_center = Vector((toe_x, toe_y, toe_z))
            toe_radii = (radii[0] * 0.30, radii[1] * 0.36, radii[2] * 0.65)
            add_ellipsoid(toe_center, toe_radii, subdivisions=1)

    # --- BASE BODY GEOMETRY ---
    # Main rounded torso barrel
    add_ellipsoid(Vector((0, 0.10, 1.35)), (0.80, 1.12, 0.74), subdivisions=3)
    # Broad rounded back & shoulder hump
    add_ellipsoid(Vector((0, 0.52, 1.68)), (0.84, 0.76, 0.60), subdivisions=3)
    # Hips / Rump
    add_ellipsoid(Vector((0, -0.76, 1.48)), (0.76, 0.70, 0.60), subdivisions=3)
    # Deep chest
    add_ellipsoid(Vector((0, 0.86, 1.24)), (0.74, 0.56, 0.60), subdivisions=2)

    # Short thick neck
    add_ellipsoid(Vector((0, 1.32, 1.48)), (0.54, 0.48, 0.48), subdivisions=2)

    # Small broad head & herbivore muzzle
    add_ellipsoid(Vector((0, 1.86, 1.48)), (0.42, 0.44, 0.38), subdivisions=2)
    # Muzzle / Blunt snout
    add_ellipsoid(Vector((0, 2.26, 1.34)), (0.35, 0.38, 0.29), subdivisions=2)
    # Lower jaw
    add_ellipsoid(Vector((0, 2.20, 1.20)), (0.29, 0.32, 0.19), subdivisions=2)

    # Ears (Left & Right)
    for side in [-1, 1]:
        ear_pos = Vector((side * 0.38, 1.78, 1.78))
        add_ellipsoid(ear_pos, (0.15, 0.22, 0.09), subdivisions=1)

    # Small rounded eyes
    for side in [-1, 1]:
        eye_pos = Vector((side * 0.35, 2.05, 1.50))
        add_ellipsoid(eye_pos, (0.07, 0.07, 0.07), subdivisions=1)

    # Thick Front Legs (Left & Right)
    for side in [-1, 1]:
        shoulder_pos = Vector((side * 0.68, 0.68, 1.28))
        knee_pos = Vector((side * 0.64, 0.68, 0.65))
        ankle_pos = Vector((side * 0.62, 0.70, 0.22))
        paw_pos = Vector((side * 0.62, 0.75, 0.14))

        add_ellipsoid(shoulder_pos, (0.35, 0.37, 0.37), subdivisions=2)
        add_limb_segment(shoulder_pos, knee_pos, 0.25, 0.21, segments=10)
        add_limb_segment(knee_pos, ankle_pos, 0.21, 0.19, segments=10)
        add_paw(paw_pos, (0.29, 0.35, 0.13), side)

    # Thick Rear Legs (Left & Right)
    for side in [-1, 1]:
        hip_pos = Vector((side * 0.72, -0.75, 1.32))
        hock_pos = Vector((side * 0.66, -0.82, 0.65))
        ankle_pos = Vector((side * 0.64, -0.76, 0.22))
        paw_pos = Vector((side * 0.64, -0.72, 0.14))

        add_ellipsoid(hip_pos, (0.39, 0.43, 0.43), subdivisions=2)
        add_limb_segment(hip_pos, hock_pos, 0.27, 0.22, segments=10)
        add_limb_segment(hock_pos, ankle_pos, 0.22, 0.20, segments=10)
        add_paw(paw_pos, (0.31, 0.37, 0.13), side)

    # Short thick tail
    tail_start = Vector((0, -1.38, 1.38))
    tail_end = Vector((0, -1.72, 1.05))
    add_limb_segment(tail_start, tail_end, 0.17, 0.08, segments=8)

    # Recalculate face normals for body mesh
    bmesh.ops.recalc_face_normals(bm)

    # Cache base faces for fur strand placement
    base_faces = list(bm.faces)

    # --- PROCEDURAL SHAGGY FUR TUFTS ---
    # Generate high-density geometric hair strands covering every surface
    for face in base_faces:
        center = face.calc_center_median()
        normal = face.normal.normalized()
        area = face.calc_area()

        y_pos = center.y
        z_pos = center.z

        # Define fur coat length and sag density per region
        if z_pos > 1.35 and -0.9 < y_pos < 1.1:
            # Broad back & shoulder hump: long woolly fur coat
            tuft_density = 520
            len_base = 0.27
            gravity = Vector((0, 0, -0.13))
        elif z_pos <= 1.35 and z_pos > 0.7 and -1.2 < y_pos < 1.0:
            # Flanks & belly: long shaggy drape
            tuft_density = 460
            len_base = 0.29
            gravity = Vector((0, 0, -0.24))
        elif y_pos >= 1.1 and z_pos > 1.0:
            if y_pos > 1.9:
                # Face & muzzle: shorter dense fur
                tuft_density = 580
                len_base = 0.11
                gravity = Vector((0, 0, -0.05))
            else:
                # Neck & head top: thick woolly mane
                tuft_density = 520
                len_base = 0.23
                gravity = Vector((0, 0, -0.16))
        elif z_pos <= 0.7:
            # Legs & paws: thick shaggy leg fur down to paws
            tuft_density = 440
            len_base = 0.15
            gravity = Vector((0, 0, -0.16))
        else:
            # Rump & underside
            tuft_density = 400
            len_base = 0.21
            gravity = Vector((0, 0, -0.18))

        # Calculate tufts per face
        expected_tufts = area * tuft_density
        num_tufts = int(expected_tufts)
        if random.random() < (expected_tufts - num_tufts):
            num_tufts += 1

        num_tufts = min(num_tufts, 5)

        for _ in range(num_tufts):
            r_off = Vector((random.uniform(-0.04, 0.04), random.uniform(-0.04, 0.04), random.uniform(-0.04, 0.04)))
            p_surf = center + r_off

            rand_dir = Vector((random.uniform(-0.18, 0.18), random.uniform(-0.18, 0.18), random.uniform(-0.15, 0.15)))
            t_dir = (normal * 0.68 + gravity + rand_dir).normalized()
            t_len = len_base * random.uniform(0.82, 1.22)

            num_strands = random.randint(2, 3)
            for st in range(num_strands):
                s_off = Vector((random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02), random.uniform(-0.01, 0.01)))
                sb = p_surf + s_off
                sd = (t_dir + Vector((random.uniform(-0.14, 0.14), random.uniform(-0.14, 0.14), random.uniform(-0.14, 0.14)))).normalized()
                
                sm = sb + sd * (t_len * 0.52) + Vector((0, 0, -0.02 * t_len))
                st_pt = sb + sd * t_len + Vector((0, 0, -0.06 * t_len))

                r_base = random.uniform(0.012, 0.019) * (t_len / 0.22)
                r_mid = r_base * 0.55

                # Build 3-sided tapered strand
                if abs(sd.z) < 0.9:
                    u_vec = sd.cross(Vector((0, 0, 1))).normalized()
                else:
                    u_vec = sd.cross(Vector((1, 0, 0))).normalized()
                v_vec = sd.cross(u_vec).normalized()

                # Base ring
                b_verts = []
                for i in range(3):
                    ang = 2 * math.pi * i / 3
                    pt = sb + (u_vec * math.cos(ang) + v_vec * math.sin(ang)) * r_base
                    b_verts.append(bm.verts.new(pt))

                # Mid ring
                m_verts = []
                for i in range(3):
                    ang = 2 * math.pi * i / 3
                    pt = sm + (u_vec * math.cos(ang) + v_vec * math.sin(ang)) * r_mid
                    m_verts.append(bm.verts.new(pt))

                # Tip vertex
                tip_v = bm.verts.new(st_pt)

                # Connect quad & triangle faces
                for i in range(3):
                    ni = (i + 1) % 3
                    bm.faces.new([b_verts[i], b_verts[ni], m_verts[ni], m_verts[i]])
                    bm.faces.new([m_verts[i], m_verts[ni], tip_v])

    # Recalculate normals and set smooth shading
    bmesh.ops.recalc_face_normals(bm)
    for f in bm.faces:
        f.smooth = True

    # 3. Create object and link to scene
    mesh_data = bpy.data.meshes.new("HerbivorousQuadrupedMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    obj = bpy.data.objects.new("HerbivorousQuadruped", mesh_data)
    bpy.context.collection.objects.link(obj)

    # Set active object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Add Subdivision Surface modifier for fluffy organic finish
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    mesh_data.update()

build_herbivorous_quadruped()