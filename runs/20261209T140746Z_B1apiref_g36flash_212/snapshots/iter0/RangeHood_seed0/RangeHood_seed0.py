import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_material(name, color, roughness=0.35, metallic=0.85):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

def build_range_hood():
    clear_scene()

    # Materials
    mat_dark = create_material("DarkBody", (0.06, 0.06, 0.07, 1.0), roughness=0.35, metallic=0.85)
    mat_blue = create_material("BlueCap", (0.12, 0.38, 0.78, 1.0), roughness=0.2, metallic=0.9)
    mat_chrome = create_material("ChromeFilter", (0.75, 0.75, 0.78, 1.0), roughness=0.15, metallic=0.95)

    # Main Mesh & Object Setup
    mesh = bpy.data.meshes.new("RangeHood_Mesh")
    obj = bpy.data.objects.new("Kitchen_Range_Hood", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_dark)    # Index 0
    obj.data.materials.append(mat_blue)    # Index 1
    obj.data.materials.append(mat_chrome)  # Index 2

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()

    # --- GEOMETRY HELPERS ---
    def add_box(bm, center, size, rot=(0,0,0), mat_idx=0):
        cx, cy, cz = center
        sx, sy, sz = size[0]/2.0, size[1]/2.0, size[2]/2.0

        local_verts = [
            Vector((-sx, -sy, -sz)),
            Vector(( sx, -sy, -sz)),
            Vector(( sx,  sy, -sz)),
            Vector((-sx,  sy, -sz)),
            Vector((-sx, -sy,  sz)),
            Vector(( sx, -sy,  sz)),
            Vector(( sx,  sy,  sz)),
            Vector((-sx,  sy,  sz))
        ]

        rot_mat = Euler(rot, 'XYZ').to_matrix()
        world_verts = []
        for v in local_verts:
            world_pos = rot_mat @ v + Vector(center)
            world_verts.append(bm.verts.new(world_pos))

        faces = [
            bm.faces.new((world_verts[0], world_verts[3], world_verts[2], world_verts[1])), # Bottom (-Z)
            bm.faces.new((world_verts[4], world_verts[5], world_verts[6], world_verts[7])), # Top (+Z)
            bm.faces.new((world_verts[0], world_verts[1], world_verts[5], world_verts[4])), # Front (-Y)
            bm.faces.new((world_verts[1], world_verts[2], world_verts[6], world_verts[5])), # Right (+X)
            bm.faces.new((world_verts[2], world_verts[3], world_verts[7], world_verts[6])), # Back (+Y)
            bm.faces.new((world_verts[3], world_verts[0], world_verts[4], world_verts[7]))  # Left (-X)
        ]
        for f in faces:
            f.material_index = mat_idx
        return world_verts, faces

    def add_cylinder(bm, center, radius, height, segments=24, rot=(0,0,0), mat_idx=0):
        rot_mat = Euler(rot, 'XYZ').to_matrix()
        r_center = Vector(center)

        verts_bot = []
        verts_top = []
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)

            p_bot = rot_mat @ Vector((x, y, 0)) + r_center
            p_top = rot_mat @ Vector((x, y, height)) + r_center

            verts_bot.append(bm.verts.new(p_bot))
            verts_top.append(bm.verts.new(p_top))

        f_bot = bm.faces.new(reversed(verts_bot))
        f_top = bm.faces.new(verts_top)

        side_faces = []
        for i in range(segments):
            i_next = (i + 1) % segments
            f = bm.faces.new((verts_bot[i], verts_bot[i_next], verts_top[i_next], verts_top[i]))
            side_faces.append(f)

        all_faces = [f_bot, f_top] + side_faces
        for f in all_faces:
            f.material_index = mat_idx
        return verts_bot + verts_top, all_faces

    # --- 1. MAIN CANOPY SHELL (Trapezoidal Base Hood) ---
    v_ob0 = bm.verts.new((-0.45, -0.23, 0.0))
    v_ob1 = bm.verts.new(( 0.45, -0.23, 0.0))
    v_ob2 = bm.verts.new(( 0.45,  0.25, 0.0))
    v_ob3 = bm.verts.new((-0.45,  0.25, 0.0))

    v_om0 = bm.verts.new((-0.45, -0.25, 0.06))
    v_om1 = bm.verts.new(( 0.45, -0.25, 0.06))
    v_om2 = bm.verts.new(( 0.45,  0.25, 0.06))
    v_om3 = bm.verts.new((-0.45,  0.25, 0.06))

    v_ot0 = bm.verts.new((-0.16, -0.14, 0.32))
    v_ot1 = bm.verts.new(( 0.16, -0.14, 0.32))
    v_ot2 = bm.verts.new(( 0.16,  0.14, 0.32))
    v_ot3 = bm.verts.new((-0.16,  0.14, 0.32))

    canopy_outer_faces = [
        bm.faces.new((v_ob0, v_ob1, v_om1, v_om0)),
        bm.faces.new((v_ob1, v_ob2, v_om2, v_om1)),
        bm.faces.new((v_ob2, v_ob3, v_om3, v_om2)),
        bm.faces.new((v_ob3, v_ob0, v_om0, v_om3)),
        bm.faces.new((v_om0, v_om1, v_ot1, v_ot0)),
        bm.faces.new((v_om1, v_om2, v_ot2, v_ot1)),
        bm.faces.new((v_om2, v_om3, v_ot3, v_ot2)),
        bm.faces.new((v_om3, v_om0, v_ot0, v_ot3)),
        bm.faces.new((v_ot0, v_ot1, v_ot2, v_ot3)),
    ]
    for f in canopy_outer_faces:
        f.material_index = 0

    # Underside Cavity (Hollow Ceiling & Inner Rim)
    v_ib0 = bm.verts.new((-0.41, -0.19, 0.0))
    v_ib1 = bm.verts.new(( 0.41, -0.19, 0.0))
    v_ib2 = bm.verts.new(( 0.41,  0.21, 0.0))
    v_ib3 = bm.verts.new((-0.41,  0.21, 0.0))

    v_ic0 = bm.verts.new((-0.41, -0.19, 0.045))
    v_ic1 = bm.verts.new(( 0.41, -0.19, 0.045))
    v_ic2 = bm.verts.new(( 0.41,  0.21, 0.045))
    v_ic3 = bm.verts.new((-0.41,  0.21, 0.045))

    canopy_inner_faces = [
        bm.faces.new((v_ob0, v_ob1, v_ib1, v_ib0)),
        bm.faces.new((v_ob1, v_ob2, v_ib2, v_ib1)),
        bm.faces.new((v_ob2, v_ob3, v_ib3, v_ib2)),
        bm.faces.new((v_ob3, v_ob0, v_ib0, v_ib3)),
        bm.faces.new((v_ib0, v_ib1, v_ic1, v_ic0)),
        bm.faces.new((v_ib1, v_ib2, v_ic2, v_ic1)),
        bm.faces.new((v_ib2, v_ib3, v_ic3, v_ic2)),
        bm.faces.new((v_ib3, v_ib0, v_ic0, v_ic3)),
        bm.faces.new((v_ic0, v_ic1, v_ic2, v_ic3)),
    ]
    for f in canopy_inner_faces:
        f.material_index = 0

    # --- 2. FRONT CONTROL PANEL & TACTILE BUTTONS ---
    tilt_angle = math.atan2(0.02, 0.06)

    # Control Bezel Plate
    add_box(bm, (0.0, -0.241, 0.03), (0.44, 0.006, 0.042), rot=(tilt_angle, 0, 0), mat_idx=0)

    # Digital Display Frame
    add_box(bm, (0.0, -0.244, 0.03), (0.09, 0.008, 0.026), rot=(tilt_angle, 0, 0), mat_idx=2)

    # Push Buttons
    button_xs = [-0.18, -0.13, -0.08, 0.08, 0.13, 0.18]
    for bx in button_xs:
        b_pos = (bx, -0.244, 0.03)
        add_cylinder(bm, b_pos, radius=0.009, height=0.008, segments=16, rot=(tilt_angle + math.pi/2, 0, 0), mat_idx=2)

    # --- 3. CHIMNEY COLUMN ASSEMBLY ---
    # Lower Chimney Column (0.32 to 0.65m)
    add_box(bm, (0.0, 0.0, 0.485), (0.30, 0.26, 0.33), mat_idx=0)

    # Trim / Seam Ring
    add_box(bm, (0.0, 0.0, 0.65), (0.308, 0.268, 0.015), mat_idx=2)

    # Upper Chimney Sleeve (0.655 to 0.96m)
    add_box(bm, (0.0, 0.0, 0.8075), (0.304, 0.264, 0.305), mat_idx=0)

    # Ventilation Louvers
    vent_z_positions = [0.83, 0.85, 0.87, 0.89, 0.91]
    for vz in vent_z_positions:
        add_box(bm, (-0.153, 0.0, vz), (0.008, 0.16, 0.008), rot=(0, 0.25, 0), mat_idx=0)
        add_box(bm, ( 0.153, 0.0, vz), (0.008, 0.16, 0.008), rot=(0, -0.25, 0), mat_idx=0)

    # Chimney Cap & Blue-Tinted Top Surface
    add_box(bm, (0.0, 0.0, 0.9675), (0.32, 0.28, 0.015), mat_idx=0)      # Base Molding
    add_box(bm, (0.0, 0.0, 0.978), (0.33, 0.29, 0.006), mat_idx=2)       # Chrome Accent Ring

    # Top Surface Plate with Blue Cap Material
    _, cap_faces = add_box(bm, (0.0, 0.0, 0.985), (0.324, 0.284, 0.008), mat_idx=0)
    # Assign blue material (index 1) to the top-facing (+Z) surface of the cap
    cap_faces[1].material_index = 1

    # --- 4. UNDERSIDE BAFFLE FILTERS & LIGHT FIXTURES ---
    filter_centers_x = [-0.26, 0.0, 0.26]
    for fx in filter_centers_x:
        # Filter Frame
        add_box(bm, (fx, 0.01, 0.048), (0.24, 0.36, 0.012), mat_idx=2)

        # Angled Filter Slats
        for i in range(6):
            sy = -0.13 + i * 0.052
            add_box(bm, (fx, sy + 0.01, 0.046), (0.218, 0.024, 0.003), rot=(-0.35, 0, 0), mat_idx=2)

        # Pull Handle
        add_box(bm, (fx, 0.01, 0.038), (0.04, 0.012, 0.006), mat_idx=2)

    # Recessed Spotlights
    light_positions = [(-0.32, -0.14), (0.32, -0.14)]
    for lx, ly in light_positions:
        add_cylinder(bm, (lx, ly, 0.040), radius=0.032, height=0.006, segments=24, mat_idx=2)
        add_cylinder(bm, (lx, ly, 0.043), radius=0.026, height=0.004, segments=24, mat_idx=2)

    # --- 5. REAR MOUNTING PLATE & GREASE TRAY ---
    add_box(bm, (0.0, 0.252, 0.16), (0.90, 0.004, 0.32), mat_idx=0)
    add_box(bm, (0.0, 0.195, 0.042), (0.78, 0.025, 0.01), mat_idx=2)

    # Recalculate Normals & Finalize Mesh
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    # Shade Smooth & Add Edge Bevel Modifier
    bpy.ops.object.shade_smooth()

    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

build_range_hood()
