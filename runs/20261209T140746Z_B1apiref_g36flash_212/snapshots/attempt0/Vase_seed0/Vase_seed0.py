import math
import bmesh
import bpy


def clear_scene():
    """Clear default scene objects and reset origin/cursor."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)

    bpy.context.scene.cursor.location = (0, 0, 0)


def generate_vase_ring_vertices(u_segments=120):
    """Generate layered concentric 3D vertex coordinates defining the vase structure."""
    rings = []

    def add_ring(z, r_base, a_flute=0.0, a_scallop=0.0, a_bead=0.0):
        ring = []
        for j in range(u_segments):
            theta = 2.0 * math.pi * j / u_segments

            # 20 Flutes with crisp ridges and rounded valleys
            n_flutes = 20
            flute_shape = math.cos(n_flutes * theta) - 0.22 * math.cos(
                2 * n_flutes * theta
            )
            dr_flute = a_flute * flute_shape

            # 12 Base scallops
            n_scallops = 12
            scallop_shape = math.cos(n_scallops * theta)
            dr_scallop = a_scallop * scallop_shape

            # Ornamental beaded ring detail
            bead_shape = math.sin(36 * theta) + 0.5 * math.sin(72 * theta)
            dr_bead = a_bead * bead_shape

            r = max(0.01, r_base + dr_flute + dr_scallop + dr_bead)
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            ring.append((x, y, z))
        rings.append(ring)

    # 1. Scalloped Base Foot (Z: 0.00 to 0.18)
    v_foot = 12
    for i in range(v_foot + 1):
        t = i / v_foot
        z = 0.18 * t
        r_base = 0.42 + 0.08 * ((1.0 - t) ** 1.5)
        a_scallop = 0.038 * ((1.0 - t) ** 1.3)
        add_ring(z, r_base, a_scallop=a_scallop)

    # 2. Foot tuck transition (Z: 0.18 to 0.20)
    add_ring(0.19, 0.385, a_scallop=0.005)
    add_ring(0.20, 0.38)

    # 3. Rough Ornamental Ring (Z: 0.20 to 0.30)
    v_ring = 12
    for i in range(1, v_ring + 1):
        t = i / v_ring
        z = 0.20 + 0.10 * t
        bulge = math.sin(math.pi * t)
        r_base = 0.38 + 0.045 * bulge
        a_bead = 0.016 * bulge
        add_ring(z, r_base, a_bead=a_bead)

    # 4. Body transition (Z: 0.30 to 0.35)
    add_ring(0.32, 0.395)
    add_ring(0.35, 0.42, a_flute=0.01)

    # 5. Main Wide Bulbous Body (Z: 0.35 to 2.15)
    v_body = 72
    for i in range(1, v_body + 1):
        t = i / v_body
        z = 0.35 + (2.15 - 0.35) * t
        r_base = 0.42 + 0.44 * math.sin(math.pi * (t**0.75))
        a_flute = 0.068 * ((math.sin(math.pi * t)) ** 1.2)
        add_ring(z, r_base, a_flute=a_flute)

    # 6. Narrow Neck (Z: 2.15 to 2.40)
    v_neck = 14
    for i in range(1, v_neck + 1):
        t = i / v_neck
        z = 2.15 + 0.25 * t
        r_base = 0.36 - 0.02 * math.sin(math.pi * t)
        a_flute = 0.012 * (1.0 - t)
        add_ring(z, r_base, a_flute=a_flute)

    # 7. Flared Top Rim (Z: 2.40 to 2.65)
    v_rim = 16
    for i in range(1, v_rim + 1):
        t = i / v_rim
        z = 2.40 + 0.25 * t
        r_base = 0.35 + 0.22 * (t**1.85)
        add_ring(z, r_base)

    # 8. Rim Lip Rollover (Curving outward to inward)
    v_lip = 6
    r_outer_top = 0.57
    r_inner_top = 0.525
    z_top = 2.65
    for i in range(1, v_lip + 1):
        t = i / v_lip
        angle = math.pi * t
        z = z_top + 0.028 * math.sin(angle)
        r_base = r_outer_top - (r_outer_top - r_inner_top) * (
            0.5 * (1.0 - math.cos(angle))
        )
        add_ring(z, r_base)

    # 9. Hollow Inner Wall (Downward to inner floor)
    v_inner = 54
    for i in range(1, v_inner + 1):
        t = i / v_inner
        z = 2.64 - (2.64 - 0.22) * t
        if z > 2.40:
            r_out = 0.35 + 0.22 * (((z - 2.40) / 0.25) ** 1.85)
        elif z > 2.15:
            r_out = 0.36
        elif z > 0.35:
            t_b = (z - 0.35) / 1.80
            r_out = 0.42 + 0.44 * math.sin(math.pi * (t_b**0.75))
        else:
            r_out = 0.38
        r_inner = max(0.08, r_out - 0.038)
        add_ring(z, r_inner)

    return rings


def build_vase_mesh():
    clear_scene()

    bm = bmesh.new()
    rings = generate_vase_ring_vertices(u_segments=120)

    # Instantiate vertices layer by layer
    bm_rings = []
    for ring in rings:
        bm_ring = [bm.verts.new(pos) for pos in ring]
        bm_rings.append(bm_ring)

    u_segments = len(rings[0])

    # Connect ring layers into quad faces
    for i in range(len(bm_rings) - 1):
        r1 = bm_rings[i]
        r2 = bm_rings[i + 1]
        for j in range(u_segments):
            j_next = (j + 1) % u_segments
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    # Bottom outer base disk cap
    v_bottom_center = bm.verts.new((0, 0, 0))
    r_bottom = bm_rings[0]
    for j in range(u_segments):
        j_next = (j + 1) % u_segments
        bm.faces.new((v_bottom_center, r_bottom[j_next], r_bottom[j]))

    # Inner bottom floor disk cap
    v_inner_center = bm.verts.new((0, 0, 0.22))
    r_inner_floor = bm_rings[-1]
    for j in range(u_segments):
        j_next = (j + 1) % u_segments
        bm.faces.new((v_inner_center, r_inner_floor[j], r_inner_floor[j_next]))

    # Enable smooth shading for all faces
    for f in bm.faces:
        f.smooth = True

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # Transfer to Blender Mesh data
    mesh = bpy.data.meshes.new("DecorativeVaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    vase_obj = bpy.data.objects.new("DecorativeVase", mesh)
    bpy.context.collection.objects.link(vase_obj)

    bpy.context.view_layer.objects.active = vase_obj
    vase_obj.select_set(True)

    # Add Subdivision Surface modifier for smooth flutes and rim curves
    subsurf = vase_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Smooth shading context update
    mesh.update()


build_vase_mesh()
