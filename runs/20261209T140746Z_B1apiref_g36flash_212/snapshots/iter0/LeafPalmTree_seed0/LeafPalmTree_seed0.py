import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clean scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

bpy.context.scene.cursor.location = (0, 0, 0)


def get_rachis_point(t, total_length=2.8):
    """Parametric path for the arching central rachis stem."""
    y = t * total_length
    # Arching curve: rises smoothly initially, then arches downward toward tip
    z = 0.58 * math.sin(math.pi * t * 0.72) - 0.42 * (t**2)
    # Subtle organic lateral curve
    x = 0.02 * math.sin(math.pi * t)
    return Vector((x, y, z))


def get_rachis_frame(t, total_length=2.8):
    """Calculates local coordinate frame (tangent, right, up) along rachis path."""
    eps = 0.001
    t0 = max(0.0, t - eps)
    t1 = min(1.0, t + eps)
    p0 = get_rachis_point(t0, total_length)
    p1 = get_rachis_point(t1, total_length)

    tangent = (p1 - p0).normalized()

    ref_up = Vector((0, 0, 1))
    right = tangent.cross(ref_up)
    if right.length < 1e-4:
        right = Vector((1, 0, 0))
    else:
        right.normalize()

    up = right.cross(tangent).normalized()
    return tangent, right, up


def get_rachis_radius(t):
    """Calculates stem cross-section radius tapering from base to tip."""
    base_r = 0.026
    if t < 0.06:
        # Flared petiole stalk base
        flare = (1.0 - t / 0.06) ** 2
        return base_r * (1.0 + 0.65 * flare)
    else:
        tn = (t - 0.06) / 0.94
        r = base_r * ((1.0 - 0.88 * tn) ** 0.75)
        return max(r, 0.0025)


# Build BMesh for the Palm Frond
bm = bmesh.new()

# -------------------------------------------------------------------------
# 1. GENERATE RACHIS (CENTRAL STEM)
# -------------------------------------------------------------------------
rachis_slices = 95
rachis_ring_verts = []

for i in range(rachis_slices + 1):
    t = i / rachis_slices
    pos = get_rachis_point(t)
    tangent, right, up = get_rachis_frame(t)
    r = get_rachis_radius(t)

    ring = []
    num_pts = 8
    for k in range(num_pts):
        angle = k * (2.0 * math.pi / num_pts)
        ca = math.cos(angle)
        sa = math.sin(angle)

        # Profile shape: slightly flattened with channel on top side where leaflets attach
        r_mod = r
        if sa > 0:
            r_mod *= 0.85

        offset = right * (ca * r_mod * 1.08) + up * (sa * r_mod)
        v = bm.verts.new(pos + offset)
        ring.append(v)
    rachis_ring_verts.append(ring)

# Connect rachis rings into faces
for i in range(rachis_slices):
    r1 = rachis_ring_verts[i]
    r2 = rachis_ring_verts[i + 1]
    for k in range(8):
        k_next = (k + 1) % 8
        f = bm.faces.new([r1[k], r1[k_next], r2[k_next], r2[k]])
        f.material_index = 0
        f.smooth = True

# Cap base of petiole (dark stalk bottom)
base_cap = bm.faces.new(reversed(rachis_ring_verts[0]))
base_cap.material_index = 0
base_cap.smooth = True

# Cap tip of rachis
tip_cap = bm.faces.new(rachis_ring_verts[-1])
tip_cap.material_index = 0
tip_cap.smooth = True

# -------------------------------------------------------------------------
# 2. GENERATE PINNATE LEAFLETS ALONG BOTH SIDES
# -------------------------------------------------------------------------
num_leaflets_per_side = 58
rng = random.Random(101)  # Fixed seed for reproducible realistic detail

for side in [-1, 1]:  # -1 = Left side, +1 = Right side
    for i in range(num_leaflets_per_side):
        # Interleave left and right leaflet attachments slightly
        if side == 1:
            u = 0.14 + 0.83 * ((i + 0.4) / num_leaflets_per_side)
        else:
            u = 0.14 + 0.83 * (i / num_leaflets_per_side)

        u = min(u, 0.985)

        u_norm = (u - 0.14) / 0.84
        u_norm = max(0.0, min(1.0, u_norm))

        # Leaflet length envelope: short at base, maximum in middle, tapering at tip
        length_env = (math.sin(math.pi * (u_norm**0.75))) ** 0.85
        leaflet_len = 0.74 * length_env + 0.05
        leaflet_len *= rng.uniform(0.96, 1.04)

        # Leaflet max width envelope
        leaflet_w = (0.022 * length_env + 0.004) * rng.uniform(0.95, 1.05)

        # Base attachment point on rachis side
        rachis_p = get_rachis_point(u)
        tangent, right, up = get_rachis_frame(u)
        r_rachis = get_rachis_radius(u)
        attach_p = rachis_p + right * (side * r_rachis * 0.88)

        # Angular orientation of leaflet
        fwd_angle = math.radians(50.0 - 32.0 * (u_norm**1.1))
        up_angle = math.radians(26.0 - 16.0 * u_norm)

        dir_out = right * side
        rot_angle = side * fwd_angle
        rot_fwd = Matrix.Rotation(rot_angle, 4, up)
        dir_leaflet = (rot_fwd @ dir_out).normalized()

        cross_ax = dir_leaflet.cross(up).normalized()
        rot_up = Matrix.Rotation(up_angle, 4, cross_ax)
        dir_leaflet = (rot_up @ dir_leaflet).normalized()

        # Build V-channeled leaflet mesh strip along its length
        K = 10
        prev_v_center = None
        prev_v_left = None
        prev_v_right = None

        leaflet_norm = dir_leaflet.cross(cross_ax).normalized()
        leaflet_side_vec = dir_leaflet.cross(leaflet_norm).normalized()

        for k in range(K + 1):
            f = k / K

            # Downward gravity droop and slight outward arching curve
            droop = -0.15 * leaflet_len * (f**2.1)
            curve_out = 0.035 * leaflet_len * (f**1.4) * side

            pt_center = (
                attach_p
                + dir_leaflet * (f * leaflet_len)
                + Vector((0, 0, droop))
                + right * curve_out
            )

            if k == K:
                # Pointed tip vertex
                v_tip = bm.verts.new(pt_center)
                f1 = bm.faces.new([prev_v_left, prev_v_center, v_tip])
                f2 = bm.faces.new([prev_v_center, prev_v_right, v_tip])
                f1.material_index = 1
                f2.material_index = 1
                f1.smooth = True
                f2.smooth = True
            else:
                # Tapered width profile along leaflet length
                if f < 0.08:
                    w_factor = math.sqrt(f / 0.08)
                else:
                    w_factor = (1.0 - f) ** 0.65

                w = leaflet_w * w_factor
                crease_h = w * 0.38  # V-fold depth for leaflet structure

                pt_left = (
                    pt_center
                    - leaflet_side_vec * (w * 0.5)
                    + leaflet_norm * crease_h
                )
                pt_right = (
                    pt_center
                    + leaflet_side_vec * (w * 0.5)
                    + leaflet_norm * crease_h
                )

                v_center = bm.verts.new(pt_center)
                v_left = bm.verts.new(pt_left)
                v_right = bm.verts.new(pt_right)

                if k > 0:
                    f1 = bm.faces.new(
                        [prev_v_left, prev_v_center, v_center, v_left]
                    )
                    f2 = bm.faces.new(
                        [prev_v_center, prev_v_right, v_right, v_center]
                    )
                    f1.material_index = 1
                    f2.material_index = 1
                    f1.smooth = True
                    f2.smooth = True

                prev_v_center = v_center
                prev_v_left = v_left
                prev_v_right = v_right

# Recalculate face normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Transfer BMesh to Mesh Object
mesh = bpy.data.meshes.new("PalmFrondMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("PinnatePalmFrond", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# -------------------------------------------------------------------------
# 3. CREATE PROCEDURAL MATERIALS & APPLY MODIFIERS
# -------------------------------------------------------------------------
mat_stalk = bpy.data.materials.new(name="DarkPetioleStalkMaterial")
nodes_s = mat_stalk.node_tree.nodes
bsdf_s = nodes_s.get("Principled BSDF")
if bsdf_s:
    bsdf_s.inputs["Base Color"].default_value = (0.045, 0.075, 0.025, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.45

mat_leaf = bpy.data.materials.new(name="PalmLeafletMaterial")
nodes_l = mat_leaf.node_tree.nodes
bsdf_l = nodes_l.get("Principled BSDF")
if bsdf_l:
    bsdf_l.inputs["Base Color"].default_value = (0.065, 0.23, 0.04, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.32

obj.data.materials.append(mat_stalk)  # Slot 0: Dark Stalk Rachis
obj.data.materials.append(mat_leaf)  # Slot 1: Green Leaflets

# Add Subdivision Surface modifier for smooth organic curvature
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# Apply subsurf modifier cleanly
bpy.ops.object.modifier_apply(modifier=subsurf.name)

# Enable smooth shading across all faces
bpy.ops.object.shade_smooth()
