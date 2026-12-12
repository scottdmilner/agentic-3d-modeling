import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def top_surface_height(r_norm, theta):
    """Generates an organic concentric ridge pattern (zen garden / tree rings)."""
    # Subtle organic perturbation to radial distance based on angle
    distortion = (
        0.022 * math.sin(3 * theta) +
        0.014 * math.cos(5 * theta) +
        0.008 * math.sin(7 * theta)
    )
    r_eff = r_norm + distortion * math.sqrt(max(0.0, r_norm))
    
    # Smooth dome curvature profile for upper disc surface
    z_dome = 0.07 * (1.0 - r_norm**2)
    
    # Concentric ripple frequency (14 concentric rings)
    num_ripples = 14.0
    phase = num_ripples * 2.0 * math.pi * math.pow(max(0.0, r_eff), 0.92)
    
    # Zen-sand / wood-ring ridge cross section (asymmetric crests and troughs)
    ridge_shape = math.pow(0.5 + 0.5 * math.sin(phase), 1.3) - 0.35
    
    # Fade ridges smoothly near center and outer boundary
    fade = math.sin(r_norm * math.pi) ** 0.6 if r_norm <= 1.0 else 0.0
    z_ridge = 0.022 * ridge_shape * fade
    
    return z_dome + z_ridge

def create_upper_disc():
    mesh = bpy.data.meshes.new("UpperDiscMesh")
    obj = bpy.data.objects.new("UpperDisc", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    A, B = 1.6, 1.1  # Semi-major and semi-minor axes for upper disc
    num_rings = 100
    num_sectors = 120
    z_base = 0.08
    
    # Center vertex of top surface
    center_vert = bm.verts.new((0, 0, z_base + top_surface_height(0, 0)))
    
    ring_verts = []
    
    # Top surface concentric rings
    for i in range(1, num_rings + 1):
        r_norm = i / num_rings
        current_ring = []
        for j in range(num_sectors):
            theta = 2 * math.pi * j / num_sectors
            z_val = z_base + top_surface_height(r_norm, theta)
            x = A * r_norm * math.cos(theta)
            y = B * r_norm * math.sin(theta)
            v = bm.verts.new((x, y, z_val))
            current_ring.append(v)
        ring_verts.append(current_ring)
    
    # Connect top center fan
    for j in range(num_sectors):
        j_next = (j + 1) % num_sectors
        bm.faces.new([center_vert, ring_verts[0][j], ring_verts[0][j_next]])
        
    # Connect top surface quad rings
    for i in range(num_rings - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i+1]
        for j in range(num_sectors):
            j_next = (j + 1) % num_sectors
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            
    # Outer side rim & bevel profile going downward
    profile_steps = [
        (1.015,  0.06),   # Beveled top edge
        (1.025,  0.02),   # Side rim max width
        (1.005, -0.02),   # Lower edge chamfer
        (0.920, -0.035),  # Underside outer step
        (0.800, -0.025),  # Underside recessed socket ring
    ]
    
    prev_ring = ring_verts[-1]
    for r_mult, z_val in profile_steps:
        new_ring = []
        for j in range(num_sectors):
            theta = 2 * math.pi * j / num_sectors
            x = A * r_mult * math.cos(theta)
            y = B * r_mult * math.sin(theta)
            v = bm.verts.new((x, y, z_val))
            new_ring.append(v)
        
        for j in range(num_sectors):
            j_next = (j + 1) % num_sectors
            bm.faces.new([prev_ring[j], prev_ring[j_next], new_ring[j_next], new_ring[j]])
        
        prev_ring = new_ring
        
    # Close bottom recess cap
    bottom_center = bm.verts.new((0, 0, -0.025))
    for j in range(num_sectors):
        j_next = (j + 1) % num_sectors
        bm.faces.new([bottom_center, prev_ring[j_next], prev_ring[j]])
        
    bm.to_mesh(mesh)
    bm.free()
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def create_base_disc():
    mesh = bpy.data.meshes.new("BaseDiscMesh")
    obj = bpy.data.objects.new("BaseDisc", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    A_base, B_base = 1.38, 0.94  # Slightly smaller oval base
    num_sectors = 120
    
    # Profile curve defining the lower disc geometry from top to bottom
    profile = [
        (0.00,  0.000),  # Top surface center (meets upper disc bottom)
        (0.78,  0.000),  # Top flat interlock face
        (0.98, -0.030),  # Upper bevel edge
        (1.00, -0.080),  # Outer widest profile point
        (0.95, -0.150),  # Tapered body lower rim
        (0.88, -0.175),  # Bottom edge chamfer
        (0.75, -0.165),  # Recessed pedestal foot ring
        (0.00, -0.165)   # Bottom center cap
    ]
    
    ring_layers = []
    for r_fac, z in profile:
        if r_fac == 0.0:
            v_center = bm.verts.new((0, 0, z))
            ring_layers.append(v_center)
        else:
            layer = []
            for j in range(num_sectors):
                theta = 2 * math.pi * j / num_sectors
                x = A_base * r_fac * math.cos(theta)
                y = B_base * r_fac * math.sin(theta)
                v = bm.verts.new((x, y, z))
                layer.append(v)
            ring_layers.append(layer)
            
    # Connect top center fan
    for j in range(num_sectors):
        j_next = (j + 1) % num_sectors
        bm.faces.new([ring_layers[0], ring_layers[1][j], ring_layers[1][j_next]])
        
    # Connect body profile ring strips
    for i in range(1, len(profile) - 2):
        l1 = ring_layers[i]
        l2 = ring_layers[i+1]
        for j in range(num_sectors):
            j_next = (j + 1) % num_sectors
            bm.faces.new([l1[j], l1[j_next], l2[j_next], l2[j]])
            
    # Connect bottom center fan
    last_ring = ring_layers[-2]
    bot_center = ring_layers[-1]
    for j in range(num_sectors):
        j_next = (j + 1) % num_sectors
        bm.faces.new([bot_center, last_ring[j_next], last_ring[j]])
        
    bm.to_mesh(mesh)
    bm.free()
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def create_material(name, base_color, roughness):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = base_color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

def main():
    clear_scene()
    
    # Build geometry
    upper_disc = create_upper_disc()
    base_disc = create_base_disc()
    
    # Create materials for aesthetic visual distinction
    mat_cream = create_material("Light_Cream_Beige", (0.88, 0.83, 0.74, 1.0), roughness=0.35)
    mat_charcoal = create_material("Dark_Charcoal", (0.05, 0.05, 0.06, 1.0), roughness=0.55)
    
    upper_disc.data.materials.append(mat_cream)
    base_disc.data.materials.append(mat_charcoal)
    
    # Deselect all and keep both parts in scene origin
    bpy.ops.object.select_all(action='DESELECT')
    upper_disc.select_set(True)
    base_disc.select_set(True)
    bpy.context.view_layer.objects.active = upper_disc

main()