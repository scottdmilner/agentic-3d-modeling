import bpy
import bmesh
import math
from mathutils import Matrix

def build_oval_rug():
    # Clear default scene objects
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

    # Parametric oval rug dimensions (in meters)
    rx = 1.6  # Semi-major radius (width = 3.2m)
    ry = 1.0  # Semi-minor radius (depth = 2.0m)
    segments = 128  # High radial resolution for smooth curve

    # Cross-section profile from outer bottom edge to inner center
    # Defines the minimalist layered geometry (edge chamfer, hem binding, seam, recessed line, center)
    profile_top = [
        (1.000, 0.000),   # Bottom outer edge ring
        (1.000, 0.003),   # Vertical outer side band
        (0.997, 0.008),   # Soft outer chamfer transition
        (0.990, 0.010),   # Outer border edge top
        (0.945, 0.012),   # Raised minimalist hem/binding crown
        (0.925, 0.0095),  # Hem seam groove
        (0.920, 0.0105),  # Main carpet field perimeter edge
        (0.680, 0.0105),  # Geometric accent groove outer edge
        (0.675, 0.0090),  # Accent groove bottom outer
        (0.665, 0.0090),  # Accent groove bottom inner
        (0.660, 0.0105),  # Accent groove inner edge
        (0.000, 0.0105)   # Flat central rug surface center
    ]

    mesh = bpy.data.meshes.new("MinimalistOvalRugMesh")
    obj = bpy.data.objects.new("MinimalistOvalRug", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Generate concentric topological rings
    ring_verts = []
    for r_factor, z in profile_top:
        if r_factor == 0.0:
            c_vert = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([c_vert])
        else:
            ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                x = r_factor * rx * math.cos(angle)
                y = r_factor * ry * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            ring_verts.append(ring)

    # Flat bottom face (sitting flat on ground plane Z = 0)
    bottom_center_v = bm.verts.new((0.0, 0.0, 0.0))
    outer_bottom_ring = ring_verts[0]
    for i in range(segments):
        v1 = outer_bottom_ring[i]
        v2 = outer_bottom_ring[(i + 1) % segments]
        bm.faces.new([v2, v1, bottom_center_v])

    # Connect concentric rings with quad faces (triangles at center)
    for r in range(len(ring_verts) - 1):
        curr_r = ring_verts[r]
        next_r = ring_verts[r + 1]
        if len(next_r) == 1:
            c_v = next_r[0]
            for i in range(segments):
                v1 = curr_r[i]
                v2 = curr_r[(i + 1) % segments]
                bm.faces.new([v1, v2, c_v])
        else:
            for i in range(segments):
                v1 = curr_r[i]
                v2 = curr_r[(i + 1) % segments]
                v3 = next_r[(i + 1) % segments]
                v4 = next_r[i]
                bm.faces.new([v1, v2, v3, v4])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    # Set active object & shade smooth
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

    # Add subtle bevel modifier for crisp micro-fillet edges
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.001
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(40.0)

    # Add subdivision surface for pristine oval curvature
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Append procedural micro-stitching detail along the hem seam
    add_stitching(obj, rx, ry)

def add_stitching(rug_obj, rx, ry):
    stitch_r = 0.935
    stitch_z = 0.0102
    stitch_count = 180
    stitch_len = 0.011
    stitch_rad = 0.0007

    # Generate base single stitch cylinder mesh
    bm_stitch = bmesh.new()
    bmesh.ops.create_cylinder(
        bm_stitch, cap_ends=True, radius=stitch_rad, depth=stitch_len, segments=6
    )
    # Orient length along X axis
    bmesh.ops.transform(
        bm_stitch, matrix=Matrix.Rotation(math.radians(90.0), 4, 'Y'), verts=bm_stitch.verts[:]
    )

    base_stitch_mesh = bpy.data.meshes.new("BaseStitch")
    bm_stitch.to_mesh(base_stitch_mesh)
    bm_stitch.free()

    # Build array of stitches following ellipse tangent vector
    bm_combined = bmesh.new()

    for i in range(stitch_count):
        t = 2.0 * math.pi * i / stitch_count
        px = stitch_r * rx * math.cos(t)
        py = stitch_r * ry * math.sin(t)
        pz = stitch_z

        # Tangent angle along ellipse perimeter
        tx = -rx * math.sin(t)
        ty = ry * math.cos(t)
        angle = math.atan2(ty, tx)

        mat = Matrix.Translation((px, py, pz)) @ Matrix.Rotation(angle, 4, 'Z')

        bm_temp = bmesh.new()
        bm_temp.from_mesh(base_stitch_mesh)
        bmesh.ops.transform(bm_temp, matrix=mat, verts=bm_temp.verts[:])
        
        bm_temp.to_mesh(base_stitch_mesh)
        bm_combined.from_mesh(base_stitch_mesh)
        bm_temp.free()

    bpy.data.meshes.remove(base_stitch_mesh)

    stitch_mesh = bpy.data.meshes.new("RugStitchingMesh")
    bm_combined.to_mesh(stitch_mesh)
    bm_combined.free()

    stitch_obj = bpy.data.objects.new("RugStitching", stitch_mesh)
    bpy.context.collection.objects.link(stitch_obj)

    bpy.context.view_layer.objects.active = stitch_obj
    stitch_obj.select_set(True)
    bpy.ops.object.shade_smooth()

    # Join stitching into main rug object to form one clean single model
    stitch_obj.select_set(True)
    rug_obj.select_set(True)
    bpy.context.view_layer.objects.active = rug_obj
    bpy.ops.object.join()

build_oval_rug()