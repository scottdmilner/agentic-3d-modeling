import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_teal_metallic_material():
    mat = bpy.data.materials.new(name="DarkTealMetallic")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Rich dark teal-green metallic surface
    node_bsdf.inputs['Base Color'].default_value = (0.01, 0.08, 0.07, 1.0)
    node_bsdf.inputs['Metallic'].default_value = 0.95
    node_bsdf.inputs['Roughness'].default_value = 0.12
    
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat

def cap_ring_quad(bm, ring, center, radius, cap_normal, right, up, is_start=False):
    """Caps a 16-vertex ring with a 5x5 quad grid (16 quad faces)."""
    grid_perimeter = [
        (0,0), (0,1), (0,2), (0,3), (0,4),
        (1,4), (2,4), (3,4), (4,4),
        (4,3), (4,2), (4,1), (4,0),
        (3,0), (2,0), (1,0)
    ]
    
    grid_verts = [[None for _ in range(5)] for _ in range(5)]
    
    # Map perimeter to ring vertices based on geometric angle alignment
    for k, (r, c) in enumerate(grid_perimeter):
        j = (k + 10) % 16
        grid_verts[r][c] = ring[j]
        
    # Create internal 9 grid vertices mapped to circular quad distribution
    for r in range(1, 4):
        for c in range(1, 4):
            u = (c - 2.0) / 2.0  # -0.5, 0.0, 0.5
            v = (r - 2.0) / 2.0  # -0.5, 0.0, 0.5
            
            x_prime = u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
            y_prime = v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))
            
            dome_offset = cap_normal * (radius * 0.08 * (1.0 - (u * u + v * v)))
            pos = center + (right * x_prime + up * y_prime) * radius + dome_offset
            grid_verts[r][c] = bm.verts.new(pos)
            
    # Connect 5x5 grid with quad faces
    for r in range(4):
        for c in range(4):
            v00 = grid_verts[r][c]
            v01 = grid_verts[r][c+1]
            v11 = grid_verts[r+1][c+1]
            v10 = grid_verts[r+1][c]
            
            if is_start:
                bm.faces.new([v00, v10, v11, v01])
            else:
                bm.faces.new([v00, v01, v11, v10])

def create_lofted_tube(bm, profile, num_sides=16, cap_start=True, cap_end=True):
    """Generates a tube along profile points with clean quad topology and quad caps."""
    if len(profile) < 2:
        return

    frames = []
    for idx, pt in enumerate(profile):
        pos = Vector(pt[0])
        rad = float(pt[1])
        
        if len(pt) > 2 and pt[2] is not None:
            tangent = Vector(pt[2]).normalized()
        else:
            if idx == 0:
                tangent = (Vector(profile[1][0]) - pos).normalized()
            elif idx == len(profile) - 1:
                tangent = (pos - Vector(profile[idx-1][0])).normalized()
            else:
                t1 = (pos - Vector(profile[idx-1][0])).normalized()
                t2 = (Vector(profile[idx+1][0]) - pos).normalized()
                tangent = (t1 + t2).normalized()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((0, 1, 0))
        right = tangent.cross(up).normalized()
        up = right.cross(tangent).normalized()
        
        frames.append((pos, rad, tangent, right, up))

    rings = []
    for pos, rad, tangent, right, up in frames:
        ring = []
        for j in range(num_sides):
            angle = 2.0 * math.pi * j / num_sides
            offset = (right * math.cos(angle) + up * math.sin(angle)) * rad
            v = bm.verts.new(pos + offset)
            ring.append(v)
        rings.append(ring)

    for i in range(len(rings) - 1):
        ring1 = rings[i]
        ring2 = rings[i+1]
        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            bm.faces.new([ring1[j], ring1[j_next], ring2[j_next], ring2[j]])

    if cap_start and num_sides == 16:
        pos, rad, tangent, right, up = frames[0]
        cap_ring_quad(bm, rings[0], pos, rad, -tangent, right, up, is_start=True)

    if cap_end and num_sides == 16:
        pos, rad, tangent, right, up = frames[-1]
        cap_ring_quad(bm, rings[-1], pos, rad, tangent, right, up, is_start=False)

def build_hardware_fixture():
    clear_scene()

    mesh = bpy.data.meshes.new("BathroomHardware_Mesh")
    obj = bpy.data.objects.new("BathroomHardware", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # 1. Wall-Mount Rosette (Base plate mounted at X = 0)
    rosette_profile = [
        (Vector((0.000, 0.0, 0.0)), 0.045, Vector((1, 0, 0))),  # Wall mounting base
        (Vector((0.004, 0.0, 0.0)), 0.045, Vector((1, 0, 0))),  # Outer flange edge
        (Vector((0.007, 0.0, 0.0)), 0.040, Vector((1, 0, 0))),  # Inset bevel step
        (Vector((0.014, 0.0, 0.0)), 0.040, Vector((1, 0, 0))),  # Main rosette tier
        (Vector((0.018, 0.0, 0.0)), 0.028, Vector((1, 0, 0))),  # Tapered transition neck
        (Vector((0.025, 0.0, 0.0)), 0.018, Vector((1, 0, 0))),  # Slim stem base
        (Vector((0.048, 0.0, 0.0)), 0.016, Vector((1, 0, 0))),  # Extension stem
        (Vector((0.056, 0.0, 0.0)), 0.018, Vector((1, 0, 0))),  # Hub junction collar
    ]
    create_lofted_tube(bm, rosette_profile, num_sides=16, cap_start=True, cap_end=False)

    # 2. Central Hub Front Cap (Domed finish over junction node)
    hub_cap_profile = [
        (Vector((0.054, 0.0, 0.0)), 0.018, Vector((1, 0, 0))),
        (Vector((0.060, 0.0, 0.0)), 0.020, Vector((1, 0, 0))),
        (Vector((0.066, 0.0, 0.0)), 0.017, Vector((1, 0, 0))),
        (Vector((0.070, 0.0, 0.0)), 0.010, Vector((1, 0, 0))),
    ]
    create_lofted_tube(bm, hub_cap_profile, num_sides=16, cap_start=False, cap_end=True)

    hub_center = Vector((0.058, 0.0, 0.0))

    # 3. Primary Horizontal Rod (Extending outward at Angle 1: +22 deg)
    angle1 = math.radians(22)
    dir1 = Vector((math.sin(angle1), math.cos(angle1), 0.0)).normalized()
    rod1_len = 0.165
    rod1_rad = 0.0085

    p1_start = hub_center + dir1 * 0.008
    p1_end = p1_start + dir1 * rod1_len
    p1_f2 = p1_end + dir1 * 0.003
    p1_f3 = p1_end + dir1 * 0.009
    p1_f4 = p1_end + dir1 * 0.012

    rod1_profile = [
        (p1_start, rod1_rad, dir1),
        (p1_end, rod1_rad, dir1),
        (p1_f2, 0.0135, dir1),   # Finial flange
        (p1_f3, 0.0135, dir1),   # Finial body
        (p1_f4, 0.0090, dir1),   # Finial rounded tip
    ]
    create_lofted_tube(bm, rod1_profile, num_sides=16, cap_start=True, cap_end=True)

    # 4. Secondary Horizontal Rod (Extending outward at Angle 2: -38 deg)
    angle2 = math.radians(-38)
    dir2 = Vector((math.sin(-angle2), -math.cos(-angle2), 0.0)).normalized()
    rod2_len = 0.130
    rod2_rad = 0.0085

    p2_start = hub_center + dir2 * 0.008
    p2_end = p2_start + dir2 * rod2_len
    p2_f2 = p2_end + dir2 * 0.003
    p2_f3 = p2_end + dir2 * 0.009
    p2_f4 = p2_end + dir2 * 0.009

    rod2_profile = [
        (p2_start, rod2_rad, dir2),
        (p2_end, rod2_rad, dir2),
        (p2_f2, 0.0135, dir2),   # Finial flange
        (p2_f3, 0.0135, dir2),   # Finial body
        (p2_f4, 0.0090, dir2),   # Finial rounded tip
    ]
    create_lofted_tube(bm, rod2_profile, num_sides=16, cap_start=True, cap_end=True)

    # Finalize Mesh and BMesh
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Assign Dark Teal Metallic Material
    mat = create_teal_metallic_material()
    obj.data.materials.append(mat)

    # Apply Smooth Shading
    for poly in obj.data.polygons:
        poly.use_smooth = True

    # Subdivision Surface Modifier
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

build_hardware_fixture()