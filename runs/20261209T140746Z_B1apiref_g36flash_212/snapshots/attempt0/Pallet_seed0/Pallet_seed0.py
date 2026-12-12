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

def build_pallet():
    random.seed(101)
    bm = bmesh.new()

    # Standard Pallet Dimensions (meters)
    PALLET_W = 1.0   # Width along X
    PALLET_L = 1.2   # Length along Y
    THICKNESS = 0.022 # 22 mm board thickness
    BLOCK_H = 0.078   # 78 mm block height
    BLOCK_W = 0.10    # 100 mm block width
    BLOCK_L = 0.12    # 120 mm block length

    # Helper to build de-formable wood planks
    def add_board(center, size, subdiv_y=6, warp=0.001):
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res['verts']
        sx, sy, sz = size
        for v in verts:
            v.co.x *= sx
            v.co.y *= sy
            v.co.z *= sz

        if subdiv_y > 0:
            long_edges = [e for e in bm.edges if any(v in verts for v in e.verts) and abs(e.vector.y) > sy * 0.5]
            if long_edges:
                bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=subdiv_y)

        # Apply subtle organic warp/roughness to wood grain
        for v in verts:
            if warp > 0:
                v.co.x += (random.random() - 0.5) * warp * 0.4
                v.co.y += (random.random() - 0.5) * warp * 0.4
                v.co.z += (random.random() - 0.5) * warp
            v.co += mathutils.Vector(center)
        return verts

    # 1. Bottom Deckboards (3 longitudinal boards running along Y)
    x_blocks = [-0.45, 0.0, 0.45]
    y_blocks = [-0.54, 0.0, 0.54]

    for x in x_blocks:
        add_board((x, 0.0, THICKNESS / 2.0), (0.12, PALLET_L, THICKNESS), subdiv_y=8, warp=0.0008)

    # 2. Solid Block Feet (9 blocks in a 3x3 grid providing 4-way entry)
    block_z = THICKNESS + BLOCK_H / 2.0
    for bx in x_blocks:
        for by in y_blocks:
            res = bmesh.ops.create_cube(bm, size=1.0)
            verts = res['verts']
            for v in verts:
                v.co.x *= BLOCK_W
                v.co.y *= BLOCK_L
                v.co.z *= BLOCK_H
                # Micro irregularity on blocks
                v.co.x += (random.random() - 0.5) * 0.0006
                v.co.y += (random.random() - 0.5) * 0.0006
                v.co += mathutils.Vector((bx, by, block_z))

    # 3. Stringer Boards / Runner Boards (3 perpendicular boards running along X)
    stringer_z = THICKNESS + BLOCK_H + THICKNESS / 2.0
    for y in y_blocks:
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res['verts']
        for v in verts:
            v.co.x *= PALLET_W
            v.co.y *= 0.12
            v.co.z *= THICKNESS
            v.co.z += (random.random() - 0.5) * 0.0006
            v.co += mathutils.Vector((0.0, y, stringer_z))

    # 4. Top Deckboards (7 planks running along Y)
    top_z = THICKNESS + BLOCK_H + THICKNESS + THICKNESS / 2.0
    top_planks = [
        (-0.43, 0.14),
        (-0.286, 0.10),
        (-0.143, 0.10),
        (0.0, 0.10),
        (0.143, 0.10),
        (0.286, 0.10),
        (0.43, 0.14)
    ]
    for px, pw in top_planks:
        add_board((px, 0.0, top_z), (pw, PALLET_L, THICKNESS), subdiv_y=8, warp=0.001)

    # 5. Metallic Fasteners / Recessed Nail Heads
    nail_z = top_z + THICKNESS / 2.0 - 0.0008
    for px, pw in top_planks:
        for sy in y_blocks:
            offsets = [-pw * 0.28, pw * 0.28] if pw > 0.12 else [-pw * 0.22, pw * 0.22]
            for nx in offsets:
                n_pos = (px + nx, sy + (random.random() - 0.5) * 0.008, nail_z)
                res = bmesh.ops.create_cone(
                    bm,
                    cap_ends=True,
                    cap_triangles=False,
                    radius1=0.003,
                    radius2=0.003,
                    depth=0.002,
                    segments=8
                )
                for v in res['verts']:
                    v.co += mathutils.Vector(n_pos)

    # Bottom deckboard nail fasteners
    bottom_nail_z = 0.0008
    for bx in x_blocks:
        for by in y_blocks:
            for ny_off in [-BLOCK_L * 0.3, BLOCK_L * 0.3]:
                n_pos = (bx + (random.random() - 0.5) * 0.006, by + ny_off, bottom_nail_z)
                res = bmesh.ops.create_cone(
                    bm,
                    cap_ends=True,
                    cap_triangles=False,
                    radius1=0.003,
                    radius2=0.003,
                    depth=0.002,
                    segments=8
                )
                for v in res['verts']:
                    v.co += mathutils.Vector(n_pos)

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Finalize Mesh & Object
    mesh = bpy.data.meshes.new("PalletMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("WoodenPallet", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Apply Bevel Modifier for clean realistic wood edge chamfers
    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0025
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    # Apply Smooth Shading
    bpy.ops.object.shade_smooth()

    return obj

if __name__ == "__main__":
    reset_scene()
    build_pallet()