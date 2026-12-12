import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_teal_metallic_material():
    mat = bpy.data.materials.new(name="DarkTealMetallic")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    # Clear default nodes
    nodes.clear()
    
    # Create Principled BSDF and Output
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Dark teal-green metallic settings
    # Deep rich teal color in linear RGB
    node_bsdf.inputs['Base Color'].default_value = (0.008, 0.075, 0.065, 1.0)
    node_bsdf.inputs['Metallic'].default_value = 0.95
    node_bsdf.inputs['Roughness'].default_value = 0.15
    
    # Link nodes
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat

def add_quad_cap(bm, ring_verts, normal, fill_center=True):
    """Caps a circular ring of vertices with clean concentric quad rings."""
    curr_ring = ring_verts
    normal = normal.normalized()
    
    # Step 1: Inset ring 1 (80% radius)
    ret1 = bmesh.ops.extrude_edge_ring_output(bm, edges=get_loop_edges(bm, curr_ring))
    v_map1 = {v: nv for v, nv in zip(curr_ring, get_extruded_verts(ret1, curr_ring))}
    center = sum((v.co for v in curr_ring), Vector((0,0,0))) / len(curr_ring)
    
    next_ring = []
    for v in curr_ring:
        nv = v_map1[v]
        nv.co = center + (v.co - center) * 0.75 - normal * 0.0005
        next_ring.append(nv)
    
    # Step 2: Inset ring 2 (30% radius)
    ret2 = bmesh.ops.extrude_edge_ring_output(bm, edges=get_loop_edges(bm, next_ring))
    v_map2 = {v: nv for v, nv in zip(next_ring, get_extruded_verts(ret2, next_ring))}
    
    inner_ring = []
    for v in next_ring:
        nv = v_map2[v]
        nv.co = center + (v.co - center) * 0.25 - normal * 0.001
        inner_ring.append(nv)
        
    if fill_center:
        # Merge innermost ring to a single central vertex with clean triangle fan (subdivides into quads)
        c_vert = bm.verts.new(center - normal * 0.0012)
        n = len(inner_ring)
        for i in range(n):
            v1 = inner_ring[i]
            v2 = inner_ring[(i + 1) % n]
            bm.faces.new([v1, v2, c_vert])

def get_loop_edges(bm, ordered_verts):
    edges = []
    n = len(ordered_verts)
    for i in range(n):
        v1 = ordered_verts[i]
        v2 = ordered_verts[(i + 1) % n]
        edge = bm.edges.get([v1, v2])
        if edge:
            edges.append(edge)
    return edges

def get_extruded_verts(extrude_output, original_verts):
    # Map extruded elements to find corresponding new vertices
    new_faces = [elem for elem in extrude_output['geom'] if isinstance(elem, bmesh.types.BMFace)]
    new_verts = set()
    for f in new_faces:
        for v in f.verts:
            if v not in original_verts:
                new_verts.add(v)
    
    # Match by proximity to original verts
    result = []
    for orig_v in original_verts:
        best_v = min(new_verts, key=lambda v: (v.co - orig_v.co).length)
        result.append(best_v)
    return result

def generate_lofted_tube(bm, profile_points, num_sides=16, cap_start=True, cap_end=True):
    """
    Generates a high-quality quad tube along a path defined by (position, radius, normal_hint) tuples.
    """
    rings = []
    
    for idx, pt in enumerate(profile_points):
        pos = pt[0]
        rad = pt[1]
        
        # Calculate tangent
        if idx == 0:
            tangent = (profile_points[1][0] - pos).normalized()
        elif idx == len(profile_points) - 1:
            tangent = (pos - profile_points[idx-1][0]).normalized()
        else:
            t1 = (pos - profile_points[idx-1][0]).normalized()
            t2 = (profile_points[idx+1][0] - pos).normalized()
            tangent = (t1 + t2).normalized()
            
        # Determine local coordinate system (Up vector)
        if len(pt) > 2 and pt[2] is not None:
            up = pt[2].normalized()
        else:
            up = Vector((0, 0, 1))
            if abs(tangent.dot(up)) > 0.9:
                up = Vector((0, 1, 0))
                
        right = tangent.cross(up).normalized()
        up = right.cross(tangent).normalized()
        
        # Create vertex ring
        ring = []
        for i in range(num_sides):
            angle = 2.0 * math.pi * i / num_sides
            offset = (right * math.cos(angle) + up * math.sin(angle)) * rad
            v = bm.verts.new(pos + offset)
            ring.append(v)
        rings.append(ring)
        
    # Connect rings with quads
    for r in range(len(rings) - 1):
        ring1 = rings[r]
        ring2 = rings[r+1]
        for i in range(num_sides):
            i_next = (i + 1) % num_sides
            v1 = ring1[i]
            v2 = ring1[i_next]
            v3 = ring2[i_next]
            v4 = ring2[i]
            bm.faces.new([v1, v2, v3, v4])
            
    # Add caps if requested
    if cap_start:
        tangent_start = (profile_points[1][0] - profile_points[0][0]).normalized()
        add_quad_cap(bm, rings[0], -tangent_start)
        
    if cap_end:
        tangent_end = (profile_points[-1][0] - profile_points[-2][0]).normalized()
        add_quad_cap(bm, rings[-1], tangent_end)

def build_fixture_geometry():
    clear_scene()
    
    # Create mesh and bmesh
    mesh = bpy.data.meshes.new("BathroomHardware_Mesh")
    obj = bpy.data.objects.new("BathroomHardware", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    NUM_SIDES = 16
    
    # -------------------------------------------------------------
    # 1. ROSETTE (WALL MOUNT) & MAIN STEM
    # Wall is aligned in YZ plane at X = 0. Fixture extends in +X.
    # -------------------------------------------------------------
    rosette_profile = [
        # (Pos_Vector, Radius, Up_Vector)
        (Vector((0.000, 0.0, 0.0)), 0.038, Vector((0,0,1))),  # Wall interface rim
        (Vector((0.003, 0.0, 0.0)), 0.038, Vector((0,0,1))),  # Outer flange edge
        (Vector((0.005, 0.0, 0.0)), 0.034, Vector((0,0,1))),  # Outer step recess
        (Vector((0.010, 0.0, 0.0)), 0.034, Vector((0,0,1))),  # Middle tier
        (Vector((0.013, 0.0, 0.0)), 0.024, Vector((0,0,1))),  # Inner bevel transition
        (Vector((0.018, 0.0, 0.0)), 0.016, Vector((0,0,1))),  # Stem base collar
        (Vector((0.038, 0.0, 0.0)), 0.013, Vector((0,0,1))),  # Sleek stem extension
        (Vector((0.052, 0.0, 0.0)), 0.014, Vector((0,0,1))),  # Central junction node
    ]
    generate_lofted_tube(bm, rosette_profile, num_sides=NUM_SIDES, cap_start=True, cap_end=False)
    
    # -------------------------------------------------------------
    # 2. PROTRUDING CYLINDRICAL ROD 1 (Primary Arm)
    # Extends horizontally angled forward-right (+Y, +X)
    # -------------------------------------------------------------
    hub_pos = Vector((0.050, 0.0, 0.0))
    
    # Angle 1: 20 degrees relative to horizontal Y axis (pointing along +Y, slightly forward in +X)
    angle1 = math.radians(18)
    dir1 = Vector((math.sin(angle1), math.cos(angle1), 0.0)).normalized()
    rod1_len = 0.155
    rod1_rad = 0.0085
    
    p1_start = hub_pos + dir1 * 0.008
    p1_end = p1_start + dir1 * rod1_len
    
    # Finial knob (stopper cap) at the end of Rod 1
    finial1_rad = 0.0135
    p1_f1 = p1_end
    p1_f2 = p1_end + dir1 * 0.004
    p1_f3 = p1_end + dir1 * 0.009
    p1_f4 = p1_end + dir1 * 0.012
    
    rod1_profile = [
        (p1_start, rod1_rad, Vector((0,0,1))),
        (p1_end, rod1_rad, Vector((0,0,1))),
        (p1_f1, finial1_rad * 0.85, Vector((0,0,1))),
        (p1_f2, finial1_rad, Vector((0,0,1))),
        (p1_f3, finial1_rad, Vector((0,0,1))),
        (p1_f4, finial1_rad * 0.6, Vector((0,0,1))),
    ]
    generate_lofted_tube(bm, rod1_profile, num_sides=NUM_SIDES, cap_start=True, cap_end=True)
    
    # -------------------------------------------------------------
    # 3. PROTRUDING CYLINDRICAL ROD 2 (Secondary Arm)
    # Extends horizontally angled at a different outward angle (-Y, +X)
    # -------------------------------------------------------------
    # Angle 2: -42 degrees relative to Y axis (pointing along -Y, further forward in +X)
    angle2 = math.radians(-42)
    dir2 = Vector((math.sin(-angle2), -math.cos(-angle2), 0.0)).normalized()
    rod2_len = 0.125
    rod2_rad = 0.0085
    
    p2_start = hub_pos + dir2 * 0.008
    p2_end = p2_start + dir2 * rod2_len
    
    # Finial knob (stopper cap) at the end of Rod 2
    finial2_rad = 0.0135
    p2_f1 = p2_end
    p2_f2 = p2_end + dir2 * 0.004
    p2_f3 = p2_end + dir2 * 0.009
    p2_f4 = p2_end + dir2 * 0.012
    
    rod2_profile = [
        (p2_start, rod2_rad, Vector((0,0,1))),
        (p2_end, rod2_rad, Vector((0,0,1))),
        (p2_f1, finial2_rad * 0.85, Vector((0,0,1))),
        (p2_f2, finial2_rad, Vector((0,0,1))),
        (p2_f3, finial2_rad, Vector((0,0,1))),
        (p2_f4, finial2_rad * 0.6, Vector((0,0,1))),
    ]
    generate_lofted_tube(bm, rod2_profile, num_sides=NUM_SIDES, cap_start=True, cap_end=True)
    
    # -------------------------------------------------------------
    # 4. DECORATIVE CENTRAL HUB CAP
    # A sleek spherical/domed central cap covering the junction
    # -------------------------------------------------------------
    hub_profile = [
        (Vector((0.048, 0.0, 0.0)), 0.015, Vector((0,0,1))),
        (Vector((0.053, 0.0, 0.0)), 0.0175, Vector((0,0,1))),
        (Vector((0.058, 0.0, 0.0)), 0.015, Vector((0,0,1))),
        (Vector((0.061, 0.0, 0.0)), 0.009, Vector((0,0,1))),
    ]
    generate_lofted_tube(bm, hub_profile, num_sides=NUM_SIDES, cap_start=False, cap_end=True)

    # Finish BMesh
    bm.to_mesh(mesh)
    bm.free()
    
    # Assign Material
    material = create_teal_metallic_material()
    obj.data.materials.append(material)
    
    # Apply Subdivision Surface for perfectly smooth glossy metallic curves
    subsurf_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 2
    
    # Enable Smooth Shading
    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj.data.use_auto_smooth = True
    obj.data.auto_smooth_angle = math.radians(45)

    # Center origin slightly for optimal display
    obj.location = Vector((0.0, 0.0, 0.0))

build_fixture_geometry()
