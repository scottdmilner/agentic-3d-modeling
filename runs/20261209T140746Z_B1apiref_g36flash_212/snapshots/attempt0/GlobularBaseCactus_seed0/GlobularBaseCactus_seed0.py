import bpy
import bmesh
import math
from mathutils import Vector

def setup_scene():
    # Clear existing objects
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    # Clear unattached data
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)
            
    # Reset 3D cursor
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_globular_cactus():
    # Parameters for the globular cactus geometry
    num_ribs = 13
    u_segments = num_ribs * 16   # Resolution around Z axis (192)
    v_segments = 80              # Vertical resolution from base to top
    
    base_radius = 1.1
    height_scale = 1.25
    twist_amount = 0.35          # Helical twist along vertical axis
    rib_depth = 0.22             # Depth of lobed vertical ribs
    
    # Create new mesh and bmesh container
    mesh = bpy.data.meshes.new("GlobularCactus_Mesh")
    bm = bmesh.new()
    
    grid_verts = []
    
    # Generate vertex grid
    for j in range(v_segments + 1):
        # Latitudinal factor: v ranges from -pi/2 (bottom) to +pi/2 (top)
        v_frac = j / v_segments
        v = -math.pi / 2.0 + math.pi * v_frac
        
        row_verts = []
        
        if j == 0:
            # Bottom pole vertex
            z_bottom = -height_scale * 0.95
            vert = bm.verts.new(Vector((0.0, 0.0, z_bottom)))
            grid_verts.append([vert])
            continue
        elif j == v_segments:
            # Top pole (apex depression)
            z_top = height_scale * 0.82
            vert = bm.verts.new(Vector((0.0, 0.0, z_top)))
            grid_verts.append([vert])
            continue
        
        # Ovoid profile (melon / globe envelope curve)
        # cos(v)^0.65 gives a plump barrel shape with slightly flattened ends
        ovoid_profile = math.pow(max(0.0, math.cos(v)), 0.65)
        
        # Apical notch/depression near the top pole
        apex_dip = 0.22 * math.exp(-math.pow((v - 1.1) / 0.4, 2.0))
        
        # Z coordinate with apex indentation
        z = height_scale * math.sin(v) - apex_dip
        
        # Vertical rib lobing / wave along ribs (subtle organic swell)
        vertical_lobe = 1.0 + 0.03 * math.cos(18.0 * v)
        
        for i in range(u_segments):
            # Longitudinal factor: u ranges from 0 to 2*pi
            u_frac = i / u_segments
            u = 2.0 * math.pi * u_frac
            
            # Helical spiral/twist around Z
            twist = twist_amount * math.sin(v)
            angle = u * num_ribs + twist
            
            # Rib shape profile: rounded lobed crests with deep valleys
            rib_shape = math.cos(angle) + 0.28 * math.cos(2.0 * angle) - 0.08 * math.cos(3.0 * angle)
            
            # Calculate total radius at this (u, v) node
            r = base_radius * ovoid_profile * (1.0 + rib_depth * rib_shape) * vertical_lobe
            
            x = r * math.cos(u)
            y = r * math.sin(u)
            
            vert = bm.verts.new(Vector((x, y, z)))
            row_verts.append(vert)
            
        grid_verts.append(row_verts)

    # Build faces for main body quad mesh
    for j in range(1, v_segments - 1):
        row_curr = grid_verts[j]
        row_next = grid_verts[j + 1]
        
        for i in range(u_segments):
            i_next = (i + 1) % u_segments
            
            v1 = row_curr[i]
            v2 = row_curr[i_next]
            v3 = row_next[i_next]
            v4 = row_next[i]
            
            bm.faces.new((v1, v2, v3, v4))
            
    # Connect bottom pole fan
    bottom_pole = grid_verts[0][0]
    first_row = grid_verts[1]
    for i in range(u_segments):
        i_next = (i + 1) % u_segments
        bm.faces.new((bottom_pole, first_row[i_next], first_row[i]))
        
    # Connect top pole fan
    top_pole = grid_verts[v_segments][0]
    last_row = grid_verts[v_segments - 1]
    for i in range(u_segments):
        i_next = (i + 1) % u_segments
        bm.faces.new((top_pole, last_row[i], last_row[i_next]))

    # Finalize bmesh topology and normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    
    # Create object and place at origin
    cactus_obj = bpy.data.objects.new("GlobularCactus", mesh)
    cactus_obj.location = (0, 0, 0)
    bpy.context.collection.objects.link(cactus_obj)
    
    # Set active object
    bpy.context.view_layer.objects.active = cactus_obj
    cactus_obj.select_set(True)
    
    # Enable smooth shading on all faces
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Add Subdivision Surface Modifier for pristine smooth organic geometry
    subsurf_mod = cactus_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 2
    
    # Apply crisp white matte material for base mesh presentation
    mat = bpy.data.materials.new(name="BaseMesh_White")
    mat.use_nodes = True
    
    # Configure Principled BSDF socket defaults directly
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.92, 0.92, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.4
        
    cactus_obj.data.materials.append(mat)
    
    return cactus_obj

def main():
    setup_scene()
    create_globular_cactus()

if __name__ == "__main__":
    main()