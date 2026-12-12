import bpy
import bmesh
import math

def create_wine_glass():
    # Clear existing scene objects and reset cursor
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

    bm = bmesh.new()

    # Define profile points (radius, height) from bottom center to inner bowl bottom center
    profile = []

    # 1. Base Underside (concave hollow bottom)
    profile.append((0.0, 0.035))
    profile.append((0.18, 0.025))
    profile.append((0.40, 0.008))
    profile.append((0.45, 0.0))  # Base bottom outer rim

    # 2. Outer Base Disc (wide flat/sloped disc)
    profile.append((0.44, 0.02))
    profile.append((0.36, 0.032))

    # 3. Stacked Disc Base Structure (tiered decorative discs below stem)
    # Tier 1 (Lowest wide disc)
    profile.append((0.36, 0.04))
    profile.append((0.38, 0.052))
    profile.append((0.26, 0.062))

    # Tier 2 (Middle disc)
    profile.append((0.26, 0.07))
    profile.append((0.28, 0.082))
    profile.append((0.15, 0.092))

    # Tier 3 (Upper collar disc)
    profile.append((0.15, 0.098))
    profile.append((0.165, 0.108))
    profile.append((0.065, 0.118))

    # 4. Thin Vertical Stem
    profile.append((0.045, 0.125))
    profile.append((0.04, 0.32))
    profile.append((0.045, 0.48))

    # 5. Stem to Bowl Transition (node swell)
    profile.append((0.075, 0.51))
    profile.append((0.15, 0.535))

    # 6. Wide Rounded Bowl Outer Surface (tapering inward toward top rim)
    num_pts = 24
    for i in range(1, num_pts + 1):
        t = i / num_pts
        z = 0.535 + t * (1.25 - 0.535)
        if t <= 0.38:
            u = t / 0.38
            r = 0.15 + (0.60 - 0.15) * math.sin(u * math.pi / 2)
        else:
            u = (t - 0.38) / 0.62
            r = 0.60 - (0.60 - 0.43) * (math.sin(u * math.pi / 2) ** 0.75)
        profile.append((r, z))

    # 7. Rim Lip (smooth rounded top rim edge)
    rim_r, rim_z = profile[-1]
    profile.append((rim_r - 0.007, rim_z + 0.012))
    profile.append((rim_r - 0.015, rim_z))

    # 8. Inner Bowl Wall (offset for glass thickness ~ 0.016)
    for i in range(num_pts - 1, -1, -1):
        t = i / num_pts
        z = 0.555 + t * (1.23 - 0.555)
        if t <= 0.38:
            u = t / 0.38
            r = 0.132 + (0.582 - 0.132) * math.sin(u * math.pi / 2)
        else:
            u = (t - 0.38) / 0.62
            r = 0.582 - (0.582 - 0.415) * (math.sin(u * math.pi / 2) ** 0.75)
        profile.append((r, z))

    # Inner bowl bottom center
    profile.append((0.0, 0.555))

    # Generate 2D profile verts and connected edges in BMesh
    verts = [bm.verts.new((r, 0.0, z)) for r, z in profile]
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

    # Spin profile 360 degrees around Z axis to create 3D rotational geometry
    bmesh.ops.spin(
        bm,
        geom=edges,
        axis=(0.0, 0.0, 1.0),
        cent=(0.0, 0.0, 0.0),
        angle=2.0 * math.pi,
        steps=64
    )

    # Weld vertices at center pole axis (r == 0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)

    # Recalculate normals to face outward properly
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Convert BMesh to Blender Mesh Object
    mesh = bpy.data.meshes.new("WineGlassMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("WineGlass", mesh)
    bpy.context.collection.objects.link(obj)

    # Make active and enable smooth shading
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

create_wine_glass()