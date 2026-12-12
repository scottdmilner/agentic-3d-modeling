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

    # 1. Base Underside Recess (Center cavity sitting on ground plane)
    pts.append((0.0001, 0.0010))
    pts.append((0.015, 0.0015))
    pts.append((0.038, 0.0005))

    # 2. Outer Base Disc Rim (Wide flat base disc outer edge)
    pts.append((0.044, 0.0005))
    pts.append((0.045, 0.0025))
    pts.append((0.042, 0.0045))

    # Top surface of wide flat base disc sloping inward
    pts.append((0.026, 0.0060))

    # 3. Stacked Disc Base Structure (3 tiered decorative rings below stem)
    # Tier 1 (Bottom stacked ring)
    pts.extend(sample_arc(0.021, 0.0090, 0.0035, -math.pi * 0.45, math.pi * 0.4, steps=6))
    pts.append((0.017, 0.0125))

    # Tier 2 (Middle stacked ring)
    pts.extend(sample_arc(0.015, 0.0150, 0.0030, -math.pi * 0.45, math.pi * 0.4, steps=6))
    pts.append((0.011, 0.0180))

    # Tier 3 (Top stacked ring)
    pts.extend(sample_arc(0.009, 0.0205, 0.0025, -math.pi * 0.45, math.pi * 0.4, steps=6))
    pts.append((0.006, 0.0235))

    # Transition collar to stem
    pts.append((0.0042, 0.0260))
    pts.append((0.0035, 0.0300))

    # 4. Vertical Stem (Slender vertical cylinder with subtle aesthetic waist taper)
    stem_steps = 16
    z_stem_start, z_stem_end = 0.030, 0.100
    for i in range(1, stem_steps):
        t = i / stem_steps
        z = z_stem_start + t * (z_stem_end - z_stem_start)
        r = 0.0033 + 0.0006 * (t - 0.5)**2
        pts.append((r, z))

    # 5. Stem-to-Bowl Base Junction
    pts.append((0.0038, 0.1020))
    pts.append((0.0060, 0.1060))
    pts.append((0.0110, 0.1100))
    pts.append((0.0180, 0.1150))

    # 6. Outer Bowl Curve (Wide rounded balloon bowl tapering toward top rim)
    bowl_steps = 32
    z_bowl_bottom = 0.1150
    z_bowl_top = 0.2150
    r_max = 0.0480      # Max bowl width radius
    r_top = 0.0360      # Tapered rim radius
    z_max_pos = 0.1500  # Height of maximum bowl width

    for i in range(1, bowl_steps + 1):
        t = i / bowl_steps
        z = z_bowl_bottom + t * (z_bowl_top - z_bowl_bottom)
        if z <= z_max_pos:
            u = (z - z_bowl_bottom) / (z_max_pos - z_bowl_bottom)
            r = 0.0180 + (r_max - 0.0180) * math.sin(u * math.pi * 0.5)
        else:
            u = (z - z_max_pos) / (z_bowl_top - z_max_pos)
            r = r_max - (r_max - r_top) * (u ** 1.3)
        pts.append((r, z))

    # 7. Rim Lip (Smooth rounded top lip)
    wall_t = 0.0016  # Glass wall thickness
    for i in range(1, 7):
        ang = (i / 6.0) * math.pi
        r = (r_top - wall_t * 0.5) + (wall_t * 0.5) * math.cos(ang)
        z = z_bowl_top + (wall_t * 0.5) * math.sin(ang)
        pts.append((r, z))

    # 8. Inner Bowl Curve (Offset inward by wall thickness)
    z_inner_bottom = 0.1180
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
            r = r_inner_max - (r_inner_max - r_inner_top) * (u ** 1.3)
        pts.append((max(0.0001, r), z))

    # Inner bowl bottom center cap point
    pts.append((0.003, 0.1178))
    pts.append((0.0001, 0.1176))

    return pts

def create_wine_glass_mesh():
    profile_pts = generate_wine_glass_profile()

    bm = bmesh.new()

    # Create profile vertices in XZ plane
    profile_verts = []
    for x, z in profile_pts:
        v = bm.verts.new((x, 0.0, z))
        profile_verts.append(v)

    # Create profile line segments
    profile_edges = []
    for i in range(len(profile_verts) - 1):
        e = bm.edges.new((profile_verts[i], profile_verts[i + 1]))
        profile_edges.append(e)

    # Spin 360 degrees around Z axis (64 segments for smooth cylindrical surface)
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

    # Weld center axis vertices
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)

    # Calculate mesh normals
    bm.normal_update()

    # Write bmesh to Blender mesh object
    mesh = bpy.data.meshes.new("WineGlassMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Set smooth shading on faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("WineGlass", mesh)
    bpy.context.collection.objects.link(obj)

    # Add Subdivision Surface modifier for smooth glass curvature
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj

def apply_brownish_gray_glass_material(obj):
    mat = bpy.data.materials.new(name="TintedGlass_BrownishGray")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        # Semi-transparent brownish-gray tint color
        tint_rgb = (0.38, 0.33, 0.29, 1.0)

        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = tint_rgb
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.02
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.52

        # Transmission property support across Blender API variants
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.95
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = 0.95

    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def main():
    clear_scene()
    wine_glass = create_wine_glass_mesh()
    apply_brownish_gray_glass_material(wine_glass)

    # Make active and selected object at scene origin
    bpy.context.view_layer.objects.active = wine_glass
    wine_glass.select_set(True)

if __name__ == "__main__":
    main()
