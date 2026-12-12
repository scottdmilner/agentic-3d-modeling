import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images]:
    for item in list(collection):
        collection.remove(item)

def create_flush_mount_light():
    mesh = bpy.data.meshes.new("FlushMountCeilingLightMesh")
    obj = bpy.data.objects.new("FlushMountCeilingLight", mesh)
    
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    bm = bmesh.new()

    def spin_profile(profile_pts, is_closed=False, steps=128):
        """
        Spins a 2D profile (r, z) around the Z-axis to build clean manifold lathe geometry.
        """
        verts = []
        weld_z_list = []
        
        for r, z in profile_pts:
            if r <= 0.0005:
                r_c = 0.0005
                weld_z_list.append(z)
            else:
                r_c = r
            verts.append(bm.verts.new((r_c, 0.0, z)))
            
        num_v = len(verts)
        edges = []
        num_edges = num_v if is_closed else num_v - 1
        for i in range(num_edges):
            v1 = verts[i]
            v2 = verts[(i + 1) % num_v]
            edges.append(bm.edges.new((v1, v2)))
            
        bmesh.ops.spin(
            bm,
            geom=edges,
            angle=math.tau,
            steps=steps,
            axis=(0.0, 0.0, 1.0),
            cent=(0.0, 0.0, 0.0)
        )
        
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        
        # Weld center pole vertices for open profiles touching Z axis
        for z_val in set(weld_z_list):
            c_verts = [v for v in bm.verts if abs(v.co.z - z_val) < 1e-3 and (v.co.x**2 + v.co.y**2) < 0.003**2]
            if c_verts:
                for cv in c_verts:
                    cv.co.x = 0.0
                    cv.co.y = 0.0
                    cv.co.z = z_val
                bmesh.ops.remove_doubles(bm, verts=c_verts, dist=1e-4)

    # 1. Main Outer Metallic Bezel Ring (Thin Side Profile, Beveled Edges & Accent Groove)
    bezel_profile = [
        (0.165, 0.028),
        (0.185, 0.028),
        (0.185, 0.022),
        (0.205, 0.022),
        (0.215, 0.022),
        (0.220, 0.017),
        (0.220, 0.006),
        (0.2175, 0.005),
        (0.2175, 0.003),
        (0.220, 0.002),
        (0.220, -0.008),
        (0.215, -0.014),
        (0.202, -0.014),
        (0.202, -0.006),
        (0.200, -0.006),
        (0.200, 0.016),
        (0.165, 0.016),
    ]
    spin_profile(bezel_profile, is_closed=True, steps=128)

    # 2. Smooth White Diffuser Surface (Frosted Lens Disc with Dual Concentric Light Ring Detail)
    diffuser_profile = [
        (0.000, -0.009),
        (0.060, -0.0095),
        (0.118, -0.0105),
        (0.120, -0.0118),
        (0.122, -0.0105),
        (0.170, -0.0120),
        (0.195, -0.0130),
        (0.201, -0.0135),
        (0.203, -0.0100),
        (0.203, 0.0040),
        (0.150, 0.0040),
        (0.080, 0.0040),
        (0.000, 0.0040),
    ]
    spin_profile(diffuser_profile, is_closed=False, steps=128)

    # 3. Upper Housing / Ceiling Mounting Plate (Sits Flush against Ceiling)
    housing_profile = [
        (0.000, 0.040),
        (0.158, 0.040),
        (0.165, 0.037),
        (0.165, 0.028),
        (0.150, 0.028),
        (0.000, 0.028),
    ]
    spin_profile(housing_profile, is_closed=False, steps=96)

    # 4. Central Low-Profile Metallic Accent Cap on Underside
    cap_profile = [
        (0.000, -0.0115),
        (0.018, -0.0115),
        (0.020, -0.0105),
        (0.020, -0.0090),
        (0.000, -0.0090),
    ]
    spin_profile(cap_profile, is_closed=False, steps=64)

    # 5. Fasteners & Screw Details around Perimeter Rim
    for i in range(4):
        pos_angle = i * (math.pi / 2) + (math.pi / 4)
        x = 0.220 * math.cos(pos_angle)
        y = 0.220 * math.sin(pos_angle)
        z = 0.008
        
        rot = Quaternion((0, 0, 1), pos_angle) * Quaternion((0, 1, 0), math.pi / 2)
        trans = Vector((x, y, z))
        mat = Matrix.Translation(trans) @ rot.to_matrix().to_4x4()
        
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=16,
            radius1=0.0035,
            radius2=0.0035,
            depth=0.003,
            matrix=mat
        )

    # 6. Mounting Keyhole Details on Top Ceiling Plate (4x)
    for i in range(4):
        pos_angle = i * (math.pi / 2)
        x = 0.11 * math.cos(pos_angle)
        y = 0.11 * math.sin(pos_angle)
        z = 0.0402
        
        rot = Quaternion((0, 0, 1), pos_angle)
        mat = Matrix.Translation(Vector((x, y, z))) @ rot.to_matrix().to_4x4()
        
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=16,
            radius1=0.007,
            radius2=0.007,
            depth=0.0008,
            matrix=mat
        )

    # 7. Perimeter Heat Sink / Ventilation Slot Cutout Details
    num_vents = 24
    vent_r = 0.1655
    vent_z = 0.033
    for i in range(num_vents):
        angle = i * (math.tau / num_vents)
        rot = Quaternion((0, 0, 1), angle)
        trans = Vector((vent_r * math.cos(angle), vent_r * math.sin(angle), vent_z))
        mat_trans = Matrix.Translation(trans) @ rot.to_matrix().to_4x4()
        mat_scale = Matrix.Diagonal((0.003, 0.0015, 0.005, 1.0))
        
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=mat_trans @ mat_scale
        )

    # Finalize BMesh geometry and normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Apply smooth shading to polygons
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    return obj

light_fixture = create_flush_mount_light()