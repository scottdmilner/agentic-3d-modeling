import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector, Quaternion, Euler
from mathutils.bvhtree import BVHTree

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Create basic materials (untextured diffuse colors)
mat_pad = bpy.data.materials.new(name="CactusPadMat")
mat_pad.use_nodes = True
nodes_pad = mat_pad.node_tree.nodes
bsdf_pad = nodes_pad.get("Principled BSDF")
if bsdf_pad:
    bsdf_pad.inputs["Base Color"].default_value = (0.13, 0.48, 0.11, 1.0)
    bsdf_pad.inputs["Roughness"].default_value = 0.35

mat_spine = bpy.data.materials.new(name="CactusSpineMat")
mat_spine.use_nodes = True
nodes_spine = mat_spine.node_tree.nodes
bsdf_spine = nodes_spine.get("Principled BSDF")
if bsdf_spine:
    bsdf_spine.inputs["Base Color"].default_value = (0.94, 0.92, 0.86, 1.0)
    bsdf_spine.inputs["Roughness"].default_value = 0.25


def add_spine(bm, base_pos, direction, length, r_base, r_tip=0.0005, mat_idx=1, segments=5):
    """Generates a single conical spine geometry positioned and oriented in bmesh."""
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=segments,
        radius1=r_base,
        radius2=r_tip,
        depth=length
    )
    verts = [elem for elem in res["geometry"] if isinstance(elem, bmesh.types.BMVert)]
    faces = [elem for elem in res["geometry"] if isinstance(elem, bmesh.types.BMFace)]

    for f in faces:
        f.material_index = mat_idx

    dir_norm = direction.normalized()
    rot_q = Vector((0, 0, 1)).rotation_difference(dir_norm)
    mat_rot = rot_q.to_matrix().to_4x4()

    mat_trans = Matrix.Translation(base_pos)
    mat_offset = Matrix.Translation((0, 0, length / 2.0))
    mat_final = mat_trans @ mat_rot @ mat_offset

    bmesh.ops.transform(bm, matrix=mat_final, verts=verts)


def add_areole_cushion(bm, pos, normal, radius=0.016, height=0.008, mat_idx=1):
    """Generates a small fuzzy cushion base for spine clusters."""
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=6,
        radius1=radius,
        radius2=radius * 0.7,
        depth=height
    )
    verts = [elem for elem in res["geometry"] if isinstance(elem, bmesh.types.BMVert)]
    faces = [elem for elem in res["geometry"] if isinstance(elem, bmesh.types.BMFace)]

    for f in faces:
        f.material_index = mat_idx

    dir_norm = normal.normalized()
    rot_q = Vector((0, 0, 1)).rotation_difference(dir_norm)
    mat_rot = rot_q.to_matrix().to_4x4()

    mat_trans = Matrix.Translation(pos)
    mat_offset = Matrix.Translation((0, 0, height / 2.0))
    mat_final = mat_trans @ mat_rot @ mat_offset

    bmesh.ops.transform(bm, matrix=mat_final, verts=verts)


def create_full_pad_bmesh(height=1.0, width=0.65, thick=0.16, seed=42):
    """Builds a single prickly pear pad cladode complete with dense white spines and bristles."""
    random.seed(seed)
    bm = bmesh.new()

    # Create base pad sphere and deform into flat oval cladode
    res = bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=20, radius=0.5)
    pad_verts = res["verts"]
    pad_faces = [elem for elem in res["geometry"] if isinstance(elem, bmesh.types.BMFace)]

    for f in pad_faces:
        f.material_index = 0

    # Shape UV sphere into flat elliptical pad with tapered base and rounded apex
    for v in pad_verts:
        zn = v.co.z + 0.5  # 0 to 1 along pad height

        if zn < 0.12:
            w_fac = 0.22 + 0.78 * (zn / 0.12) ** 0.75
        elif zn <= 0.75:
            w_fac = 1.0 - 0.18 * ((zn - 0.52) / 0.38) ** 2
        else:
            rel = (zn - 0.75) / 0.25
            w_fac = math.sqrt(max(0.01, 1.0 - rel**2))

        if zn < 0.1:
            t_fac = 0.35 + 0.65 * (zn / 0.1)
        else:
            t_fac = 1.0 - 0.25 * ((zn - 0.5) / 0.5) ** 2

        v.co.x = v.co.x * 2.0 * (width * 0.5) * w_fac
        v.co.y = v.co.y * 2.0 * (thick * 0.5) * t_fac
        v.co.z = zn * height

        # Subtle organic surface undulation
        undulation = math.sin(v.co.x * 6.0 + seed) * math.cos(v.co.z * 5.0) * 0.005
        v.co.y += undulation

    bmesh.ops.recalc_face_normals(bm, faces=pad_faces)

    # Build BVH tree to snap areoles exactly onto the curved pad surface
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)

    areoles = []
    rows = 6
    cols = 3

    # Surface faces (Front +Y and Back -Y)
    for side in [1.0, -1.0]:
        for r in range(rows):
            zn = 0.18 + (r / max(1, rows - 1)) * 0.70
            stagger = 0.5 if (r % 2 == 1) else 0.0
            cols_r = cols if (r % 2 == 0) else cols - 1

            for c in range(cols_r):
                cn = ((c + stagger + 0.5) / cols - 0.5) * 1.3
                x_test = cn * (width * 0.4)
                z_test = zn * height
                y_test = side * thick * 1.2

                loc, norm, idx, dist = bvh.find_nearest(Vector((x_test, y_test, z_test)))
                if loc is not None and norm is not None:
                    if norm.dot(Vector((0, side, 0))) > 0.15:
                        areoles.append((loc, norm))

    # Margin / Rim Areoles around pad edge
    rim_count = 10
    for i in range(rim_count):
        ang = math.pi * 0.12 + (i / max(1, rim_count - 1)) * (math.pi * 0.76)
        z_test = height * (0.12 + 0.82 * math.sin(ang))
        x_norm = math.cos(ang)

        for side_sign in [-1, 1]:
            x_test = side_sign * (width * 0.5) * abs(x_norm)
            y_test = 0.0
            loc, norm, idx, dist = bvh.find_nearest(Vector((x_test, y_test, z_test)))
            if loc is not None and norm is not None:
                areoles.append((loc, norm))

    # Populate each areole with cushions, central spines, and glochids/bristles
    spine_scale = height / 1.0

    for loc, norm in areoles:
        add_areole_cushion(
            bm, loc, norm,
            radius=0.015 * spine_scale,
            height=0.008 * spine_scale,
            mat_idx=1
        )

        # 1-3 prominent central spines
        num_main = random.randint(1, 3)
        for _ in range(num_main):
            main_len = random.uniform(0.12, 0.22) * spine_scale
            main_r = random.uniform(0.005, 0.008) * spine_scale

            tilt_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).cross(norm)
            if tilt_axis.length > 0.001:
                tilt_axis.normalize()
                angle = math.radians(random.uniform(3, 22))
                spine_dir = Quaternion(tilt_axis, angle) @ norm
            else:
                spine_dir = norm

            add_spine(
                bm, loc + norm * 0.004, spine_dir,
                length=main_len, r_base=main_r, r_tip=0.0006 * spine_scale,
                mat_idx=1
            )

        # 6-10 short radiating glochids/bristles
        num_glochids = random.randint(6, 10)
        for g in range(num_glochids):
            g_len = random.uniform(0.035, 0.07) * spine_scale
            g_r = random.uniform(0.0025, 0.004) * spine_scale

            base_angle = (g / num_glochids) * math.tau + random.uniform(-0.2, 0.2)
            v_dummy = Vector((1, 0, 0)) if abs(norm.x) < 0.8 else Vector((0, 1, 0))
            tangent1 = norm.cross(v_dummy).normalized()
            tangent2 = norm.cross(tangent1).normalized()

            radial_dir = tangent1 * math.cos(base_angle) + tangent2 * math.sin(base_angle)
            tilt_angle = math.radians(random.uniform(45, 75))
            g_dir = (norm * math.cos(tilt_angle) + radial_dir * math.sin(tilt_angle)).normalized()

            add_spine(
                bm, loc + norm * 0.002, g_dir,
                length=g_len, r_base=g_r, r_tip=0.0004 * spine_scale,
                mat_idx=1, segments=4
            )

    return bm


# Define hierarchical layout of stacked cladode pads tapering toward the top
pad_specs = [
    # id, parent_id, attach_local, height, width, thick, rot_deg (X,Y,Z), seed
    (0, None, Vector((0.0, 0.0, 0.0)), 1.15, 0.75, 0.22, (1.0, -2.0, 3.0), 101),
    (1, 0, Vector((0.02, 0.0, 1.08)), 1.02, 0.68, 0.20, (3.0, 4.0, 8.0), 102),
    (2, 1, Vector((-0.01, 0.01, 0.95)), 0.90, 0.60, 0.18, (-3.0, -4.0, -7.0), 103),
    (3, 2, Vector((0.01, -0.01, 0.84)), 0.78, 0.52, 0.16, (2.0, 3.0, 10.0), 104),
    (4, 3, Vector((0.0, 0.0, 0.73)), 0.65, 0.44, 0.14, (-2.0, -2.0, -5.0), 105),
    (5, 4, Vector((0.0, 0.0, 0.61)), 0.52, 0.36, 0.12, (1.0, 2.0, 4.0), 106),
    # Side branch pads
    (6, 1, Vector((0.27, 0.01, 0.78)), 0.75, 0.50, 0.16, (6.0, 27.0, -14.0), 107),
    (7, 6, Vector((0.01, 0.0, 0.70)), 0.58, 0.40, 0.13, (-4.0, 12.0, 8.0), 108),
    (8, 2, Vector((-0.23, -0.01, 0.72)), 0.68, 0.46, 0.15, (-5.0, -24.0, 11.0), 109),
    (9, 8, Vector((0.0, 0.0, 0.63)), 0.50, 0.35, 0.12, (3.0, -10.0, -6.0), 110),
    (10, 3, Vector((0.19, 0.01, 0.62)), 0.52, 0.36, 0.12, (4.0, 21.0, -10.0), 111),
]

master_bm = bmesh.new()
world_matrices = {}

for pad_id, parent_id, attach_local, h, w, th, rot_deg, seed in pad_specs:
    rot_euler = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), 'XYZ')

    if parent_id is None:
        mat = Matrix.Translation(attach_local) @ rot_euler.to_matrix().to_4x4()
    else:
        W_parent = world_matrices[parent_id]
        P_world_pos = W_parent @ attach_local
        R_parent = W_parent.to_quaternion().to_matrix().to_4x4()
        R_child_rel = rot_euler.to_matrix().to_4x4()
        mat = Matrix.Translation(P_world_pos) @ (R_parent @ R_child_rel)

    world_matrices[pad_id] = mat

    # Generate individual pad bmesh
    bm_pad = create_full_pad_bmesh(height=h, width=w, thick=th, seed=seed)
    
    # Transform pad to world hierarchy position
    bmesh.ops.transform(bm_pad, matrix=mat, verts=bm_pad.verts)

    # Merge into master bmesh
    temp_mesh = bpy.data.meshes.new("temp")
    bm_pad.to_mesh(temp_mesh)
    bm_pad.free()
    master_bm.from_mesh(temp_mesh)
    bpy.data.meshes.remove(temp_mesh)

# Enable smooth shading across all faces
for f in master_bm.faces:
    f.smooth = True

# Create final combined object
cactus_mesh = bpy.data.meshes.new("PricklyPearCactusMesh")
master_bm.to_mesh(cactus_mesh)
master_bm.free()

cactus_obj = bpy.data.objects.new("PricklyPearCactus", cactus_mesh)
bpy.context.collection.objects.link(cactus_obj)

# Assign materials (Pad green, Spine white)
cactus_mesh.materials.append(mat_pad)
cactus_mesh.materials.append(mat_spine)
cactus_obj.select_set(True)
bpy.context.view_layer.objects.active = cactus_obj
