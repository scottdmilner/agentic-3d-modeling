import math
import bmesh
import mathutils
import bpy


def clear_scene():
    """Clear default scene objects."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_wood_material():
    """Create dark wood material."""
    mat = bpy.data.materials.new(name="DarkWood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.09, 0.045, 0.022, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.38
    return mat


def create_rubber_material():
    """Create non-slip dark rubber foot material."""
    mat = bpy.data.materials.new(name="DarkRubber")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.75
    return mat


def safe_bevel(bm, edges, offset, segments=3, profile=0.5):
    """Bevel specified bmesh edges safely without invalid API arguments."""
    if not edges:
        return
    bmesh.ops.bevel(
        bm,
        geom=edges,
        offset=offset,
        segments=segments,
        profile=profile,
    )


def build_rail_mesh(length, width, height, x_pos, y_pos, z_pos):
    """Create a main rectangular wooden side rail with beveled edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= length
        v.co.y *= width
        v.co.z *= height
        v.co.x += x_pos
        v.co.y += y_pos
        v.co.z += z_pos

    edges = list(bm.edges)
    safe_bevel(bm, edges, offset=0.002, segments=3)

    me = bpy.data.meshes.new("Side_Rail")
    bm.to_mesh(me)
    bm.free()
    return bpy.data.objects.new("Side_Rail", me)


def build_crossbar_mesh(x, y_center, z, length, radius=0.006, segments=24):
    """Create horizontal cylindrical crossbar connecting side rails."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
    )

    # Orient along Y axis
    rot = mathutils.Matrix.Rotation(math.radians(90), 4, "X")
    bm.transform(rot)
    trans = mathutils.Matrix.Translation((x, y_center, z))
    bm.transform(trans)

    # Bevel end chamfers
    end_edges = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.y - y_center) > (length / 2.0 - 0.002)
    ]
    safe_bevel(bm, end_edges, offset=0.0012, segments=2)

    me = bpy.data.meshes.new("Crossbar")
    bm.to_mesh(me)
    bm.free()
    return bpy.data.objects.new("Crossbar", me)


def build_dowel_mesh(x, y, z_base, height, radius=0.0055, segments=24):
    """Create vertical wooden dowel peg with rounded top cap."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
    )

    z_center = z_base + height / 2.0
    trans = mathutils.Matrix.Translation((x, y, z_center))
    bm.transform(trans)

    # Bevel top dome edge
    top_z_thresh = z_base + height - 0.001
    top_edges = [
        e for e in bm.edges if all(v.co.z > top_z_thresh for v in e.verts)
    ]
    safe_bevel(bm, top_edges, offset=radius * 0.75, segments=4)

    # Bevel bottom fitted seam
    bot_z_thresh = z_base + 0.001
    bot_edges = [
        e for e in bm.edges if all(v.co.z < bot_z_thresh for v in e.verts)
    ]
    safe_bevel(bm, bot_edges, offset=0.0008, segments=2)

    me = bpy.data.meshes.new("Dowel_Peg")
    bm.to_mesh(me)
    bm.free()
    return bpy.data.objects.new("Dowel_Peg", me)


def build_foot_mesh(x, y, z_top, height=0.004, radius=0.008):
    """Create rubber foot pad."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=20,
        radius1=radius,
        radius2=radius * 0.8,
        depth=height,
    )
    trans = mathutils.Matrix.Translation((x, y, z_top - height / 2.0))
    bm.transform(trans)

    bot_z_thresh = z_top - height + 0.0005
    bot_edges = [
        e for e in bm.edges if all(v.co.z < bot_z_thresh for v in e.verts)
    ]
    safe_bevel(bm, bot_edges, offset=0.0008, segments=2)

    me = bpy.data.meshes.new("Foot_Pad")
    bm.to_mesh(me)
    bm.free()
    return bpy.data.objects.new("Foot_Pad", me)


def build_wooden_plate_rack():
    clear_scene()

    mat_wood = create_wood_material()
    mat_rubber = create_rubber_material()

    # Structural dimensions
    rack_length = 0.44  # 44 cm long
    rack_width = 0.18  # 18 cm wide frame
    rail_height = 0.024  # 2.4 cm high rails
    rail_width = 0.022  # 2.2 cm wide rails
    rail_y_pos = (rack_width - rail_width) / 2.0  # ±0.079 m

    num_peg_pairs = 13
    peg_height = 0.13  # 13 cm tall dowels
    peg_radius = 0.0055  # 1.1 cm diameter
    start_x = -(rack_length - 0.05) / 2.0
    peg_spacing = (rack_length - 0.05) / (num_peg_pairs - 1)

    crossbar_x_positions = [-0.17, -0.055, 0.055, 0.17]
    crossbar_length = rack_width + 0.006

    parts = []

    # 1. Side Rails (Wood)
    for side in [-1, 1]:
        rail_obj = build_rail_mesh(
            length=rack_length,
            width=rail_width,
            height=rail_height,
            x_pos=0.0,
            y_pos=side * rail_y_pos,
            z_pos=rail_height / 2.0,
        )
        rail_obj.data.materials.append(mat_wood)
        bpy.context.collection.objects.link(rail_obj)
        parts.append(rail_obj)

    # 2. Transverse Crossbars (Wood)
    for cb_x in crossbar_x_positions:
        cb_obj = build_crossbar_mesh(
            x=cb_x,
            y_center=0.0,
            z=rail_height / 2.0,
            length=crossbar_length,
            radius=0.006,
        )
        cb_obj.data.materials.append(mat_wood)
        bpy.context.collection.objects.link(cb_obj)
        parts.append(cb_obj)

    # 3. Vertical Dowel Pegs (Wood)
    for i in range(num_peg_pairs):
        px = start_x + i * peg_spacing
        for side in [-1, 1]:
            py = side * rail_y_pos
            peg_obj = build_dowel_mesh(
                x=px,
                y=py,
                z_base=rail_height,
                height=peg_height,
                radius=peg_radius,
            )
            peg_obj.data.materials.append(mat_wood)
            bpy.context.collection.objects.link(peg_obj)
            parts.append(peg_obj)

    # 4. Rubber Foot Pads (Rubber)
    foot_x_offset = rack_length / 2.0 - 0.025
    for sx in [-1, 1]:
        for sy in [-1, 1]:
            foot_obj = build_foot_mesh(
                x=sx * foot_x_offset,
                y=sy * rail_y_pos,
                z_top=0.0,
                height=0.004,
                radius=0.008,
            )
            foot_obj.data.materials.append(mat_rubber)
            bpy.context.collection.objects.link(foot_obj)
            parts.append(foot_obj)

    # Join components into a single object
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)

    master_obj = parts[0]
    bpy.context.view_layer.objects.active = master_obj
    bpy.ops.object.join()
    master_obj.name = "Wooden_Plate_Rack"

    # Set face smooth shading
    mesh = master_obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    # Add Weighted Normal modifier for clean geometric shading
    wn_mod = master_obj.modifiers.new(
        name="WeightedNormal", type="WEIGHTED_NORMAL"
    )
    wn_mod.keep_sharp = True

    # Align origin precisely to bottom center at Z=0
    bbox = master_obj.bound_box
    min_z = min(p[2] for p in bbox)
    for v in mesh.vertices:
        v.co.z -= min_z

    master_obj.location = (0.0, 0.0, 0.0)

    bpy.ops.object.select_all(action="DESELECT")
    master_obj.select_set(True)


build_wooden_plate_rack()
