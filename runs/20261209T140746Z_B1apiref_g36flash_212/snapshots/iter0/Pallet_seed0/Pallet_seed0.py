import bpy
import bmesh
import mathutils
import math
import random

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def add_box(bm, center, size):
    """Adds a 6-sided rectangular prism box to the bmesh."""
    dx, dy, dz = size
    cx, cy, cz = center
    
    v0 = bm.verts.new((cx - dx/2, cy - dy/2, cz - dz/2))
    v1 = bm.verts.new((cx + dx/2, cy - dy/2, cz - dz/2))
    v2 = bm.verts.new((cx + dx/2, cy + dy/2, cz - dz/2))
    v3 = bm.verts.new((cx - dx/2, cy + dy/2, cz - dz/2))
    v4 = bm.verts.new((cx - dx/2, cy - dy/2, cz + dz/2))
    v5 = bm.verts.new((cx + dx/2, cy - dy/2, cz + dz/2))
    v6 = bm.verts.new((cx + dx/2, cy + dy/2, cz + dz/2))
    v7 = bm.verts.new((cx - dx/2, cy + dy/2, cz + dz/2))
    
    bm.faces.new((v0, v3, v2, v1))  # Bottom
    bm.faces.new((v4, v5, v6, v7))  # Top
    bm.faces.new((v0, v1, v5, v4))  # Front
    bm.faces.new((v2, v3, v7, v6))  # Back
    bm.faces.new((v0, v4, v7, v3))  # Left
    bm.faces.new((v1, v2, v6, v5))  # Right

def add_cylinder(bm, center, radius, depth, segments=8):
    """Adds a vertical cylinder (e.g. for nail head details)."""
    cx, cy, cz = center
    top_verts = []
    bot_verts = []
    z_bot = cz - depth / 2.0
    z_top = cz + depth / 2.0
    
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        x = cx + radius * math.cos(angle)
        y = cy + radius * math.sin(angle)
        bot_verts.append(bm.verts.new((x, y, z_bot)))
        top_verts.append(bm.verts.new((x, y, z_top)))
        
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]))
        
    bm.faces.new(reversed(top_verts))
    bm.faces.new(bot_verts)

def build_pallet():
    random.seed(42)
    bm = bmesh.new()
    
    # Standard Pallet Parameters (in meters)
    PALLET_W = 1.0     # Total Width along X
    PALLET_L = 1.2     # Total Length along Y
    THICKNESS = 0.022  # Plank thickness (22mm)
    BLOCK_H = 0.078    # Block height (78mm)
    BLOCK_W = 0.10     # Block width along X
    BLOCK_L = 0.14     # Block length along Y
    
    x_positions = [-0.43, 0.0, 0.43]
    y_positions = [-0.53, 0.0, 0.53]
    
    # 1. Bottom Deckboards (3 boards running parallel along Y)
    z_bottom_board = THICKNESS / 2.0
    for x in x_positions:
        add_box(bm, (x, 0.0, z_bottom_board), (0.14, PALLET_L, THICKNESS))
        
    # 2. Solid Block Feet (3x3 grid of 9 blocks creating 4-way entry)
    z_block = THICKNESS + BLOCK_H / 2.0
    for x in x_positions:
        for y in y_positions:
            add_box(bm, (x, y, z_block), (BLOCK_W, BLOCK_L, BLOCK_H))
            
    # 3. Stringer / Runner Boards (3 perpendicular boards running along X on top of blocks)
    z_stringer = THICKNESS + BLOCK_H + THICKNESS / 2.0
    for y in y_positions:
        add_box(bm, (0.0, y, z_stringer), (PALLET_W, 0.14, THICKNESS))
        
    # 4. Top Deckboards (7 planks running along Y across stringers)
    z_top_board = THICKNESS + BLOCK_H + THICKNESS + THICKNESS / 2.0
    top_boards_x = [
        (-0.43, 0.14),
        (-0.286, 0.10),
        (-0.143, 0.10),
        (0.0, 0.10),
        (0.143, 0.10),
        (0.286, 0.10),
        (0.43, 0.14)
    ]
    for px, pw in top_boards_x:
        add_box(bm, (px, 0.0, z_top_board), (pw, PALLET_L, THICKNESS))
        
    # 5. Fasteners / Recessed Metallic Nails on Top Deckboards
    z_nail_top = z_top_board + THICKNESS / 2.0 - 0.001
    for px, pw in top_boards_x:
        for y in y_positions:
            offsets = [-pw * 0.25, pw * 0.25]
            for nx in offsets:
                nail_pos = (px + nx, y + (random.random() - 0.5) * 0.006, z_nail_top)
                add_cylinder(bm, nail_pos, radius=0.0035, depth=0.003, segments=8)
                
    # 6. Fasteners on Bottom Deckboards
    z_nail_bot = 0.001
    for x in x_positions:
        for y in y_positions:
            for ny in [-0.04, 0.04]:
                nail_pos = (x + (random.random() - 0.5) * 0.006, y + ny, z_nail_bot)
                add_cylinder(bm, nail_pos, radius=0.0035, depth=0.003, segments=8)
                
    # Recalculate Normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Subtle organic vertex perturbation for realistic rough wood edges
    for v in bm.verts:
        v.co.x += (random.random() - 0.5) * 0.0004
        v.co.y += (random.random() - 0.5) * 0.0004
        v.co.z += (random.random() - 0.5) * 0.0004
        
    # Mesh and Object instantiation
    mesh = bpy.data.meshes.new("PalletMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("WoodenPallet", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Edge bevel modifier for smooth edge chamfering
    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)
    
    bpy.ops.object.shade_smooth()
    return obj

if __name__ == "__main__":
    reset_scene()
    build_pallet()