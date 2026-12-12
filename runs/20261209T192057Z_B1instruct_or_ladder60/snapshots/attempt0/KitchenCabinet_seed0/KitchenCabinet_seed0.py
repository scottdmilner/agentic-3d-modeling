import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def build_kitchen_cabinet():
    # Clear default scene completely
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

    # Master Root Assembly
    root = bpy.data.objects.new("Wall_Kitchen_Cabinet", None)
    bpy.context.scene.collection.objects.link(root)

    # Helper: Create precise quad box with clean topology
    def create_quad_box(
        name, xmin, xmax, ymin, ymax, zmin, zmax, bevel_width=0.003, parent=root
    ):
        mesh = bpy.data.meshes.new(name + "_mesh")
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)

        bm = bmesh.new()
        v = [
            bm.verts.new((xmin, ymin, zmin)),
            bm.verts.new((xmax, ymin, zmin)),
            bm.verts.new((xmax, ymax, zmin)),
            bm.verts.new((xmin, ymax, zmin)),
            bm.verts.new((xmin, ymin, zmax)),
            bm.verts.new((xmax, ymin, zmax)),
            bm.verts.new((xmax, ymax, zmax)),
            bm.verts.new((xmin, ymax, zmax)),
        ]

        # 6 quad faces
        bm.faces.new((v[0], v[3], v[2], v[1]))  # -Z
        bm.faces.new((v[4], v[5], v[6], v[7]))  # +Z
        bm.faces.new((v[0], v[1], v[5], v[4]))  # -Y
        bm.faces.new((v[2], v[3], v[7], v[6]))  # +Y
        bm.faces.new((v[0], v[4], v[7], v[3]))  # -X
        bm.faces.new((v[1], v[2], v[6], v[5]))  # +X

        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()

        if bevel_width > 0:
            bev = obj.modifiers.new(name="Bevel", type="BEVEL")
            bev.width = bevel_width
            bev.segments = 2
            bev.limit_method = "ANGLE"
            bev.angle_limit = math.radians(35)

        if parent:
            obj.parent = parent
        return obj

    def set_smooth(obj):
        if hasattr(obj.data, "polygons"):
            for p in obj.data.polygons:
                p.use_smooth = True

    # Helper: Quad-capped support pin
    def create_quad_pin(
        name, radius, length, loc=(0, 0, 0), rot=(0, 0, 0), parent=root
    ):
        mesh = bpy.data.meshes.new(name + "_mesh")
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = loc
        obj.rotation_euler = rot

        bm = bmesh.new()
        segments = 12
        z_bot = -length / 2.0
        z_top = length / 2.0

        b_verts, t_verts = [], []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            x = radius * math.cos(ang)
            y = radius * math.sin(ang)
            b_verts.append(bm.verts.new((x, y, z_bot)))
            t_verts.append(bm.verts.new((x, y, z_top)))

        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((b_verts[i], b_verts[ni], t_verts[ni], t_verts[i]))

        f_b = bm.faces.new(b_verts[::-1])
        f_t = bm.faces.new(t_verts)
        bmesh.ops.inset_individual(
            bm, faces=[f_b, f_t], thickness=radius * 0.35
        )

        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()

        set_smooth(obj)
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = 0.0008
        bev.limit_method = "ANGLE"

        if parent:
            obj.parent = parent
        return obj

    # Helper: Modern Minimalist Door Handle
    def create_handle(name, length=0.28, loc=(0, 0, 0), parent=root):
        h_empty = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(h_empty)
        h_empty.location = loc

        # Vertical slim bar
        create_quad_box(
            name + "_Bar",
            xmin=-0.006,
            xmax=0.006,
            ymin=-0.024,
            ymax=-0.010,
            zmin=-length / 2.0,
            zmax=length / 2.0,
            bevel_width=0.002,
            parent=h_empty,
        )

        # 2 Mounting standoffs
        for z_pos in [-length * 0.35, length * 0.35]:
            create_quad_box(
                name + "_Mount",
                xmin=-0.005,
                xmax=0.005,
                ymin=-0.012,
                ymax=0.0,
                zmin=z_pos - 0.005,
                zmax=z_pos + 0.005,
                bevel_width=0.001,
                parent=h_empty,
            )

        if parent:
            h_empty.parent = parent
        return h_empty

    # ==========================================================
    # 1. MAIN CARCASS / CABINET FRAMEWORK
    # ==========================================================
    # Top & Bottom outer panels
    create_quad_box("Carcass_Top", -1.20, 1.20, -0.18, 0.18, 0.34, 0.36)
    create_quad_box("Carcass_Bottom", -1.20, 1.20, -0.18, 0.18, -0.36, -0.34)

    # Left & Right end side panels
    create_quad_box("Carcass_Side_L", -1.20, -1.18, -0.18, 0.18, -0.34, 0.34)
    create_quad_box("Carcass_Side_R", 1.18, 1.20, -0.18, 0.18, -0.34, 0.34)

    # Recessed Back wall panel
    create_quad_box("Carcass_Back", -1.18, 1.18, 0.165, 0.18, -0.34, 0.34)

    # Internal vertical dividers (Dividing into 4 distinct bays)
    create_quad_box("Divider_1", -0.595, -0.575, -0.17, 0.165, -0.34, 0.34)
    create_quad_box("Divider_2", -0.010, 0.010, -0.17, 0.165, -0.34, 0.34)
    create_quad_box("Divider_3", 0.575, 0.595, -0.17, 0.165, -0.34, 0.34)

    # Integrated Under-Cabinet LED Lighting Housing
    create_quad_box(
        "LED_Channel_Housing", -1.18, 1.18, -0.10, -0.04, -0.37, -0.36
    )
    create_quad_box(
        "LED_Diffuser_Strip", -1.16, 1.16, -0.09, -0.05, -0.372, -0.368
    )

    # Rear French Cleat Mounting Bracket
    create_quad_box("Wall_Mount_Cleat", -1.10, 1.10, 0.18, 0.20, 0.20, 0.30)

    # ==========================================================
    # 2. BAY 1 (Leftmost Open Shelving Section)
    # ==========================================================
    # Lower Shelf
    create_quad_box(
        "Bay1_Shelf_Lower", -1.178, -0.597, -0.165, 0.16, -0.13, -0.11
    )
    # Upper Shelf
    create_quad_box(
        "Bay1_Shelf_Upper", -1.178, -0.597, -0.165, 0.16, 0.11, 0.13
    )

    # Support pins for shelves
    for x_pos in [-1.170, -0.605]:
        for y_pos in [-0.12, 0.12]:
            create_quad_pin(
                "Pin_Lower",
                0.004,
                0.018,
                loc=(x_pos, y_pos, -0.139),
                rot=(0, math.pi / 2, 0),
            )
            create_quad_pin(
                "Pin_Upper",
                0.004,
                0.018,
                loc=(x_pos, y_pos, 0.101),
                rot=(0, math.pi / 2, 0),
            )

    # Decorative Storage Jars (Lower shelf)
    def create_jar(name, r=0.055, h=0.13, loc=(0, 0, 0)):
        j_mesh = bpy.data.meshes.new(name + "_mesh")
        j_obj = bpy.data.objects.new(name, j_mesh)
        bpy.context.scene.collection.objects.link(j_obj)
        j_obj.location = loc
        j_obj.parent = root

        bm = bmesh.new()
        prof = [
            (r * 0.85, 0.0),
            (r, h * 0.15),
            (r, h * 0.75),
            (r * 0.78, h * 0.85),
            (r * 0.78, h * 0.90),
            (r * 0.82, h * 0.92),
            (r * 0.72, h * 0.92),
        ]
        rings = []
        seg = 16
        for pr, pz in prof:
            ring = []
            for i in range(seg):
                a = 2.0 * math.pi * i / seg
                ring.append(
                    bm.verts.new((pr * math.cos(a), pr * math.sin(a), pz))
                )
            rings.append(ring)
        for p in range(len(prof) - 1):
            for i in range(seg):
                ni = (i + 1) % seg
                bm.faces.new((
                    rings[p][i],
                    rings[p][ni],
                    rings[p + 1][ni],
                    rings[p + 1][i],
                ))
        fb = bm.faces.new(rings[0][::-1])
        bmesh.ops.inset_individual(bm, faces=[fb], thickness=r * 0.25)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        bm.to_mesh(j_mesh)
        bm.free()

        set_smooth(j_obj)
        bv = j_obj.modifiers.new(name="Bevel", type="BEVEL")
        bv.width = 0.0015
        bv.limit_method = "ANGLE"

        # Separate Lid
        l_mesh = bpy.data.meshes.new(name + "_Lid_mesh")
        l_obj = bpy.data.objects.new(name + "_Lid", l_mesh)
        bpy.context.scene.collection.objects.link(l_obj)
        l_obj.location = (loc[0], loc[1], loc[2] + h * 0.88)
        l_obj.parent = root

        bm_l = bmesh.new()
        l_prof = [
            (r * 0.74, 0.0),
            (r * 0.85, 0.012),
            (r * 0.85, 0.022),
            (r * 0.32, 0.030),
            (r * 0.32, 0.045),
            (r * 0.38, 0.050),
            (r * 0.38, 0.058),
            (r * 0.001, 0.058),
        ]
        l_rings = []
        for pr, pz in l_prof:
            ring = []
            for i in range(seg):
                a = 2.0 * math.pi * i / seg
                ring.append(
                    bm_l.verts.new((pr * math.cos(a), pr * math.sin(a), pz))
                )
            l_rings.append(ring)
        for p in range(len(l_prof) - 1):
            for i in range(seg):
                ni = (i + 1) % seg
                bm_l.faces.new((
                    l_rings[p][i],
                    l_rings[p][ni],
                    l_rings[p + 1][ni],
                    l_rings[p + 1][i],
                ))
        ft = bm_l.faces.new(l_rings[-1])
        bmesh.ops.inset_individual(bm_l, faces=[ft], thickness=r * 0.1)
        bm_l.verts.ensure_lookup_table()
        bm_l.faces.ensure_lookup_table()
        bm_l.normal_update()
        bm_l.to_mesh(l_mesh)
        bm_l.free()

        set_smooth(l_obj)
        bv2 = l_obj.modifiers.new(name="Bevel", type="BEVEL")
        bv2.width = 0.0015
        bv2.limit_method = "ANGLE"

    create_jar("Jar_Small", r=0.05, h=0.11, loc=(-1.05, 0.0, -0.11))
    create_jar("Jar_Large", r=0.055, h=0.14, loc=(-0.90, 0.0, -0.11))

    # Ceramic Vase (Upper shelf)
    def create_vase(name, r=0.06, h=0.18, loc=(0, 0, 0)):
        v_mesh = bpy.data.meshes.new(name + "_mesh")
        v_obj = bpy.data.objects.new(name, v_mesh)
        bpy.context.scene.collection.objects.link(v_obj)
        v_obj.location = loc
        v_obj.parent = root

        bm = bmesh.new()
        prof = [
            (r * 0.55, 0.0),
            (r * 0.95, h * 0.25),
            (r * 1.0, h * 0.50),
            (r * 0.45, h * 0.80),
            (r * 0.52, h),
            (r * 0.44, h),
            (r * 0.38, h * 0.85),
        ]
        rings = []
        seg = 16
        for pr, pz in prof:
            ring = []
            for i in range(seg):
                a = 2.0 * math.pi * i / seg
                ring.append(
                    bm.verts.new((pr * math.cos(a), pr * math.sin(a), pz))
                )
            rings.append(ring)
        for p in range(len(prof) - 1):
            for i in range(seg):
                ni = (i + 1) % seg
                bm.faces.new((
                    rings[p][i],
                    rings[p][ni],
                    rings[p + 1][ni],
                    rings[p + 1][i],
                ))
        fb = bm.faces.new(rings[0][::-1])
        bmesh.ops.inset_individual(bm, faces=[fb], thickness=r * 0.2)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        bm.to_mesh(v_mesh)
        bm.free()

        set_smooth(v_obj)
        bv = v_obj.modifiers.new(name="Bevel", type="BEVEL")
        bv.width = 0.0015
        bv.limit_method = "ANGLE"

    create_vase("Vase_Upper", r=0.055, h=0.17, loc=(-0.75, 0.0, 0.13))

    # Stack of Dishware Plates (Upper shelf)
    def create_plate_stack(name, r=0.09, count=4, loc=(0, 0, 0)):
        p_empty = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(p_empty)
        p_empty.location = loc
        p_empty.parent = root

        for c in range(count):
            m = bpy.data.meshes.new(f"{name}_{c}_mesh")
            o = bpy.data.objects.new(f"{name}_{c}", m)
            bpy.context.scene.collection.objects.link(o)
            o.location = (0, 0, c * 0.016)
            o.parent = p_empty

            bm = bmesh.new()
            prof = [
                (r * 0.5, 0.0),
                (r * 0.95, 0.014),
                (r * 1.0, 0.022),
                (r * 0.94, 0.022),
                (r * 0.52, 0.005),
            ]
            rings = []
            seg = 16
            for pr, pz in prof:
                ring = []
                for i in range(seg):
                    a = 2.0 * math.pi * i / seg
                    ring.append(
                        bm.verts.new((pr * math.cos(a), pr * math.sin(a), pz))
                    )
                rings.append(ring)
            for p in range(len(prof) - 1):
                for i in range(seg):
                    ni = (i + 1) % seg
                    bm.faces.new((
                        rings[p][i],
                        rings[p][ni],
                        rings[p + 1][ni],
                        rings[p + 1][i],
                    ))
            fb = bm.faces.new(rings[0][::-1])
            bmesh.ops.inset_individual(bm, faces=[fb], thickness=r * 0.2)
            bm.verts.ensure_lookup_table()
            bm.faces.ensure_lookup_table()
            bm.normal_update()
            bm.to_mesh(m)
            bm.free()

            set_smooth(o)
            bv = o.modifiers.new(name="Bevel", type="BEVEL")
            bv.width = 0.001
            bv.limit_method = "ANGLE"

    create_plate_stack("Plates_Stack", r=0.085, count=4, loc=(-1.02, 0.0, 0.13))

    # ==========================================================
    # 3. BAY 2 (Mid-Left Closed Door Section)
    # ==========================================================
    door2 = create_quad_box(
        "Bay2_Door",
        -0.569,
        -0.016,
        -0.198,
        -0.180,
        -0.334,
        0.334,
        bevel_width=0.003,
    )
    create_handle(
        "Bay2_Handle", length=0.28, loc=(-0.045, -0.198, 0.0), parent=door2
    )

    # ==========================================================
    # 4. BAY 3 (Mid-Right Open Display Niche with Cubbies)
    # ==========================================================
    # Central Accent Shelf
    create_quad_box(
        "Bay3_Center_Shelf",
        0.012,
        0.573,
        -0.165,
        0.16,
        0.01,
        0.025,
        bevel_width=0.002,
    )

    # Vertical Sub-dividers (Creating 3 Lower Cubbies)
    create_quad_box(
        "Bay3_Cubbie_Div1", 0.195, 0.207, -0.165, 0.16, -0.34, 0.01
    )
    create_quad_box(
        "Bay3_Cubbie_Div2", 0.378, 0.390, -0.165, 0.16, -0.34, 0.01
    )

    # Cookbooks standing in Cubbie 1
    create_quad_box(
        "Book_1", 0.035, 0.065, -0.12, 0.12, -0.33, -0.06, bevel_width=0.002
    )
    create_quad_box(
        "Book_2", 0.070, 0.100, -0.12, 0.12, -0.33, -0.04, bevel_width=0.002
    )
    create_quad_box(
        "Book_3", 0.105, 0.140, -0.12, 0.12, -0.33, -0.08, bevel_width=0.002
    )

    # Display Bowl on Bay 3 Top Niche
    def create_bowl(name, r=0.10, h=0.08, loc=(0, 0, 0)):
        b_mesh = bpy.data.meshes.new(name + "_mesh")
        b_obj = bpy.data.objects.new(name, b_mesh)
        bpy.context.scene.collection.objects.link(b_obj)
        b_obj.location = loc
        b_obj.parent = root

        bm = bmesh.new()
        prof = [
            (r * 0.4, 0.0),
            (r * 0.85, h * 0.3),
            (r * 1.0, h),
            (r * 0.94, h),
            (r * 0.78, h * 0.32),
            (r * 0.38, 0.008),
        ]
        rings = []
        seg = 20
        for pr, pz in prof:
            ring = []
            for i in range(seg):
                a = 2.0 * math.pi * i / seg
                ring.append(
                    bm.verts.new((pr * math.cos(a), pr * math.sin(a), pz))
                )
            rings.append(ring)
        for p in range(len(prof) - 1):
            for i in range(seg):
                ni = (i + 1) % seg
                bm.faces.new((
                    rings[p][i],
                    rings[p][ni],
                    rings[p + 1][ni],
                    rings[p + 1][i],
                ))
        fb = bm.faces.new(rings[0][::-1])
        bmesh.ops.inset_individual(bm, faces=[fb], thickness=r * 0.15)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        bm.to_mesh(b_mesh)
        bm.free()

        set_smooth(b_obj)
        bv = b_obj.modifiers.new(name="Bevel", type="BEVEL")
        bv.width = 0.0012
        bv.limit_method = "ANGLE"

    create_bowl("Display_Bowl", r=0.09, h=0.075, loc=(0.29, 0.0, 0.025))

    # ==========================================================
    # 5. BAY 4 (Rightmost Closed Double Doors Section)
    # ==========================================================
    # Interior Shelf (Visible through open door crack)
    create_quad_box(
        "Bay4_Interior_Shelf",
        0.597,
        1.178,
        -0.165,
        0.16,
        -0.02,
        0.0,
        bevel_width=0.002,
    )

    # Left Door (Fully Closed)
    door4_left = create_quad_box(
        "Bay4_Door_L",
        0.599,
        0.883,
        -0.198,
        -0.180,
        -0.334,
        0.334,
        bevel_width=0.003,
    )
    create_handle(
        "Bay4_Handle_L", length=0.28, loc=(0.868, -0.198, 0.0), parent=door4_left
    )

    # Right Door (Slightly Ajar by 14 Degrees to reveal internal depth)
    hinge_x, hinge_y = 1.174, -0.180
    door4_right_pivot = bpy.data.objects.new("Bay4_Door_R_Pivot", None)
    bpy.context.scene.collection.objects.link(door4_right_pivot)
    door4_right_pivot.location = (hinge_x, hinge_y, 0.0)
    door4_right_pivot.rotation_euler = (0, 0, math.radians(-14.0))
    door4_right_pivot.parent = root

    create_quad_box(
        "Bay4_Door_R",
        0.889 - hinge_x,
        1.174 - hinge_x,
        -0.198 - hinge_y,
        -0.180 - hinge_y,
        -0.334,
        0.334,
        bevel_width=0.003,
        parent=door4_right_pivot,
    )
    create_handle(
        "Bay4_Handle_R",
        length=0.28,
        loc=(0.895 - hinge_x, -0.198 - hinge_y, 0.0),
        parent=door4_right_pivot,
    )

    return root


# Generate the 3D model
build_kitchen_cabinet()
