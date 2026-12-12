import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def create_bookshelf():
    # 1. Clear default scene objects and orphan data
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    
    bpy.context.scene.cursor.location = (0, 0, 0)

    # 2. Dimensions & Specifications (in meters)
    width = 0.90          # Overall frame width
    depth = 0.32          # Overall frame depth
    height = 1.95         # Overall frame height
    t_side = 0.020        # Side panel thickness
    t_shelf = 0.018       # Shelf board thickness
    t_back = 0.006        # Back panel thickness
    plinth_h = 0.080      # Kickplate / base height
    num_shelves = 4       # Number of internal adjustable shelves

    mesh = bpy.data.meshes.new("Bookshelf_Mesh")
    obj = bpy.data.objects.new("Bookshelf", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Helper function to create axis-aligned box volume in bmesh
    def add_box(min_pt, max_pt):
        dx = max_pt[0] - min_pt[0]
        dy = max_pt[1] - min_pt[1]
        dz = max_pt[2] - min_pt[2]
        cx = (min_pt[0] + max_pt[0]) / 2.0
        cy = (min_pt[1] + max_pt[1]) / 2.0
        cz = (min_pt[2] + max_pt[2]) / 2.0
        
        transform_mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((dx, dy, dz, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=transform_mat)

    # 3. Geometry Construction

    # Left Side Panel
    add_box(
        (-width / 2.0, -depth / 2.0, 0.0),
        (-width / 2.0 + t_side, depth / 2.0, height - t_shelf)
    )

    # Right Side Panel
    add_box(
        (width / 2.0 - t_side, -depth / 2.0, 0.0),
        (width / 2.0, depth / 2.0, height - t_shelf)
    )

    # Top Panel (resting across top with a subtle 6mm architectural overhang)
    overhang_x = 0.006
    overhang_y = 0.006
    add_box(
        (-width / 2.0 - overhang_x, -depth / 2.0 - overhang_y, height - t_shelf),
        (width / 2.0 + overhang_x, depth / 2.0 + overhang_y, height)
    )

    # Interior boundaries
    x_in_left = -width / 2.0 + t_side
    x_in_right = width / 2.0 - t_side
    y_back_in = -depth / 2.0 + t_back
    y_front = depth / 2.0

    # Bottom Base Shelf
    add_box(
        (x_in_left, y_back_in, plinth_h),
        (x_in_right, y_front, plinth_h + t_shelf)
    )

    # Plinth / Front Kickboard (recessed slightly from front face)
    plinth_recess = 0.015
    add_box(
        (x_in_left, y_front - plinth_recess - t_side, 0.0),
        (x_in_right, y_front - plinth_recess, plinth_h)
    )

    # Backing Board
    add_box(
        (-width / 2.0 + 0.004, -depth / 2.0, 0.008),
        (width / 2.0 - 0.004, y_back_in, height - t_shelf)
    )

    # Internal Shelves & Support Pegs
    interior_bottom = plinth_h + t_shelf
    interior_top = height - t_shelf
    interior_height = interior_top - interior_bottom
    shelf_spacing = interior_height / (num_shelves + 1)

    pin_y_positions = [-depth / 2.0 + 0.065, depth / 2.0 - 0.065]
    shelf_gap = 0.001  # side clearance tolerance

    for i in range(1, num_shelves + 1):
        shelf_top_z = interior_bottom + i * shelf_spacing
        shelf_bot_z = shelf_top_z - t_shelf

        # Horizontal shelf panel
        add_box(
            (x_in_left + shelf_gap, y_back_in + 0.002, shelf_bot_z),
            (x_in_right - shelf_gap, y_front - 0.002, shelf_top_z)
        )

        # Metal support pegs under shelf corners
        pin_r = 0.003
        pin_len = 0.012
        pin_z = shelf_bot_z - pin_r

        for py in pin_y_positions:
            # Left peg
            add_box(
                (x_in_left, py - pin_r, pin_z - pin_r),
                (x_in_left + pin_len, py + pin_r, pin_z + pin_r)
            )
            # Right peg
            add_box(
                (x_in_right - pin_len, py - pin_r, pin_z + pin_r),
                (x_in_right, py + pin_r, pin_z + pin_r)
            )

    # System pin holes along inner side panels
    hole_spacing = 0.032
    hole_size = 0.002
    hole_depth = 0.004
    curr_z = interior_bottom + 0.032
    while curr_z <= interior_top - 0.032:
        for py in pin_y_positions:
            # Left panel pin hole recess
            add_box(
                (x_in_left, py - hole_size, curr_z - hole_size),
                (x_in_left + hole_depth, py + hole_size, curr_z + hole_size)
            )
            # Right panel pin hole recess
            add_box(
                (x_in_right - hole_depth, py - hole_size, curr_z - hole_size),
                (x_in_right, py + hole_size, curr_z + hole_size)
            )
        curr_z += hole_spacing

    # 4. Finalize bmesh to mesh object
    bm.to_mesh(mesh)
    bm.free()

    # Set up scene context
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # 5. Add Bevel Modifier for realistic edge highlights
    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0015
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35.0)

    # Smooth shading setup
    bpy.ops.object.shade_smooth()

create_bookshelf()