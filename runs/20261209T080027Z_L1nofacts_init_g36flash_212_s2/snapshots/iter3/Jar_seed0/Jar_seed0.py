import bpy
import bmesh
import math
from mathutils import Vector, Matrix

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
    
    # Base Color: Warm amber brown
    bsdf.inputs['Base Color'].default_value = (0.35, 0.18, 0.06, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.08
    bsdf.inputs['IOR'].default_value = 1.52
    
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.88
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.88
        
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    
    mat.blend_method = 'BLEND' if hasattr(mat, 'blend_method') else 'AUTO'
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

def hex_ring_subdivided(radius, z, segments_per_side=4):
    """Generate vertices for a hexagon with subdivided straight edges for clean quad topology."""
    verts = []
    num_corners = 6
    for i in range(num_corners):
        angle1 = i * 2 * math.pi / num_corners
        angle2 = (i + 1) * 2 * math.pi / num_corners
        
        c1 = Vector((radius * math.cos(angle1), radius * math.sin(angle1), z))
        c2 = Vector((radius * math.cos(angle2), radius * math.sin(angle2), z))
        
        for s in range(segments_per_side):
            t = s / segments_per_side
            verts.append((1.0 - t) * c1 + t * c2)
    return verts

def circle_verts(radius, z, count=24):
    """Generate vertices for a circular cross-section."""
    return [
        Vector((radius * math.cos(i * 2 * math.pi / count),
                radius * math.sin(i * 2 * math.pi / count),
                z))
        for i in range(count)
    ]

def build_hexagonal_jar():
    """Build the tall hexagonal glass jar body with clean quad topology at the shoulder."""
    mesh = bpy.data.meshes.new("HexJarMesh")
    obj = bpy.data.objects.new("HexJar", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Key dimensions
    radius = 0.65
    shoulder_height = 1.85
    neck_start = 1.98
    neck_height = 2.15
    neck_radius = 0.45
    wall_thickness = 0.06
    base_thickness = 0.12
    segments = 24  # 6 sides * 4 subdivisions per side
    
    # Outer topology loops
    base_outer_verts = [bm.verts.new(v) for v in hex_ring_subdivided(radius * 0.95, 0.0, 4)]
    body_bottom_verts = [bm.verts.new(v) for v in hex_ring_subdivided(radius, 0.08, 4)]
    shoulder_verts = [bm.verts.new(v) for v in hex_ring_subdivided(radius, shoulder_height, 4)]
    neck_bottom_verts = [bm.verts.new(v) for v in circle_verts(neck_radius, neck_start, segments)]
    neck_top_verts = [bm.verts.new(v) for v in circle_verts(neck_radius, neck_height, segments)]
    
    # Outer faces
    bm.faces.new(base_outer_verts)
    
    def connect_ring_quads(ring1, ring2):
        for i in range(segments):
            bm.faces.new([
                ring1[i],
                ring1[(i + 1) % segments],
                ring2[(i + 1) % segments],
                ring2[i]
            ])

    connect_ring_quads(base_outer_verts, body_bottom_verts)
    connect_ring_quads(body_bottom_verts, shoulder_verts)
    # Smooth quad transition from hex shoulder to round neck (zero triangle pinching)
    connect_ring_quads(shoulder_verts, neck_bottom_verts)
    connect_ring_quads(neck_bottom_verts, neck_top_verts)
    
    # Inner topology loops (cavity wall)
    inner_radius = radius - wall_thickness
    inner_neck_radius = neck_radius - wall_thickness
    
    inner_neck_top = [bm.verts.new(v) for v in circle_verts(inner_neck_radius, neck_height, segments)]
    inner_neck_bottom = [bm.verts.new(v) for v in circle_verts(inner_neck_radius, neck_start, segments)]
    inner_shoulder = [bm.verts.new(v) for v in hex_ring_subdivided(inner_radius, shoulder_height, 4)]
    inner_base = [bm.verts.new(v) for v in hex_ring_subdivided(inner_radius, base_thickness, 4)]
    
    # Top rim lip face loop
    connect_ring_quads(neck_top_verts, inner_neck_top)
    
    # Inner cavity face loops
    connect_ring_quads(inner_neck_top, inner_neck_bottom)
    connect_ring_quads(inner_neck_bottom, inner_shoulder)
    connect_ring_quads(inner_shoulder, inner_base)
    
    # Inner floor cap
    bm.faces.new(reversed(inner_base))

    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading setup
    for p in mesh.polygons:
        p.use_smooth = True

    # Recalculate normals
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Bevel modifier for sharp hex vertical edges & rim highlights
    bevel_mod = obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.012
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    glass_mat = create_brown_glass_material()
    obj.data.materials.append(glass_mat)
    
    return obj

def build_flat_disc_lid():
    """Build the dark flat disc lid sitting on top of the jar."""
    mesh = bpy.data.meshes.new("LidMesh")
    obj = bpy.data.objects.new("Lid", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    lid_radius = 0.52
    lid_thickness = 0.12
    lid_z_bottom = 2.14
    lid_z_top = lid_z_bottom + lid_thickness
    segments = 48

    b_verts = [bm.verts.new((lid_radius * math.cos(i * 2 * math.pi / segments),
                             lid_radius * math.sin(i * 2 * math.pi / segments),
                             lid_z_bottom)) for i in range(segments)]
    
    t_verts = [bm.verts.new((lid_radius * math.cos(i * 2 * math.pi / segments),
                             lid_radius * math.sin(i * 2 * math.pi / segments),
                             lid_z_top)) for i in range(segments)]

    bm.faces.new(reversed(b_verts))
    bm.faces.new(t_verts)

    for i in range(segments):
        bm.faces.new([
            b_verts[i],
            b_verts[(i + 1) % segments],
            t_verts[(i + 1) % segments],
            t_verts[i]
        ])

    # Inner ridge/plug fitting inside jar neck
    plug_radius = 0.38
    plug_depth = 0.08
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

    for p in mesh.polygons:
        p.use_smooth = True

    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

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
