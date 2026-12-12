import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def sample_arc(center_x, center_z, radius, start_angle, end_angle, steps=6):
    """Generate points along a circular arc in the XZ plane."""
    pts = []
    for i in range(steps + 1):
        a = start_angle + (end_angle - start_angle) * (i / steps)
        x = center_x + radius * math.cos(a)
        z = center_z + radius * math.sin(a)
        pts.append((max(0.0001, x), z))
    return pts

def generate_wine_glass_profile():
    """Generates 2D cross-section profile points (X, Z) for the wine glass."""
    pts = []

    # 1. Base Underside Cavity
    pts.append((0.0001, 0.0005))
    pts.append((0.020, 0.0010))
    pts.append((0.045, 0.0002))

    # 2. Outer Flat Base Disc Rim
    pts.append((0.050, 0.0002))
    pts.append((0.050, 0.0025))
    pts.append((0.046, 0.0035))

    # Flat base top surface inward slope
    pts.append((0.034, 0.0045))

    # 3. Stacked Disc Base Structure (3 stepped decorative tiers below stem)
    # Tier 1 (Bottom stacked disc)
    pts.extend(sample_arc(0.027, 0.0070, 0.0030, -math.pi * 0.45, math.pi * 0.4, steps=5))
    pts.append((0.022, 0.0100))

    # Tier 2 (Middle stacked disc)
    pts.extend(sample_arc(0.018, 0.0125, 0.0025, -math.pi * 0.45, math.pi * 0.4, steps=5))
    pts.append((0.014, 0.0150))

    # Tier 3 (Top stacked disc)
    pts.extend(sample_arc(0.010, 0.0175, 0.0020, -math.pi * 0.45, math.pi * 0.4, steps=5))
    pts.append((0.007, 0.0195))

    # Transition collar to stem
    pts.append((0.0045, 0.0215))
    pts.append((0.0035, 0.0240))

    # 4. Short Thin Vertical Stem
    stem_steps = 12
    z_stem_start, z_stem_end = 0.0240, 0.0750
    for i in range(1, stem_steps):
        t = i / stem_steps
        z = z_stem_start + t * (z_stem_end - z_stem_start)
        r = 0.0032 + 0.0005 * (t - 0.5)**2
        pts.append((r, z))

    # 5. Stem-to-Bowl Flare Junction
    pts.append((0.0038, 0.0770))
    pts.append((0.0065, 0.0810))
    pts.append((0.0120, 0.0860))
    pts.append((0.0200, 0.0920))

    # 6. Wide Rounded Outer Bowl Curve (Tapering toward rim)
    bowl_steps = 28
    z_bowl_bottom = 0.0920
    z_bowl_top = 0.1850
    r_max = 0.0520      # Max bowl width radius
    r_top = 0.0370      # Tapered rim radius
    z_max_pos = 0.1280  # Height of maximum bowl width

    for i in range(1, bowl_steps + 1):
        t = i / bowl_steps
        z = z_bowl_bottom + t * (z_bowl_top - z_bowl_bottom)
        if z <= z_max_pos:
            u = (z - z_bowl_bottom) / (z_max_pos - z_bowl_bottom)
            r = 0.0200 + (r_max - 0.0200) * math.sin(u * math.pi * 0.5)
        else:
            u = (z - z_max_pos) / (z_bowl_top - z_max_pos)
            r = r_max - (r_max - r_top) * (u ** 1.25)
        pts.append((r, z))

    # 7. Rounded Top Rim Lip
    wall_t = 0.0018  # Glass wall thickness
    for i in range(1, 7):
        ang = (i / 6.0) * math.pi
        r = (r_top - wall_t * 0.5) + (wall_t * 0.5) * math.cos(ang)
        z = z_bowl_top + (wall_t * 0.5) * math.sin(ang)
        pts.append((r, z))

    # 8. Inner Bowl Surface (Interior wall offset)
    z_inner_bottom = 0.0950
    r_inner_max = r_max - wall_t
    r_inner_top = r_top - wall_t

    for i in range(bowl_steps, -1, -1):
        t = i / bowl_steps
        z = z_inner_bottom + t * (z_bowl_top - z_inner_bottom)
        if z <= z_max_pos:
            u = max(0.0, (z - z_inner_bottom) / (z_max_pos - z_inner_bottom))
            r = 0.0100 + (r_inner_max - 0.0100) * math.sin(u * math.pi * 0.5)
        else:
            u = (z - z_max_pos) / (z_bowl_top - z_max_pos)
            r = r_inner_max - (r_inner_max - r_inner_top) * (u ** 1.25)
        pts.append((max(0.0001, r), z))

    # Inner bowl bottom center
    pts.append((0.003, 0.0948))
    pts.append((0.0001, 0.0945))

    return pts

def create_wine_glass_mesh():
    profile_pts = generate_wine_glass_profile()
    bm = bmesh.new()

    profile_verts = [bm.verts.new((x, 0.0, z)) for x, z in profile_pts]
    profile_edges = [bm.edges.new((profile_verts[i], profile_verts[i + 1])) for i in range(len(profile_verts) - 1)]

    # Spin profile around Z-axis
    spin_geom = profile_verts + profile_edges
    bmesh.ops.spin(
        bm,
        geom=spin_geom,
        axis=(0.0, 0.0, 1.0),
        cent=(0.0, 0.0, 0.0),
        angle=math.pi * 2.0,
        steps=64,
        use_duplicate=False
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    bm.normal_update()

    mesh = bpy.data.meshes.new("WineGlassMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("WineGlass", mesh)
    bpy.context.collection.objects.link(obj)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj

def apply_brownish_gray_glass_material(obj):
    mat = bpy.data.materials.new(name="TintedGlass_BrownishGray")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_mix = nodes.new(type='ShaderNodeMixShader')
    node_trans = nodes.new(type='ShaderNodeBsdfTransparent')
    node_principled = nodes.new(type='ShaderNodeBsdfPrincipled')

    # Semi-transparent brownish-gray tint colors
    trans_tint = (0.32, 0.26, 0.22, 1.0)
    base_tint = (0.22, 0.17, 0.14, 1.0)

    node_trans.inputs['Color'].default_value = trans_tint

    if "Base Color" in node_principled.inputs:
        node_principled.inputs["Base Color"].default_value = base_tint
    if "Roughness" in node_principled.inputs:
        node_principled.inputs["Roughness"].default_value = 0.03
    if "IOR" in node_principled.inputs:
        node_principled.inputs["IOR"].default_value = 1.52
    if "Alpha" in node_principled.inputs:
        node_principled.inputs["Alpha"].default_value = 0.55
    if "Transmission Weight" in node_principled.inputs:
        node_principled.inputs["Transmission Weight"].default_value = 0.6
    elif "Transmission" in node_principled.inputs:
        node_principled.inputs["Transmission"].default_value = 0.6

    # Mix transparent and glossy principled shader for translucent glass look
    node_mix.inputs['Factor'].default_value = 0.55

    links = mat.node_tree.links
    links.new(node_trans.outputs['BSDF'], node_mix.inputs[1])
    links.new(node_principled.outputs['BSDF'], node_mix.inputs[2])
    links.new(node_mix.outputs['Shader'], node_output.inputs['Surface'])

    if hasattr(mat, "blend_method"):
        mat.blend_method = 'BLEND'

    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def main():
    clear_scene()
    wine_glass = create_wine_glass_mesh()
    apply_brownish_gray_glass_material(wine_glass)

    bpy.context.view_layer.objects.active = wine_glass
    wine_glass.select_set(True)

if __name__ == "__main__":
    main()