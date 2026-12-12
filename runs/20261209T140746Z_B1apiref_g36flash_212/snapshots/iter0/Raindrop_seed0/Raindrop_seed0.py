import math
import bmesh
import bpy


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)

    bpy.context.scene.cursor.location = (0, 0, 0)


def create_raindrop():
    clear_scene()

    segments = 64
    rings = 36

    bm = bmesh.new()

    height = 1.35
    max_radius = 1.15

    profile = []
    profile.append((0.0, height))

    for i in range(1, rings):
        v = i / rings
        z = height * math.cos(v * math.pi * 0.5)
        r = max_radius * math.sin(v * math.pi * 0.5) ** 0.82

        if v > 0.88:
            t_edge = (v - 0.88) / 0.12
            r *= 1.0 - 0.03 * math.sin(t_edge * math.pi)

        profile.append((r, z))

    profile.append((max_radius, 0.0))

    vert_rings = []
    apex_vert = bm.verts.new((0.0, 0.0, height))

    for r, z in profile[1:]:
        ring_verts = []
        for s in range(segments):
            angle = (2.0 * math.pi * s) / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        vert_rings.append(ring_verts)

    first_ring = vert_rings[0]
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((apex_vert, first_ring[s], first_ring[s_next]))

    for r_idx in range(len(vert_rings) - 1):
        r1 = vert_rings[r_idx]
        r2 = vert_rings[r_idx + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = r1[s]
            v2 = r1[s_next]
            v3 = r2[s_next]
            v4 = r2[s]
            bm.faces.new((v4, v3, v2, v1))

    base_rim = vert_rings[-1]
    base_center_vert = bm.verts.new((0.0, 0.0, 0.0))

    concentric_count = 5
    base_rings = []
    for c in range(1, concentric_count):
        factor = 1.0 - (c / concentric_count)
        c_ring = []
        for s in range(segments):
            angle = (2.0 * math.pi * s) / segments
            x = max_radius * factor * math.cos(angle)
            y = max_radius * factor * math.sin(angle)
            v = bm.verts.new((x, y, 0.0))
            c_ring.append(v)
        base_rings.append(c_ring)

    prev_ring = base_rim
    for c_ring in base_rings:
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = prev_ring[s]
            v2 = prev_ring[s_next]
            v3 = c_ring[s_next]
            v4 = c_ring[s]
            bm.faces.new((v1, v2, v3, v4))
        prev_ring = c_ring

    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((prev_ring[s], prev_ring[s_next], base_center_vert))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("RaindropMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Raindrop", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 3

    mesh.update()


create_raindrop()