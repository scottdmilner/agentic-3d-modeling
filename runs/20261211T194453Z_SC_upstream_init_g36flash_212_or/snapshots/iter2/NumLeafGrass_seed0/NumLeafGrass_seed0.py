import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear all objects and materials from the current scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)

def create_dark_green_material():
    """Create a stylized low-poly dark green material."""
    mat = bpy.data.materials.new(name="DarkGreen_LowPoly")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.012, 0.09, 0.025, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.45
        bsdf.inputs['Specular IOR Level'].default_value = 0.25
        
    return mat

def build_leaflet_bmesh(bm, scale=1.0):
    """Creates a rounded heart-shaped (obcordate) clover leaflet."""
    verts_data = [
        Vector((0.0, 0.0, 0.0)),        # 0: Base / petiole junction
        Vector((-0.18, 0.18, 0.02)),    # 1: Lower left curve
        Vector((-0.36, 0.42, 0.04)),    # 2: Mid left outer
        Vector((-0.38, 0.65, 0.05)),    # 3: Upper left outer
        Vector((-0.22, 0.85, 0.04)),    # 4: Left lobe peak
        Vector((-0.08, 0.88, 0.02)),    # 5: Inner left notch
        Vector((0.0, 0.74, -0.02)),     # 6: Center top notch
        Vector((0.08, 0.88, 0.02)),     # 7: Inner right notch
        Vector((0.22, 0.85, 0.04)),     # 8: Right lobe peak
        Vector((0.38, 0.65, 0.05)),     # 9: Upper right outer
        Vector((0.36, 0.42, 0.04)),     # 10: Mid right outer
        Vector((0.18, 0.18, 0.02)),     # 11: Lower right curve
        Vector((0.0, 0.42, -0.03)),     # 12: Central crease center
    ]
    
    new_verts = [bm.verts.new(v * scale) for v in verts_data]
    
    faces_indices = [
        (0, 1, 12),
        (1, 2, 12),
        (2, 3, 12),
        (3, 4, 12),
        (4, 5, 12),
        (5, 6, 12),
        (0, 12, 11),
        (12, 11, 10),
        (12, 10, 9),
        (12, 9, 8),
        (12, 8, 7),
        (12, 7, 6),
    ]
    
    for f_idx in faces_indices:
        bm.faces.new([new_verts[i] for i in f_idx])
        
    return new_verts

def build_clover_plant():
    clear_scene()
    
    bm = bmesh.new()
    
    # Stem specs
    stem_height = 1.8
    segments = 16
    sides = 8
    radius_bottom = 0.03
    radius_top = 0.016
    
    # Build single upright cylindrical stem with a gentle natural curve
    stem_rings = []
    for i in range(segments + 1):
        t = i / float(segments)
        
        # Subtle organic curve
        cx = math.sin(t * math.pi) * 0.07
        cy = (1.0 - math.cos(t * math.pi * 0.5)) * 0.04
        cz = t * stem_height
        
        center = Vector((cx, cy, cz))
        radius = radius_bottom * (1.0 - t) + radius_top * t
        
        # Compute local frame
        if i < segments:
            t_next = (i + 1) / float(segments)
            cx_n = math.sin(t_next * math.pi) * 0.07
            cy_n = (1.0 - math.cos(t_next * math.pi * 0.5)) * 0.04
            cz_n = t_next * stem_height
            tangent = (Vector((cx_n, cy_n, cz_n)) - center).normalized()
        else:
            tangent = Vector((0.0, 0.0, 1.0))
            
        up = Vector((0.0, 0.0, 1.0))
        if abs(tangent.dot(up)) > 0.95:
            up = Vector((0.0, 1.0, 0.0))
        right = tangent.cross(up).normalized()
        normal = right.cross(tangent).normalized()
        
        ring = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            offset = right * (math.cos(angle) * radius) + normal * (math.sin(angle) * radius)
            v = bm.verts.new(center + offset)
            ring.append(v)
        stem_rings.append(ring)
        
    # Stem tube faces
    for i in range(segments):
        r1 = stem_rings[i]
        r2 = stem_rings[i+1]
        for s in range(sides):
            sn = (s + 1) % sides
            bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])
            
    # Bottom cap
    bm.faces.new(reversed(stem_rings[0]))
    
    # Apex position at top of stem
    apex_center = Vector((0.0, 0.0, 0.0))
    for v in stem_rings[-1]:
        apex_center += v.co
    apex_center /= len(stem_rings[-1])
    
    # Generate top radial cluster of 3 leaflets
    num_leaflets = 3
    leaf_scale = 0.8
    
    for k in range(num_leaflets):
        angle = k * (2.0 * math.pi / num_leaflets) + (math.pi / 6.0)
        
        l_bm = bmesh.new()
        build_leaflet_bmesh(l_bm, scale=leaf_scale)
        
        # Orient leaflet: cup slightly upward (+X tilt) and rotate radially around Z
        tilt_up = 0.22
        mat_transform = Matrix.Rotation(angle, 4, 'Z') @ Matrix.Rotation(tilt_up, 4, 'X')
        
        for v in l_bm.verts:
            v.co = mat_transform @ v.co + apex_center
            
        l_bm.to_mesh(bpy.data.meshes.new("temp_leaf"))
        bm.from_mesh(bpy.data.meshes.get("temp_leaf"))
        bpy.data.meshes.remove(bpy.data.meshes.get("temp_leaf"))
        l_bm.free()

    # Finalize mesh
    mesh = bpy.data.meshes.new("CloverPlant_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    # Flat shading for clear low-poly facets
    for poly in mesh.polygons:
        poly.use_smooth = False
        
    plant_obj = bpy.data.objects.new("CloverPlant", mesh)
    bpy.context.collection.objects.link(plant_obj)
    
    # Assign material
    dark_green_mat = create_dark_green_material()
    plant_obj.data.materials.append(dark_green_mat)
    
    # Set active object
    bpy.ops.object.select_all(action='DESELECT')
    plant_obj.select_set(True)
    bpy.context.view_layer.objects.active = plant_obj

build_clover_plant()