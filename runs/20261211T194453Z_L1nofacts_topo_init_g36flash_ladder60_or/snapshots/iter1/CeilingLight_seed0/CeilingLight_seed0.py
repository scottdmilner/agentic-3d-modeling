import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

# Clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images]:
    for item in list(collection):
        collection.remove(item)

def build_flush_mount_light():
    bm = bmesh.new()

    # Profile points defining half cross-section of the flush-mount light (r, z)
    # Starts at top center (ceiling mount plate), goes out to rim, down thin side profile,
    # and across the bottom white diffuser lens to the bottom center.
    profile = [
        # Ceiling mounting backplate (top)
        (0.000,  0.025),
        (0.160,  0.025),
        (0.160,  0.021),
        
        # Upper housing step & ventilation rim
        (0.240,  0.021),
        (0.245,  0.018),
        (0.245,  0.012),
        
        # Main outer metallic bezel rim
        (0.250,  0.012),
        (0.252,  0.010),
        (0.252, -0.002),
        (0.250, -0.006),
        
        # Recessed diffuser retention lip / inner bezel chamfer
        (0.235, -0.006),
        (0.230, -0.009),
        
        # Smooth white diffuser lens (shallow convex curve emitting light downwards)
        (0.225, -0.010),
        (0.180, -0.014),
        (0.110, -0.017),
        (0.000, -0.018),
    ]

    # Create profile vertices and edges
    profile_verts = [bm.verts.new((r, 0.0, z)) for r, z in profile]
    profile_edges = []
    for i in range(len(profile_verts) - 1):
        edge = bm.edges.new((profile_verts[i], profile_verts[i+1]))
        profile_edges.append(edge)

    # Spin profile 360 degrees around Z axis to create revolution body
    bmesh.ops.spin(
        bm,
        geom=profile_edges,
        angle=math.tau,
        steps=64,
        axis=(0.0, 0.0, 1.0),
        cent=(0.0, 0.0, 0.0)
    )

    # 1. Add perimeter ventilation slots on upper rim (24 recessed cutouts)
    num_vents = 24
    vent_r = 0.245
    vent_z = 0.015
    for i in range(num_vents):
        angle = i * (math.tau / num_vents)
        x = vent_r * math.cos(angle)
        y = vent_r * math.sin(angle)
        
        rot = Quaternion((0, 0, 1), angle)
        mat_trans = Matrix.Translation(Vector((x, y, vent_z)))
        mat_rot = rot.to_matrix().to_4x4()
        mat_scale = Matrix.Diagonal((0.004, 0.010, 0.003, 1.0))
        
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=mat_trans @ mat_rot @ mat_scale
        )

    # 2. Add ceiling mounting screw fasteners on top plate
    num_bolts = 4
    bolt_r = 0.120
    bolt_z = 0.025
    for i in range(num_bolts):
        angle = i * (math.tau / num_bolts) + (math.pi / 4.0)
        x = bolt_r * math.cos(angle)
        y = bolt_r * math.sin(angle)
        
        mat = Matrix.Translation(Vector((x, y, bolt_z + 0.0015)))
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            radius1=0.005,
            radius2=0.005,
            depth=0.003,
            segments=12,
            matrix=mat
        )

    # 3. Add subtle concentric metallic accent ring on diffuser border
    num_accent_segments = 64
    accent_r = 0.232
    accent_z = -0.0075
    for i in range(num_accent_segments):
        a1 = i * (math.tau / num_accent_segments)
        a2 = (i + 1) * (math.tau / num_accent_segments)
        
        v1 = Vector((accent_r * math.cos(a1), accent_r * math.sin(a1), accent_z))
        v2 = Vector((accent_r * math.cos(a2), accent_r * math.sin(a2), accent_z))
        mid = (v1 + v2) * 0.5
        
        rot = Quaternion((0, 0, 1), (a1 + a2) * 0.5)
        mat_trans = Matrix.Translation(mid)
        mat_rot = rot.to_matrix().to_4x4()
        mat_scale = Matrix.Diagonal((0.002, 0.022, 0.0015, 1.0))
        
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=mat_trans @ mat_rot @ mat_scale
        )

    # Clean up double vertices at the central poles and recalculate face normals
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Create Object and Mesh
    mesh = bpy.data.meshes.new("FlushMountCeilingLightMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FlushMountCeilingLight", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Set smooth shading on polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj

light_fixture = build_flush_mount_light()
