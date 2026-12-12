import bpy
import bmesh
import math
from mathutils import Vector

def clean_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def add_box(bm, center, size):
    """Adds a rectangular box with specified center (x,y,z) and size (dx,dy,dz) to bmesh."""
    half = Vector(size) * 0.5
    cx, cy, cz = center
    
    vx = [cx - half.x, cx + half.x]
    vy = [cy - half.y, cy + half.y]
    vz = [cz - half.z, cz + half.z]
    
    verts = [
        bm.verts.new((vx[0], vy[0], vz[0])),
        bm.verts.new((vx[1], vy[0], vz[0])),
        bm.verts.new((vx[1], vy[1], vz[0])),
        bm.verts.new((vx[0], vy[1], vz[0])),
        bm.verts.new((vx[0], vy[0], vz[1])),
        bm.verts.new((vx[1], vy[0], vz[1])),
        bm.verts.new((vx[1], vy[1], vz[1])),
        bm.verts.new((vx[0], vy[1], vz[1])),
    ]
    
    faces = [
        bm.faces.new([verts[0], verts[3], verts[2], verts[1]]), # Bottom (-Z)
        bm.faces.new([verts[4], verts[5], verts[6], verts[7]]), # Top (+Z)
        bm.faces.new([verts[0], verts[1], verts[5], verts[4]]), # Front (-Y)
        bm.faces.new([verts[2], verts[3], verts[7], verts[6]]), # Back (+Y)
        bm.faces.new([verts[0], verts[4], verts[7], verts[3]]), # Left (-X)
        bm.faces.new([verts[1], verts[2], verts[6], verts[5]]), # Right (+X)
    ]
    return verts, faces

def add_cylinder(bm, center, radius, height, axis='Z', segments=16):
    """Adds a cylinder centered at 'center' along specified axis to bmesh."""
    cx, cy, cz = center
    half_h = height * 0.5
    
    bot_verts = []
    top_verts = []
    
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle) * radius
        sin_a = math.sin(angle) * radius
        
        if axis == 'Z':
            p_bot = Vector((cx + cos_a, cy + sin_a, cz - half_h))
            p_top = Vector((cx + cos_a, cy + sin_a, cz + half_h))
        elif axis == 'Y':
            p_bot = Vector((cx + cos_a, cy - half_h, cz + sin_a))
            p_top = Vector((cx + cos_a, cy + half_h, cz + sin_a))
        elif axis == 'X':
            p_bot = Vector((cx - half_h, cy + cos_a, cz + sin_a))
            p_top = Vector((cx + half_h, cy + cos_a, cz + sin_a))
            
        bot_verts.append(bm.verts.new(p_bot))
        top_verts.append(bm.verts.new(p_top))
        
    faces = []
    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
        f.smooth = True
        faces.append(f)
        
    f_bot = bm.faces.new(list(reversed(bot_verts)))
    f_top = bm.faces.new(top_verts)
    f_bot.smooth = False
    f_top.smooth = False
    faces.extend([f_bot, f_top])
    
    return bot_verts + top_verts, faces

def build_cabinet():
    clean_scene()
    
    bm = bmesh.new()

    # ---------------------------------------------------------
    # 1. BASE / PLINTH ASSEMBLY
    # ---------------------------------------------------------
    # Feet / base block foundation
    add_box(bm, center=(0, 0, 0.02), size=(0.56, 0.44, 0.04))
    # Stepped plinth moulding
    add_box(bm, center=(0, 0, 0.06), size=(0.54, 0.42, 0.04))
    add_box(bm, center=(0, 0, 0.09), size=(0.55, 0.43, 0.02))

    # ---------------------------------------------------------
    # 2. CARCASE / MAIN BODY (Z: 0.10 to 1.70 m)
    # ---------------------------------------------------------
    # Left Wall
    add_box(bm, center=(-0.245, 0.0, 0.90), size=(0.03, 0.40, 1.60))
    # Right Wall
    add_box(bm, center=(0.245, 0.0, 0.90), size=(0.03, 0.40, 1.60))
    # Bottom Horizontal Board
    add_box(bm, center=(0.0, 0.0, 0.115), size=(0.46, 0.40, 0.03))
    # Top Horizontal Board
    add_box(bm, center=(0.0, 0.0, 1.685), size=(0.46, 0.40, 0.03))
    # Back Enclosing Panel
    add_box(bm, center=(0.0, 0.19, 0.90), size=(0.50, 0.018, 1.60))

    # Internal Storage Shelves
    shelf_z_positions = [0.50, 0.90, 1.30]
    for sz in shelf_z_positions:
        add_box(bm, center=(0.0, 0.01, sz), size=(0.458, 0.36, 0.02))

    # Side Recessed Panel Architectural Trims
    add_box(bm, center=(-0.261, 0.0, 0.90), size=(0.005, 0.28, 1.40))
    add_box(bm, center=(0.261, 0.0, 0.90), size=(0.005, 0.28, 1.40))

    # ---------------------------------------------------------
    # 3. TOP CROWN MOLDING CANOPY (Z: 1.70 to 1.88 m)
    # ---------------------------------------------------------
    add_box(bm, center=(0.0, 0.0, 1.715), size=(0.54, 0.43, 0.03))
    add_box(bm, center=(0.0, 0.0, 1.745), size=(0.57, 0.45, 0.03))
    add_box(bm, center=(0.0, 0.0, 1.780), size=(0.60, 0.47, 0.04))
    add_box(bm, center=(0.0, 0.0, 1.810), size=(0.62, 0.48, 0.02))

    # ---------------------------------------------------------
    # 4. SINGLE FRONT DOOR ASSEMBLY
    # ---------------------------------------------------------
    door_y = -0.205
    door_height = 1.55
    door_center_z = 0.90
    
    # Door Outer Frame Stiles (Vertical)
    add_box(bm, center=(-0.1975, door_y, door_center_z), size=(0.065, 0.022, door_height))
    add_box(bm, center=(0.1975, door_y, door_center_z), size=(0.065, 0.022, door_height))
    
    # Door Outer Frame Rails (Horizontal)
    add_box(bm, center=(0.0, door_y, 1.6375), size=(0.33, 0.022, 0.075))
    add_box(bm, center=(0.0, door_y, 0.1625), size=(0.33, 0.022, 0.075))
    add_box(bm, center=(0.0, door_y, 0.825), size=(0.33, 0.022, 0.065))

    # Door Inset Panels (Upper & Lower Fields)
    # Upper Panel
    add_box(bm, center=(0.0, door_y + 0.005, 1.23125), size=(0.33, 0.010, 0.7375)) # Recessed backing
    add_box(bm, center=(0.0, door_y - 0.004, 1.23125), size=(0.27, 0.016, 0.6775)) # Raised field
    add_box(bm, center=(0.0, door_y - 0.008, 1.23125), size=(0.24, 0.012, 0.6475)) # Decorative inner bevel tier

    # Lower Panel
    add_box(bm, center=(0.0, door_y + 0.005, 0.49375), size=(0.33, 0.010, 0.5975)) # Recessed backing
    add_box(bm, center=(0.0, door_y - 0.004, 0.49375), size=(0.27, 0.016, 0.5375)) # Raised field
    add_box(bm, center=(0.0, door_y - 0.008, 0.49375), size=(0.24, 0.012, 0.5075)) # Decorative inner bevel tier

    # ---------------------------------------------------------
    # 5. HARDWARE (HANDLE & HINGES)
    # ---------------------------------------------------------
    handle_x = 0.18
    handle_z = 0.90
    handle_y = door_y - 0.012

    # Door Handle Escutcheon Backplate
    add_box(bm, center=(handle_x, handle_y, handle_z), size=(0.022, 0.004, 0.18))
    
    # Handle Standoff Mounts
    add_cylinder(bm, center=(handle_x, handle_y - 0.008, handle_z + 0.06), radius=0.005, height=0.016, axis='Y', segments=12)
    add_cylinder(bm, center=(handle_x, handle_y - 0.008, handle_z - 0.06), radius=0.005, height=0.016, axis='Y', segments=12)

    # Main Vertical Handle Pull Bar
    add_cylinder(bm, center=(handle_x, handle_y - 0.018, handle_z), radius=0.007, height=0.18, axis='Z', segments=16)
    # Handle Decorative End Caps
    add_cylinder(bm, center=(handle_x, handle_y - 0.018, handle_z + 0.095), radius=0.009, height=0.010, axis='Z', segments=12)
    add_cylinder(bm, center=(handle_x, handle_y - 0.018, handle_z - 0.095), radius=0.009, height=0.010, axis='Z', segments=12)

    # Decorative Keyhole Plate below handle
    add_box(bm, center=(handle_x, handle_y + 0.002, handle_z - 0.15), size=(0.018, 0.003, 0.035))

    # Cabinet Door Hinges on Left Edge
    hinge_x = -0.235
    hinge_y = door_y + 0.002
    for hz in [0.30, 0.90, 1.50]:
        add_cylinder(bm, center=(hinge_x, hinge_y, hz), radius=0.0055, height=0.05, axis='Z', segments=12)
        add_box(bm, center=(hinge_x + 0.005, hinge_y + 0.004, hz), size=(0.010, 0.010, 0.035))

    # Update normals and convert to mesh object
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("Tall_Cabinet_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    cabinet_obj = bpy.data.objects.new("Tall_Single_Door_Cabinet", mesh)
    bpy.context.collection.objects.link(cabinet_obj)

    # Apply Bevel modifier for clean highlights on sharp architectural edges
    bevel_mod = cabinet_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 2

build_cabinet()
