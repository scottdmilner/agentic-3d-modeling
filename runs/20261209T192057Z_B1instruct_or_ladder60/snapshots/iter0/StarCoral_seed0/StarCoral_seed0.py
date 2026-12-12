import bpy
import bmesh
import mathutils
from mathutils import Vector, Matrix, Quaternion
import math
import random

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_star_polyp_mesh():
    bm = bmesh.new()
    N = 24  # 12 primary star septa + 12 secondary septa
    
    # Center pit bottom
    v_center = bm.verts.new((0.0, 0.0, -0.015))
    
    # Ring 1: Pit floor rim
    r1_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        r1_verts.append(bm.verts.new((0.011 * math.cos(a), 0.011 * math.sin(a), -0.008)))
        
    # Ring 2: Inner septa bases
    r2_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        is_primary = (i % 2 == 0)
        r = 0.022 if is_primary else 0.017
        z = 0.004 if is_primary else -0.002
        r2_verts.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        
    # Ring 3: Radiating Chrysanthemum Starburst Crests
    r3_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        is_primary = (i % 2 == 0)
        r = 0.048 if is_primary else 0.033
        z = 0.025 if is_primary else 0.012
        r3_verts.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))

    # Ring 4: Outer tentacle tips
    r4_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        is_primary = (i % 2 == 0)
        r = 0.066 if is_primary else 0.050
        z = 0.008 if is_primary else 0.002
        r4_verts.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))

    # Ring 5: Outer corallite base flange
    r5_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        r5_verts.append(bm.verts.new((0.080 * math.cos(a), 0.080 * math.sin(a), -0.004)))

    # Construct quad faces between rings
    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([v_center, r1_verts[i], r1_verts[i_next]])
        bm.faces.new([r1_verts[i], r1_verts[i_next], r2_verts[i_next], r2_verts[i]])
        bm.faces.new([r2_verts[i], r2_verts[i_next], r3_verts[i_next], r3_verts[i]])
        bm.faces.new([r3_verts[i], r3_verts[i_next], r4_verts[i_next], r4_verts[i]])
        bm.faces.new([r4_verts[i], r4_verts[i_next], r5_verts[i_next], r5_verts[i]])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    mesh = bpy.data.meshes.new("PolypTemplateMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_dome_bmesh(radius_x=1.15, radius_y=1.15, radius_z=0.85, subdivisions=4):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    
    for _ in range(subdivisions):
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True)
    
    for v in bm.verts:
        length = v.co.length
        norm_co = v.co.normalized() if length > 0 else Vector((0, 0, 1))
            
        x = norm_co.x * radius_x
        y = norm_co.y * radius_y
        z = norm_co.z * radius_z
        
        # Organic surface undulations for a natural reef boulder
        disp = 1.0 + 0.035 * math.sin(x * 3.2) * math.cos(y * 3.2)
        x *= disp
        y *= disp
        z *= disp
        
        # Flat bottom base resting at Z = 0
        if z < 0.04:
            z = 0.0
            
        v.co = Vector((x, y, z))
        
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return bm

def generate_dome_points(count=450, radius_x=1.15, radius_y=1.15, radius_z=0.85):
    random.seed(42)
    points, normals, scales, rotations = [], [], [], []
    
    golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0
    total_samples = int(count * 1.6)
    
    for i in range(total_samples):
        y = 1.0 - (i / float(total_samples - 1)) * 1.9  # upper hemisphere to near base
        if y < 0.04:
            continue
            
        r_slice = math.sqrt(max(0.0, 1.0 - y * y))
        theta = 2.0 * math.pi * i / golden_ratio
        
        ux = math.cos(theta) * r_slice
        uy = math.sin(theta) * r_slice
        uz = y
        
        disp = 1.0 + 0.035 * math.sin(ux * 3.2 * radius_x) * math.cos(uy * 3.2 * radius_y)
        
        px = ux * radius_x * disp
        py = uy * radius_y * disp
        pz = max(0.0, uz * radius_z * disp)
        
        nx = ux / (radius_x ** 2)
        ny = uy / (radius_y ** 2)
        nz = uz / (radius_z ** 2)
        norm = Vector((nx, ny, nz)).normalized()
        
        scale = random.uniform(0.85, 1.15)
        if pz < 0.2:
            scale *= max(0.6, pz / 0.2)
            
        rot = random.uniform(0.0, 2.0 * math.pi)
        
        points.append(Vector((px, py, pz)))
        normals.append(norm)
        scales.append(scale)
        rotations.append(rot)
        
        if len(points) >= count:
            break
            
    return points, normals, scales, rotations

def build_star_coral():
    clear_scene()
    
    dome_bm = create_dome_bmesh()
    polyp_mesh = create_star_polyp_mesh()
    points, normals, scales, rotations = generate_dome_points(count=450)
    
    up = Vector((0.0, 0.0, 1.0))
    
    # Instance starburst polyps across the dome surface
    for pos, norm, scale, rot in zip(points, normals, scales, rotations):
        v_start = len(dome_bm.verts)
        dome_bm.from_mesh(polyp_mesh)
        dome_bm.verts.ensure_lookup_table()
        
        quat = up.rotation_difference(norm)
        rot_z = Quaternion(norm, rot)
        final_rot = rot_z @ quat
        
        surface_pos = pos - norm * 0.003
        
        mat_loc = Matrix.Translation(surface_pos)
        mat_rot = final_rot.to_matrix().to_4x4()
        mat_scale = Matrix.Diagonal((scale, scale, scale, 1.0))
        mat = mat_loc @ mat_rot @ mat_scale
        
        for v in dome_bm.verts[v_start:]:
            v.co = mat @ v.co

    # Set smooth shading
    for f in dome_bm.faces:
        f.smooth = True

    final_mesh = bpy.data.meshes.new("StarCoralMesh")
    dome_bm.to_mesh(final_mesh)
    dome_bm.free()
    bpy.data.meshes.remove(polyp_mesh)
    
    coral_obj = bpy.data.objects.new("StarCoral", final_mesh)
    bpy.context.collection.objects.link(coral_obj)
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

build_star_coral()