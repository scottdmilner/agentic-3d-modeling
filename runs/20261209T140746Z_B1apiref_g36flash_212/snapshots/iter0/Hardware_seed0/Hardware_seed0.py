import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    """Clear default scene objects and reset cursor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def build_revolved_object(name, profile, segments=64):
    """Revolves a 2D profile list of (y, radius) around the Y-axis."""
    bm = bmesh.new()
    rings = []

    for y, r in profile:
        ring = []
        if r <= 1e-6:
            v = bm.verts.new((0.0, y, 0.0))
            rings.append([v])
        else:
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                x = r * math.cos(angle)
                z = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            rings.append(ring)

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]

        if len(r1) == 1 and len(r2) > 1:
            v0 = r1[0]
            for j in range(len(r2)):
                bm.faces.new((v0, r2[(j + 1) % len(r2)], r2[j]))
        elif len(r1) > 1 and len(r2) == 1:
            v0 = r2[0]
            for j in range(len(r1)):
                bm.faces.new((v0, r1[j], r1[(j + 1) % len(r1)]))
        elif len(r1) > 1 and len(r2) > 1:
            for j in range(segments):
                j_next = (j + 1) % segments
                bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_rod_object(name, start_pt, end_pt, radius=0.0075, segments=32):
    """Builds a detailed cylindrical hardware rod with flared end-stopper and mounting collar."""
    bm = bmesh.new()

    v_dir = end_pt - start_pt
    length = v_dir.length
    d = v_dir.normalized()

    # Find perpendicular vectors for local frame
    up = Vector((0, 0, 1))
    if abs(d.dot(up)) > 0.95:
        up = Vector((1, 0, 0))
    u = d.cross(up).normalized()
    w = d.cross(u).normalized()

    # Profile along length: (distance_along_axis, radius)
    profile = [
        (0.000, radius * 1.30),
        (0.004, radius * 1.30),
        (0.008, radius),
        (length - 0.008, radius),
        (length - 0.005, radius * 1.40),
        (length - 0.002, radius * 1.40),
        (length - 0.000, radius * 1.10),
        (length - 0.000, 0.0),
    ]

    rings = []
    for dist, r in profile:
        center = start_pt + d * dist
        ring = []
        if r <= 1e-6:
            v = bm.verts.new(center)
            rings.append([v])
        else:
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                pos = center + r * (math.cos(angle) * u + math.sin(angle) * w)
                v = bm.verts.new(pos)
                ring.append(v)
            rings.append(ring)

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]

        if len(r1) == 1 and len(r2) > 1:
            v0 = r1[0]
            for j in range(len(r2)):
                bm.faces.new((v0, r2[(j + 1) % len(r2)], r2[j]))
        elif len(r1) > 1 and len(r2) == 1:
            v0 = r2[0]
            for j in range(len(r1)):
                bm.faces.new((v0, r1[j], r1[(j + 1) % len(r1)]))
        elif len(r1) > 1 and len(r2) > 1:
            for j in range(segments):
                j_next = (j + 1) % segments
                bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_joint_hub(name, center, radius=0.0165, segments=32, rings_count=16):
    """Builds a smooth spherical joint hub connecting the stem to the arms."""
    bm = bmesh.new()
    sphere_rings = []

    for i in range(rings_count + 1):
        phi = math.pi * i / rings_count
        y_off = radius * math.cos(phi)
        r_ring = radius * math.sin(phi)

        ring = []
        if r_ring <= 1e-6:
            v = bm.verts.new(center + Vector((0, y_off, 0)))
            sphere_rings.append([v])
        else:
            for j in range(segments):
                theta = 2.0 * math.pi * j / segments
                x = r_ring * math.cos(theta)
                z = r_ring * math.sin(theta)
                v = bm.verts.new(center + Vector((x, y_off, z)))
                ring.append(v)
            sphere_rings.append(ring)

    for i in range(len(sphere_rings) - 1):
        r1 = sphere_rings[i]
        r2 = sphere_rings[i + 1]

        if len(r1) == 1 and len(r2) > 1:
            v0 = r1[0]
            for j in range(len(r2)):
                bm.faces.new((v0, r2[(j + 1) % len(r2)], r2[j]))
        elif len(r1) > 1 and len(r2) == 1:
            v0 = r2[0]
            for j in range(len(r1)):
                bm.faces.new((v0, r1[j], r1[(j + 1) % len(r1)]))
        elif len(r1) > 1 and len(r2) > 1:
            for j in range(segments):
                j_next = (j + 1) % segments
                bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_set_screw(name, position, radius=0.0025):
    """Builds a small set screw recessed into the bottom of the wall rosette."""
    bm = bmesh.new()
    segments = 12

    v_bottom = bm.verts.new(position)
    ring_head = []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        v = bm.verts.new(
            position + Vector((radius * math.cos(a), 0, radius * math.sin(a)))
        )
        ring_head.append(v)

    for j in range(segments):
        bm.faces.new((v_bottom, ring_head[(j + 1) % segments], ring_head[j]))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_hardware_fixture():
    clear_scene()

    # Rosette profile (Y = distance from wall, R = radius)
    rosette_profile = [
        (0.000, 0.000),   # Back center (flush to wall)
        (0.000, 0.038),   # Back flush edge
        (0.002, 0.038),   # Outer flange lip
        (0.005, 0.036),   # Outer chamfer
        (0.008, 0.036),   # Side ring
        (0.009, 0.033),   # Decorative recessed groove start
        (0.012, 0.033),   # Decorative recessed groove floor
        (0.013, 0.035),   # Front ring step
        (0.015, 0.035),   # Front ring face
        (0.018, 0.018),   # Inset bevel to central stem
        (0.022, 0.014),   # Stem base curve
        (0.045, 0.0135),  # Stem shaft
        (0.048, 0.016),   # Stem socket collar
    ]

    obj_rosette = build_revolved_object("Rosette", rosette_profile, segments=64)

    # Central joint hub
    hub_center = Vector((0.0, 0.048, 0.0))
    obj_hub = build_joint_hub("JointHub", hub_center, radius=0.0165, segments=32, rings_count=16)

    # Rod 1: Primary horizontal arm pointing right (+X) and slightly forward (+Y)
    dir_1 = Vector((0.98, 0.14, 0.04)).normalized()
    end_1 = hub_center + dir_1 * 0.155
    obj_rod1 = build_rod_object("Rod_Primary", hub_center, end_1, radius=0.0075, segments=32)

    # Rod 2: Secondary arm extending forward-left (-X, +Y) and slightly downward (-Z) at a distinct angle
    dir_2 = Vector((-0.68, 0.68, -0.26)).normalized()
    end_2 = hub_center + dir_2 * 0.125
    obj_rod2 = build_rod_object("Rod_Secondary", hub_center, end_2, radius=0.0070, segments=32)

    # Underside set screw detail on rosette
    screw_pos = Vector((0.0, 0.008, -0.035))
    obj_screw = build_set_screw("SetScrew", screw_pos)

    # Join components into a single coherent mesh object
    parts = [obj_rosette, obj_hub, obj_rod1, obj_rod2, obj_screw]

    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = obj_rosette
    bpy.ops.object.join()

    fixture_obj = bpy.context.view_layer.objects.active
    fixture_obj.name = "Bathroom_Hardware_Fixture"

    # Smooth shading
    bpy.ops.object.shade_smooth()

    # Add Bevel modifier for realistic metallic edge highlights
    mod_bevel = fixture_obj.modifiers.new(name="Bevel", type='BEVEL')
    mod_bevel.width = 0.0006
    mod_bevel.segments = 3
    mod_bevel.limit_method = 'ANGLE'
    mod_bevel.angle_limit = math.radians(35)

    # Material: Dark Teal-Green Metallic Glossy Finish
    mat = bpy.data.materials.new(name="DarkTealGreenMetallic")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.012, 0.115, 0.095, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.92
        bsdf.inputs["Roughness"].default_value = 0.14

    fixture_obj.data.materials.append(mat)


if __name__ == "__main__":
    create_hardware_fixture()
