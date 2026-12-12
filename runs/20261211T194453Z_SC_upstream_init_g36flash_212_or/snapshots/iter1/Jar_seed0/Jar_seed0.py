import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    """Clear existing objects in the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_brown_glass_material():
    """Create a transparent brownish tinted glass material."""
    mat = bpy.data.materials.new(name="BrownishTintedGlass")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Warm amber / brownish tint
    bsdf.inputs['Base Color'].default_value = (0.42, 0.22, 0.08, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.05
    bsdf.inputs['IOR'].default_value = 1.52
    
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.85
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.85
        
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def create_dark_lid_material():
    """Create a dark matte/semi-matte charcoal lid material."""
    mat = bpy.data.materials.new(name="DarkLidMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Very dark charcoal black color
    bsdf.inputs['Base Color'].default_value = (0.015, 0.015, 0.018, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.45
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.0
        
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def hex_24_verts(r, z):
    """Generate 24 vertices along a regular hexagon perimeter for clean quad topology."""
    corners = [
        Vector((r * math.cos(i * math.pi / 3), r * math.sin(i * math.pi / 3), z))
        for i in range(6)
    ]
    verts = []
    for i in range(6):
        c1 = corners[i]
        c2 = corners[(i + 1) % 6]
        for j in range(4):
            t = j / 4.0
            verts.append(c1.lerp(c2, t))
    return verts

def circle_24_verts(r, z):
    """Generate 24 vertices along a circular perimeter."""
    return [
        Vector((r * math.cos(i * 2 * math.pi / 24), r * math.sin(i * 2 * math.pi / 24), z))
        for i in range(24)
    ]

def build_hexagonal_jar():
    """Build tall hexagonal glass jar with clean quad topology and solidify modifier."""
    mesh = bpy.data.meshes.new("HexJarMesh")
    obj = bpy.data.objects.new("HexJar", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Key profiles (all 24 verts each to allow 100% clean quad lofting)
    r_body = 0.68
    r_neck = 0.46
    
    loop_0 = [bm.verts.new(v) for v in hex_24_verts(r_body * 0.92, 0.0)]
    loop_1 = [bm.verts.new(v) for v in hex_24_verts(r_body, 0.08)]
    loop_2 = [bm.verts.new(v) for v in hex_24_verts(r_body, 1.75)]
    loop_3 = [bm.verts.new(v) for v in hex_24_verts(r_body * 0.82, 1.90)]
    loop_4 = [bm.verts.new(v) for v in circle_24_verts(r_neck, 2.02)]
    loop_5 = [bm.verts.new(v) for v in circle_24_verts(r_neck, 2.18)]
    
    # Bottom face
    bm.faces.new(reversed(loop_0))
    
    # Loft consecutive loops with quads
    loops = [loop_0, loop_1, loop_2, loop_3, loop_4, loop_5]
    for l_idx in range(len(loops) - 1):
        l_curr = loops[l_idx]
        l_next = loops[l_idx + 1]
        for i in range(24):
            bm.faces.new([
                l_curr[i],
                l_curr[(i + 1) % 24],
                l_next[(i + 1) % 24],
                l_next[i]
            ])

    bm.to_mesh(mesh)
    bm.free()

    # Recalculate normals
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Add Solidify modifier to create clean uniform glass walls
    solid_mod = obj.modifiers.new(name="GlassWalls", type='SOLIDIFY')
    solid_mod.thickness = 0.05
    solid_mod.offset = -1.0
    solid_mod.use_even_offset = True
    solid_mod.use_rim = True

    # Add Bevel modifier to smooth sharp hexagonal corners slightly
    bevel_mod = obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.012
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(30)

    # Assign glass material
    glass_mat = create_brown_glass_material()
    obj.data.materials.append(glass_mat)
    
    return obj

def build_flat_disc_lid():
    """Build the dark flat disc lid on top of the jar."""
    mesh = bpy.data.meshes.new("LidMesh")
    obj = bpy.data.objects.new("Lid", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    lid_radius = 0.49
    lid_thickness = 0.10
    lid_z_bottom = 2.16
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

    bm.to_mesh(mesh)
    bm.free()

    # Recalculate normals
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    for p in mesh.polygons:
        p.use_smooth = True

    bevel_mod = obj.modifiers.new(name="LidBevel", type='BEVEL')
    bevel_mod.width = 0.008
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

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