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
    
    # Clear default nodes
    nodes.clear()
    
    # Output & Principled BSDF
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Set properties for amber/brown glass
    # Base Color: Warm amber brown
    bsdf.inputs['Base Color'].default_value = (0.35, 0.18, 0.06, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.08
    bsdf.inputs['IOR'].default_value = 1.52
    
    # Set Transmission (handles Blender 4.0+ 'Transmission Weight' vs older 'Transmission')
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.88
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.88
        
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    
    # Enable transparency options for viewport/render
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
    
    # Dark charcoal / near-black color
    bsdf.inputs['Base Color'].default_value = (0.03, 0.03, 0.035, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.35
    
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def build_hexagonal_jar():
    """Build the tall hexagonal glass jar body with internal cavity."""
    mesh = bpy.data.meshes.new("HexJarMesh")
    obj = bpy.data.objects.new("HexJar", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Dimensions
    radius = 0.65
    height = 2.2
    shoulder_height = 1.85
    neck_start = 1.98
    neck_height = 2.15
    neck_radius = 0.45
    wall_thickness = 0.06
    base_thickness = 0.12
    
    num_sides = 6
    
    # Helper to generate regular polygon vertices
    def hex_verts(r, z):
        return [
            Vector((r * math.cos(i * 2 * math.pi / num_sides),
                    r * math.sin(i * 2 * math.pi / num_sides),
                    z))
            for i in range(num_sides)
        ]

    # Helper to generate circular vertices for neck transition
    def circle_verts(r, z, count=24):
        return [
            Vector((r * math.cos(i * 2 * math.pi / count),
                    r * math.sin(i * 2 * math.pi / count),
                    z))
            for i in range(count)
        ]

    # 1. Outer Outer Bottom Rim & Base
    base_outer_ring = [bm.verts.new(v) for v in hex_verts(radius * 0.95, 0.0)]
    bm.faces.new(base_outer_ring) # Bottom face
    
    body_bottom_ring = [bm.verts.new(v) for v in hex_verts(radius, 0.08)]
    # Connect bottom bevel
    for i in range(num_sides):
        bm.faces.new([
            base_outer_ring[i],
            base_outer_ring[(i + 1) % num_sides],
            body_bottom_ring[(i + 1) % num_sides],
            body_bottom_ring[i]
        ])
        
    # 2. Main Hexagonal Body Wall
    shoulder_ring = [bm.verts.new(v) for v in hex_verts(radius, shoulder_height)]
    for i in range(num_sides):
        bm.faces.new([
            body_bottom_ring[i],
            body_bottom_ring[(i + 1) % num_sides],
            shoulder_ring[(i + 1) % num_sides],
            shoulder_ring[i]
        ])
        
    # 3. Hexagonal Shoulder to Round Neck Transition
    neck_ring = [bm.verts.new(v) for v in circle_verts(neck_radius, neck_start, 24)]
    
    # Loft shoulder hex (6 verts) to neck circle (24 verts) -> 4 circle verts per hex side
    for i in range(num_sides):
        h1 = shoulder_ring[i]
        h2 = shoulder_ring[(i + 1) % num_sides]
        
        c_start = i * 4
        c_verts_side = [neck_ring[(c_start + j) % 24] for j in range(5)]
        
        # Triangle fan / quad strip to transition 1 segment to 4 segments
        bm.faces.new([h1, h2, c_verts_side[2]])
        bm.faces.new([h1, c_verts_side[2], c_verts_side[1]])
        bm.faces.new([h1, c_verts_side[1], c_verts_side[0]])
        bm.faces.new([h2, c_verts_side[4], c_verts_side[3]])
        bm.faces.new([h2, c_verts_side[3], c_verts_side[2]])

    # 4. Vertical Neck Rim
    neck_top_ring = [bm.verts.new(v) for v in circle_verts(neck_radius, neck_height, 24)]
    for i in range(24):
        bm.faces.new([
            neck_ring[i],
            neck_ring[(i + 1) % 24],
            neck_top_ring[(i + 1) % 24],
            neck_top_ring[i]
        ])

    # 5. Inner Cavity Creation (Glass Thickness)
    inner_radius = radius - wall_thickness
    inner_neck_radius = neck_radius - wall_thickness
    
    inner_neck_top = [bm.verts.new(v) for v in circle_verts(inner_neck_radius, neck_height, 24)]
    # Rim top lip face
    for i in range(24):
        bm.faces.new([
            neck_top_ring[i],
            neck_top_ring[(i + 1) % 24],
            inner_neck_top[(i + 1) % 24],
            inner_neck_top[i]
        ])
        
    inner_neck_bottom = [bm.verts.new(v) for v in circle_verts(inner_neck_radius, neck_start, 24)]
    for i in range(24):
        bm.faces.new([
            inner_neck_top[(i + 1) % 24],
            inner_neck_top[i],
            inner_neck_bottom[i],
            inner_neck_bottom[(i + 1) % 24]
        ])
        
    inner_shoulder = [bm.verts.new(v) for v in hex_verts(inner_radius, shoulder_height)]
    for i in range(num_sides):
        h1 = inner_shoulder[i]
        h2 = inner_shoulder[(i + 1) % num_sides]
        c_start = i * 4
        c_verts_side = [inner_neck_bottom[(c_start + j) % 24] for j in range(5)]
        
        bm.faces.new([h2, h1, c_verts_side[2]])
        bm.faces.new([c_verts_side[2], h1, c_verts_side[1]])
        bm.faces.new([c_verts_side[1], h1, c_verts_side[0]])
        bm.faces.new([c_verts_side[4], h2, c_verts_side[3]])
        bm.faces.new([c_verts_side[3], h2, c_verts_side[2]])
        
    inner_base_ring = [bm.verts.new(v) for v in hex_verts(inner_radius, base_thickness)]
    for i in range(num_sides):
        bm.faces.new([
            inner_shoulder[(i + 1) % num_sides],
            inner_shoulder[i],
            inner_base_ring[i],
            inner_base_ring[(i + 1) % num_sides]
        ])
        
    # Inner bottom face
    bm.faces.new(reversed(inner_base_ring))

    bm.to_mesh(mesh)
    bm.free()

    # Recalculate normals
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Add subtle Bevel modifier to sharp hexagonal edges to catch highlights
    bevel_mod = obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.015
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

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

    lid_radius = 0.52
    lid_thickness = 0.12
    lid_z_bottom = 2.14
    lid_z_top = lid_z_bottom + lid_thickness
    segments = 48

    # Top & Bottom main circles
    b_verts = [bm.verts.new((lid_radius * math.cos(i * 2 * math.pi / segments),
                             lid_radius * math.sin(i * 2 * math.pi / segments),
                             lid_z_bottom)) for i in range(segments)]
    
    t_verts = [bm.verts.new((lid_radius * math.cos(i * 2 * math.pi / segments),
                             lid_radius * math.sin(i * 2 * math.pi / segments),
                             lid_z_top)) for i in range(segments)]

    # Top and bottom faces
    bm.faces.new(reversed(b_verts))
    bm.faces.new(t_verts)

    # Side wall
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

    # Recalculate normals
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Smooth shading & Bevel modifier for lid edges
    for p in mesh.polygons:
        p.use_smooth = True

    bevel_mod = obj.modifiers.new(name="LidBevel", type='BEVEL')
    bevel_mod.width = 0.008
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(45)

    # Assign dark lid material
    lid_mat = create_dark_lid_material()
    obj.data.materials.append(lid_mat)

    return obj

def main():
    clear_scene()
    
    # Build jar and lid
    jar = build_hexagonal_jar()
    lid = build_flat_disc_lid()

    # Parent lid to jar for clean assembly structure
    lid.parent = jar

    # Ensure jar is active object
    bpy.context.view_layer.objects.active = jar
    jar.select_set(True)
    lid.select_set(True)

if __name__ == "__main__":
    main()