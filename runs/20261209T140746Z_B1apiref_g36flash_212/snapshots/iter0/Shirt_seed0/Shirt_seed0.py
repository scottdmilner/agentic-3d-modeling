import bpy
import bmesh
import math
from mathutils import Vector

def reset_scene():
    """Clears scene geometry, materials, and resets cursor position."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_materials():
    """Creates Blush Pink fabric material and Dark Trim material."""
    # Main garment fabric (Blush Pink)
    mat_pink = bpy.data.materials.new(name="BlushPink_Fabric")
    bsdf_pink = mat_pink.node_tree.nodes.get("Principled BSDF")
    if bsdf_pink:
        bsdf_pink.inputs['Base Color'].default_value = (0.91, 0.65, 0.70, 1.0)
        bsdf_pink.inputs['Roughness'].default_value = 0.65

    # Edge trim material (Dark Charcoal/Black)
    mat_trim = bpy.data.materials.new(name="Dark_Trim")
    bsdf_trim = mat_trim.node_tree.nodes.get("Principled BSDF")
    if bsdf_trim:
        bsdf_trim.inputs['Base Color'].default_value = (0.10, 0.09, 0.12, 1.0)
        bsdf_trim.inputs['Roughness'].default_value = 0.40

    return mat_pink, mat_trim

def generate_garment():
    reset_scene()
    mat_pink, mat_trim = create_materials()

    mesh = bpy.data.meshes.new("GarmentMesh")
    obj = bpy.data.objects.new("LaidFlatGarment", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    obj.data.materials.append(mat_pink) # Index 0: Main Fabric
    obj.data.materials.append(mat_trim) # Index 1: Dark Trim

    bm = bmesh.new()

    # --- 1. TORSO BODY PANEL ---
    nx, ny = 18, 24
    vert_grid = [[None for _ in range(nx)] for _ in range(ny)]

    for iy in range(ny):
        v = iy / (ny - 1.0)
        y = -0.45 + v * 0.83

        # Silhouette width profile
        if v < 0.35:
            w = 0.32 + 0.02 * math.sin(v / 0.35 * math.pi * 0.5)
        elif v < 0.75:
            w = 0.32 + 0.06 * ((v - 0.35) / 0.40)
        else:
            w = 0.38 + 0.03 * math.sin((v - 0.75) / 0.25 * math.pi)

        for ix in range(nx):
            u = ix / (nx - 1.0)
            x_norm = (u - 0.5) * 2.0
            x = x_norm * w

            # Shoulder slope drop
            y_curr = y
            if v > 0.80:
                y_curr -= 0.04 * ((v - 0.80) / 0.20) * (abs(x_norm) ** 1.5)

            # Neckline cutout mask
            c_dist = ((x / 0.13) ** 2) + (((y_curr - 0.32) / 0.09) ** 2)
            if c_dist < 1.0 and y_curr > 0.25:
                continue

            # Soft body curvature & realistic fabric ripples
            z = 0.016 * (1.0 - x_norm ** 2) * (1.0 - ((v - 0.5) * 1.4) ** 2)
            z = max(0.002, z)
            z += 0.0035 * math.sin(x * 16.0 + y_curr * 10.0) + 0.0025 * math.cos(y_curr * 22.0 + x * 6.0)

            vert_grid[iy][ix] = bm.verts.new((x, y_curr, z))

    # Construct Torso Quads
    torso_faces = []
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            v1 = vert_grid[iy][ix]
            v2 = vert_grid[iy][ix + 1]
            v3 = vert_grid[iy + 1][ix + 1]
            v4 = vert_grid[iy + 1][ix]

            if v1 and v2 and v3 and v4:
                f = bm.faces.new((v1, v2, v3, v4))
                f.material_index = 0
                torso_faces.append(f)

    # Solidify Torso to give fabric thickness
    bmesh.ops.solidify(bm, geom=torso_faces, thickness=0.012)

    # Assign Dark Trim to Bottom Hem faces
    for f in bm.faces:
        if f.calc_center_median().y < -0.42:
            f.material_index = 1

    # --- 2. COLLAR DARK TRIM BAND ---
    n_collar = 28
    r_in_x, r_in_y = 0.115, 0.085
    r_out_x, r_out_y = 0.145, 0.115
    c_center_y = 0.32

    collar_in, collar_out = [], []
    for i in range(n_collar):
        angle = i * (2.0 * math.pi / n_collar)
        ca, sa = math.cos(angle), math.sin(angle)

        v_in = bm.verts.new((r_in_x * ca, c_center_y + r_in_y * sa, 0.018 + 0.003 * sa))
        v_out = bm.verts.new((r_out_x * ca, c_center_y + r_out_y * sa, 0.006 + 0.002 * sa))
        collar_in.append(v_in)
        collar_out.append(v_out)

    for i in range(n_collar):
        i_next = (i + 1) % n_collar
        f = bm.faces.new((collar_in[i], collar_in[i_next], collar_out[i_next], collar_out[i]))
        f.material_index = 1

    # --- 3. SLEEVES GEOMETRY (RAISED FROM BODY) ---
    def build_sleeve(side_sign):
        n_s_rings = 14
        n_s_verts = 12
        sleeve_grid = []

        for sr in range(n_s_rings):
            st = sr / (n_s_rings - 1.0)

            # Sleeve trajectory extending outwards and elevated higher in Z
            cx = side_sign * (0.36 + st * 0.48)
            cy = 0.28 - st * 0.14 + side_sign * 0.01 * math.sin(st * math.pi)
            # Arm elevation profile above body surface
            cz = 0.025 + 0.050 * math.sin(st * math.pi) + st * 0.018

            rx = 0.095 - st * 0.025
            ry = 0.085 - st * 0.020
            rz = 0.035 - st * 0.010

            ring = []
            for i in range(n_s_verts):
                angle = i * (2.0 * math.pi / n_s_verts)
                ca, sa = math.cos(angle), math.sin(angle)

                dx = rx * ca * 0.45
                dy = ry * sa * 0.85
                dz = rz * sa * 0.50

                if sa > 0:
                    dz += 0.0035 * math.sin(st * 18.0 + angle * 2.0)

                v = bm.verts.new((cx + dx, cy + dy, cz + dz))
                ring.append(v)
            sleeve_grid.append(ring)

        # Sleeve Quad Faces & Dark Cuff Trim
        for sr in range(n_s_rings - 1):
            is_cuff = (sr >= n_s_rings - 3)
            for i in range(n_s_verts):
                i_next = (i + 1) % n_s_verts
                v1 = sleeve_grid[sr][i]
                v2 = sleeve_grid[sr][i_next]
                v3 = sleeve_grid[sr + 1][i_next]
                v4 = sleeve_grid[sr + 1][i]
                f = bm.faces.new((v1, v2, v3, v4))
                f.material_index = 1 if is_cuff else 0

    build_sleeve(-1.0) # Left Sleeve
    build_sleeve(1.0)  # Right Sleeve

    # --- 4. CLEANUP & MODIFIERS ---
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Subdivision surface modifier for smooth cloth curvature
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Smooth shading across all faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    mesh.update()

if __name__ == "__main__":
    generate_garment()
