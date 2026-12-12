import bpy
import bmesh
import math
from mathutils import Vector

def reset_scene():
    """Clears all default objects and resets cursor location."""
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
        bsdf_pink.inputs['Base Color'].default_value = (0.91, 0.64, 0.69, 1.0)
        bsdf_pink.inputs['Roughness'].default_value = 0.68

    # Edge trim material (Dark Charcoal/Black with soft sheen)
    mat_trim = bpy.data.materials.new(name="Dark_Trim")
    bsdf_trim = mat_trim.node_tree.nodes.get("Principled BSDF")
    if bsdf_trim:
        bsdf_trim.inputs['Base Color'].default_value = (0.09, 0.08, 0.11, 1.0)
        bsdf_trim.inputs['Roughness'].default_value = 0.45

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

    # --- 1. TORSO GEOMETRY ---
    n_rings = 16
    n_verts = 24
    y_start, y_end = -0.45, 0.36
    torso_grid = []

    for r in range(n_rings):
        vf = r / (n_rings - 1.0)
        y = y_start + vf * (y_end - y_start)

        # Width profile (tapered waist, flaring at shoulders)
        if vf < 0.65:
            w = 0.36 + 0.015 * math.sin(vf / 0.65 * math.pi)
        else:
            w = 0.375 + (vf - 0.65) / 0.35 * 0.075

        t = 0.016 + 0.004 * math.cos(vf * math.pi)

        ring = []
        for i in range(n_verts):
            angle = i * (2.0 * math.pi / n_verts)
            ca = math.cos(angle)
            sa = math.sin(angle)

            vx = w * ca
            vy = y

            # Shape neckline dip at top rings
            if vf > 0.72 and abs(ca) < 0.58:
                if sa > 0: # Front neck dip
                    dip = (1.0 - abs(ca) / 0.58) * 0.15
                    vy -= dip
                else: # Back neck dip
                    dip = (1.0 - abs(ca) / 0.58) * 0.04
                    vy -= dip

            vz = t * sa
            # Natural soft crown/volume along center body
            vz += 0.012 * (1.0 - (vx / (w + 1e-4))**2)

            # Procedural soft wrinkles on front panel
            if sa > 0:
                fold = 0.004 * math.sin(vx * 16.0 + vy * 10.0) + 0.003 * math.cos(vy * 20.0)
                vz += fold

            v = bm.verts.new((vx, vy, vz))
            ring.append(v)
        torso_grid.append(ring)

    # Torso Quad Faces
    for r in range(n_rings - 1):
        for i in range(n_verts):
            i_next = (i + 1) % n_verts
            v1 = torso_grid[r][i]
            v2 = torso_grid[r][i_next]
            v3 = torso_grid[r+1][i_next]
            v4 = torso_grid[r+1][i]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = 0

    # Shoulder Seams on Top Ring
    top_ring = torso_grid[-1]
    for i in range(3):
        f = bm.faces.new((top_ring[i], top_ring[i+1], top_ring[23-i], top_ring[24-1-i]))
        f.material_index = 0

    for i in range(9, 12):
        f = bm.faces.new((top_ring[i], top_ring[i+1], top_ring[22-i], top_ring[23-i]))
        f.material_index = 0

    # Ordered Vertices for Neckline Hole
    neck_loop_verts = top_ring[3:10] + [top_ring[14]] + top_ring[15:22][::-1]

    # --- 2. SLEEVES GEOMETRY ---
    def build_sleeve(side_sign):
        """Constructs long sleeves extending outward and slightly elevated in Z."""
        n_s_rings = 14
        n_s_verts = 16
        sleeve_grid = []

        for sr in range(n_s_rings):
            st = sr / (n_s_rings - 1.0)

            # Sleeve trajectory: arms extend outwards, curving forward and raised in Z
            cx = side_sign * (0.38 + st * 0.58)
            cy = 0.24 - st * 0.12 + side_sign * 0.01 * math.sin(st * math.pi)
            # Raised arms elevation from body surface
            cz = 0.02 + 0.055 * math.sin(st * math.pi) + st * 0.025

            # Radius tapering to cuff
            r_val = 0.105 - st * 0.025

            ring = []
            for i in range(n_s_verts):
                sa_angle = i * (2.0 * math.pi / n_s_verts)
                cos_a = math.cos(sa_angle)
                sin_a = math.sin(sa_angle)

                # Flattened sleeve tube section
                px = r_val * cos_a * 0.85
                py = r_val * sin_a * 0.85
                pz = r_val * sin_a * 0.40

                # Sleeve fold wrinkles
                if pz > 0:
                    pz += 0.004 * math.sin(st * 28.0 + cos_a * 5.0)

                vx = cx + px * 0.3 + (0.5 * px if side_sign < 0 else -0.5 * px)
                vy = cy + py
                vz = cz + pz

                v = bm.verts.new((vx, vy, vz))
                ring.append(v)
            sleeve_grid.append(ring)

        # Sleeve Quad Faces
        for sr in range(n_s_rings - 1):
            for i in range(n_s_verts):
                i_next = (i + 1) % n_s_verts
                v1 = sleeve_grid[sr][i]
                v2 = sleeve_grid[sr][i_next]
                v3 = sleeve_grid[sr+1][i_next]
                v4 = sleeve_grid[sr+1][i]
                f = bm.faces.new((v1, v2, v3, v4))
                f.material_index = 0

        return sleeve_grid[0], sleeve_grid[-1]

    left_base, left_cuff = build_sleeve(-1.0)
    right_base, right_cuff = build_sleeve(1.0)

    # --- 3. DARK GEOMETRIC TRIM BANDS ---
    def add_trim_band(vert_loop, extrude_vec, width, mat_idx=1, ribs=3):
        """Extrudes border loops to create structured ribbed trim along edges."""
        current_loop = vert_loop
        for r in range(ribs):
            step_factor = (r + 1.0) / ribs
            next_loop = []
            for idx, v in enumerate(vert_loop):
                rib_disp = 0.0025 * (1.0 if r % 2 == 1 else -0.5)
                new_pos = v.co + extrude_vec * (width * step_factor) + Vector((0, 0, rib_disp))
                nv = bm.verts.new(new_pos)
                next_loop.append(nv)

            n_v = len(vert_loop)
            for i in range(n_v - 1):
                f = bm.faces.new((current_loop[i], current_loop[i+1], next_loop[i+1], next_loop[i]))
                f.material_index = mat_idx

            # Close loop if cyclic edge
            if (vert_loop[0].co - vert_loop[-1].co).length < 0.15:
                f = bm.faces.new((current_loop[-1], current_loop[0], next_loop[0], next_loop[-1]))
                f.material_index = mat_idx

            current_loop = next_loop

    # Neckline Collar Trim
    add_trim_band(neck_loop_verts, Vector((0, -0.01, 0.012)), width=0.024, mat_idx=1, ribs=2)

    # Bottom Hem Trim
    add_trim_band(torso_grid[0], Vector((0, -1.0, -0.08)).normalized(), width=0.032, mat_idx=1, ribs=3)

    # Sleeve Cuffs Trim
    add_trim_band(left_cuff, Vector((-1.0, -0.15, 0.04)).normalized(), width=0.038, mat_idx=1, ribs=3)
    add_trim_band(right_cuff, Vector((1.0, -0.15, 0.04)).normalized(), width=0.038, mat_idx=1, ribs=3)

    # --- 4. SEAM WELDING & MODIFIERS ---
    # Weld sleeve-shoulder transition boundaries smoothly
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.038)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    # Subdivision surface modifier for smooth fabric finish
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Smooth shading across all faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    mesh.update()

if __name__ == "__main__":
    generate_garment()
