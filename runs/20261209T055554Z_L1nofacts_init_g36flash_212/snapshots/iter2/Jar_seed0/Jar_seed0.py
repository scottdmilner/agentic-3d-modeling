import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    """Clear existing objects in the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_brown_glass_material():
    """Create a semi-transparent brownish tinted glass material."""
    mat = bpy.data.materials.new(name="BrownishTintedGlass")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Warm amber brown tint
    bsdf.inputs['Base Color'].default_value = (0.35, 0.18, 0.06, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.08
    bsdf.inputs['IOR'].default_value = 1.52
    
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.88
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.88
        
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def create_dark_lid_material():
    """Create a dark matte/semi-gloss lid material."""
    mat = bpy.data.materials.new(name="DarkLidMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    bsdf.inputs['Base Color'].default_value = (0.03, 0.03, 0.035, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.35
    
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def generate_profile_ring(r_hex, r_circle, z_start, z_end, t_step, segments_per_side=4):
    """
    Generate a 24-vert ring smoothly blending from a hexagonal profile (t_step=0.0)
    to a circular profile (t_step=1.0) using smoothstep weighting.
    Guarantees clean 1-to-1 quad lofting without triangulation or pinching.
    """
    num_sides = 6
    total_verts = num_sides * segments_per_side
    verts = []
    
    # Smoothstep interpolation weight
    w = t_step * t_step * (3.0 - 2.0 * t_step)
    z = z_start + t_step * (z_end - z_start)
    
    for i in range(total_verts):
        side = i // segments_per_side
        sub = (i % segments_per_side) / float(segments_per_side)
        
        angle1 = side * 2.0 * math.pi / num_sides
        angle2 = (side + 1) * 2.0 * math.pi / num_sides
        
        c1 = Vector((r_hex * math.cos(angle1), r_hex * math.sin(angle1)))
        c2 = Vector((r_hex * math.cos(angle2), r_hex * math.sin(angle2)))
        pos_hex = (1.0 - sub) * c1 + sub * c2
        
        angle_circle = i * 2.0 * math.pi / total_verts
        pos_circle = Vector((r_circle * math.cos(angle_circle), r_circle * math.sin(angle_circle)))
        
        pos_final = (1.0 - w) * pos_hex + w * pos_circle
        verts.append(Vector((pos_final.x, pos_final.y, z)))
        
    return verts

def bridge_vert_rings(bm, ring1_bm, ring2_bm):
    """Helper to connect two aligned loops of bmesh vertices with quads."""
    n = len(ring1_bm)
    faces = []
    for i in range(n):
        next_i = (i + 1) % n
        f = bm.faces.new([ring1_bm[i], ring1_bm[next_i], ring2_bm[next_i], ring2_bm[i]])
        faces.append(f)
    return faces

def build_hexagonal_jar():
    """Build the tall hexagonal glass jar body with smooth quad shoulder topology and cavity."""
    mesh = bpy.data.meshes.new("HexJarMesh")
    obj = bpy.data.objects.new("HexJar", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Key dimensions
    radius = 0.65
    shoulder_height = 1.80
    neck_start = 1.98
    neck_height = 2.18
    neck_radius = 0.44
    wall_thickness = 0.05
    base_thickness = 0.10
    
    inner_radius = radius - wall_thickness
    inner_neck_radius = neck_radius - wall_thickness
    
    # -------------------------------------------------------------
    # Outer Shell Geometry (Clean 24-vert quad loops)
    # -------------------------------------------------------------
    outer_b_bot = [bm.verts.new(v) for v in generate_profile_ring(radius * 0.95, radius * 0.95, 0.0, 0.0, 0.0)]
    outer_b_top = [bm.verts.new(v) for v in generate_profile_ring(radius, radius, 0.06, 0.06, 0.0)]
    outer_should = [bm.verts.new(v) for v in generate_profile_ring(radius, radius, shoulder_height, shoulder_height, 0.0)]
    
    # Loft shoulder to neck using intermediate smoothstep rings for curvature
    outer_tr1 = [bm.verts.new(v) for v in generate_profile_ring(radius, neck_radius, shoulder_height, neck_start, 0.33)]
    outer_tr2 = [bm.verts.new(v) for v in generate_profile_ring(radius, neck_radius, shoulder_height, neck_start, 0.67)]
    outer_nk_bot = [bm.verts.new(v) for v in generate_profile_ring(radius, neck_radius, shoulder_height, neck_start, 1.0)]
    outer_nk_top = [bm.verts.new(v) for v in generate_profile_ring(neck_radius, neck_radius, neck_height, neck_height, 1.0)]
    
    # Faces for outer shell
    bm.faces.new(reversed(outer_b_bot)) # Outer bottom base face
    bridge_vert_rings(bm, outer_b_bot, outer_b_top)
    bridge_vert_rings(bm, outer_b_top, outer_should)
    bridge_vert_rings(bm, outer_should, outer_tr1)
    bridge_vert_rings(bm, outer_tr1, outer_tr2)
    bridge_vert_rings(bm, outer_tr2, outer_nk_bot)
    bridge_vert_rings(bm, outer_nk_bot, outer_nk_top)

    # -------------------------------------------------------------
    # Inner Cavity Geometry (Matching quad topology)
    # -------------------------------------------------------------
    inner_nk_top = [bm.verts.new(v) for v in generate_profile_ring(inner_neck_radius, inner_neck_radius, neck_height, neck_height, 1.0)]
    inner_nk_bot = [bm.verts.new(v) for v in generate_profile_ring(inner_radius, inner_neck_radius, shoulder_height, neck_start, 1.0)]
    inner_tr2 = [bm.verts.new(v) for v in generate_profile_ring(inner_radius, inner_neck_radius, shoulder_height, neck_start, 0.67)]
    inner_tr1 = [bm.verts.new(v) for v in generate_profile_ring(inner_radius, inner_neck_radius, shoulder_height, neck_start, 0.33)]
    inner_should = [bm.verts.new(v) for v in generate_profile_ring(inner_radius, inner_radius, shoulder_height, shoulder_height, 0.0)]
    inner_b_base = [bm.verts.new(v) for v in generate_profile_ring(inner_radius, inner_radius, base_thickness, base_thickness, 0.0)]
    
    # Faces for rim lip & inner cavity
    bridge_vert_rings(bm, outer_nk_top, inner_nk_top) # Top lip
    bridge_vert_rings(bm, inner_nk_top, inner_nk_bot)
    bridge_vert_rings(bm, inner_nk_bot, inner_tr2)
    bridge_vert_rings(bm, inner_tr2, inner_tr1)
    bridge_vert_rings(bm, inner_tr1, inner_should)
    bridge_vert_rings(bm, inner_should, inner_b_base)
    bm.faces.new(inner_b_base) # Inner cavity bottom face

    bm.to_mesh(mesh)
    bm.free()

    # Recalculate normals to ensure clean outward/inward orientation
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Add Bevel modifier to catch sharp corner highlights cleanly
    bevel_mod = obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.012
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    glass_mat = create_brown_glass_material()
    obj.data.materials.append(glass_mat)
    
    return obj

def build_flat_disc_lid():
    """Build the dark flat disc lid fitting snugly on top of the jar neck."""
    mesh = bpy.data.meshes.new("LidMesh")
    obj = bpy.data.objects.new("Lid", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    lid_radius = 0.48
    lid_thickness = 0.10
    lid_z_bottom = 2.17
    lid_z_top = lid_z_bottom + lid_thickness
    segments = 36

    # Top & Bottom main disc circles
    b_verts = [bm.verts.new((lid_radius * math.cos(i * 2 * math.pi / segments),
                             lid_radius * math.sin(i * 2 * math.pi / segments),
                             lid_z_bottom)) for i in range(segments)]
    
    t_verts = [bm.verts.new((lid_radius * math.cos(i * 2 * math.pi / segments),
                             lid_radius * math.sin(i * 2 * math.pi / segments),
                             lid_z_top)) for i in range(segments)]

    # Cap faces
    bm.faces.new(reversed(b_verts))
    bm.faces.new(t_verts)

    # Outer cylindrical wall
    for i in range(segments):
        bm.faces.new([
            b_verts[i],
            b_verts[(i + 1) % segments],
            t_verts[(i + 1) % segments],
            t_verts[i]
        ])

    # Inner plug fitting inside the neck cavity
    plug_radius = 0.38
    plug_depth = 0.06
    p_b_verts = [bm.verts.new((plug_radius * math.cos(i * 2 * math.pi / segments),
                               plug_radius * math.sin(i * 2 * math.pi / segments),
                               lid_z_bottom - plug_depth)) for i in range(segments)]
    p_t_verts = [bm.verts.new((plug_radius * math.cos(i * 2 * math.pi / segments),
                               plug_radius * math.sin(i * 2 * math.pi / segments),
                               lid_z_bottom)) for i in range(segments)]

    bm.faces.new(reversed(p_b_verts))
    for i in range(segments):
        bm.faces.new([
            p_b_verts[i],
            p_b_verts[(i + 1) % segments],
            p_t_verts[(i + 1) % segments],
            p_t_verts[i]
        ])

    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    for p in mesh.polygons:
        p.use_smooth = True

    bevel_mod = obj.modifiers.new(name="LidBevel", type='BEVEL')
    bevel_mod.width = 0.008
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(45)

    lid_mat = create_dark_lid_material()
    obj.data.materials.append(lid_mat)

    return obj

def main():
    clear_scene()
    
    jar = build_hexagonal_jar()
    lid = build_flat_disc_lid()

    lid.parent = jar

    bpy.context.view_layer.objects.active = jar
    jar.select_set(True)
    lid.select_set(True)

if __name__ == "__main__":
    main()
