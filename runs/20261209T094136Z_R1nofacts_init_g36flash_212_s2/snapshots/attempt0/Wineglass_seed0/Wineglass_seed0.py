import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def sample_arc(center_x, center_z, radius, start_angle, end_angle, steps=8):
    """Generate points along a circular arc in the XZ plane."""
    pts = []
    for i in range(steps + 1):
        a = start_angle + (end_angle - start_angle) * (i / steps)
        x = center_x + radius * math.cos(a)
        z = center_z + radius * math.sin(a)
        pts.append((max(0.0, x), z))
    return pts

def generate_wine_glass_profile():
    """Generates 2D cross-section points (X, Z) for the wine glass."""
    pts = []

    # 1. Base Underside (recessed center cavity)
    pts.append((0.0, 0.0018))
    pts.append((0.018, 0.0020))
    pts.append((0.035, 0.0006))

    # 2. Outer Base Disc Rim (wide flat base disc)
    pts.extend(sample_arc(0.040, 0.0015, 0.0015, -math.pi * 0.5, 0.0, steps=4))
    pts.extend(sample_arc(0.040, 0.0015, 0.0015, 0.0, math.pi * 0.5, steps=4))

    # Sloped top face of main base disc
    pts.append((0.032, 0.0042))
    pts.append((0.024, 0.0058))

    # 3. Stacked Disc Base Structure (3 decorative tiered discs below stem)
    # Disc 1 (Bottom, largest disc ring)
    pts.extend(sample_arc(0.021, 0.0090, 0.0035, -math.pi * 0.6, math.pi * 0.4, steps=8))
    pts.append((0.0175, 0.0125))  # Step groove

    # Disc 2 (Middle disc ring)
    pts.extend(sample_arc(0.0155, 0.0155, 0.0030, -math.pi * 0.6, math.pi * 0.4, steps=8))
    pts.append((0.0125, 0.0185))  # Step groove

    # Disc 3 (Top disc ring)
    pts.extend(sample_arc(0.0105, 0.0215, 0.0025, -math.pi * 0.6, math.pi * 0.4, steps=8))
    pts.append((0.0070, 0.0240))  # Step transition

    # Transition collar to stem
    pts.append((0.0048, 0.0265))
    pts.append((0.0036, 0.0300))

    # 4. Vertical Stem (slender vertical cylinder with elegant slight taper)
    stem_steps = 16
    z_stem_start, z_stem_end = 0.0300, 0.1020
    for i in range(1, stem_steps):
        t = i / stem_steps
        z = z_stem_start + t * (z_stem_end - z_stem_start)
        # Subtle taper inward near middle
        r = 0.0034 + 0.0008 * (t - 0.5)**2
        pts.append((r, z))

    # 5. Stem-to-Bowl Base Junction
    pts.append((0.0042, 0.1035))
    pts.append((0.0065, 0.1070))
    pts.append((0.0105, 0.1110))
    pts.append((0.0160, 0.1150))

    # 6. Bowl Outer Curve (Wide rounded balloon bowl tapering toward top rim)
    bowl_steps = 36
    z_bowl_bottom = 0.1150
    z_bowl_top = 0.2150
    r_max = 0.0480      # Max bowl width radius (9.6cm diameter)
    r_top = 0.0365      # Tapered rim radius (7.3cm diameter)
    z_max_pos = 0.1480  # Height of maximum width

    for i in range(1, bowl_steps + 1):
        t = i / bowl_steps
        z = z_bowl_bottom + t * (z_bowl_top - z_bowl_bottom)
        if z <= z_max_pos:
            u = (z - z_bowl_bottom) / (z_max_pos - z_bowl_bottom)
            r = 0.0160 + (r_max - 0.0160) * math.sin(u * math.pi * 0.5)
        else:
            u = (z - z_max_pos) / (z_bowl_top - z_max_pos)
            r = r_max - (r_max - r_top) * (u ** 1.35)
        pts.append((r, z))

    # 7. Rim Lip (Smooth rounded top edge)
    wall_t = 0.0016  # 1.6mm glass wall thickness
    for i in range(1, 7):
        ang = (i / 6.0) * math.pi
        r = (r_top - wall_t * 0.5) + (wall_t * 0.5) * math.cos(ang)
        z = z_bowl_top + (wall_t * 0.5) * math.sin(ang)
        pts.append((r, z))

    # 8. Bowl Inner Curve (Offset inward by wall thickness)
    z_inner_bottom = 0.1170
    r_inner_max = r_max - wall_t
    r_inner_top = r_top - wall_t

    for i in range(bowl_steps, -1, -1):
        t = i / bowl_steps
        z = z_inner_bottom + t * (z_bowl_top - z_inner_bottom)
        if z <= z_max_pos:
            u = (z - z_inner_bottom) / (z_max_pos - z_inner_bottom)
            r = 0.0120 + (r_inner_max - 0.0120) * math.sin(max(0.0, u) * math.pi * 0.5)
        else:
            u = (z - z_max_pos) / (z_bowl_top - z_max_pos)
            r = r_inner_max - (r_inner_max - r_inner_top) * (u ** 1.35)
        pts.append((max(0.0, r), z))

    # Inner bowl bottom center
    pts.append((0.004, 0.1168))
    pts.append((0.0, 0.1166))

    return pts

def create_wine_glass_mesh():
    profile_pts = generate_wine_glass_profile()

    bm = bmesh.new()

    # Create vertices along profile line (in XZ plane, Y=0)
    profile_verts = []
    for x, z in profile_pts:
        v = bm.verts.new((x, 0.0, z))
        profile_verts.append(v)

    # Create profile edges
    profile_edges = []
    for i in range(len(profile_verts) - 1):
        e = bm.edges.new((profile_verts[i], profile_verts[i + 1]))
        profile_edges.append(e)

    # Spin profile around Z-axis (64 steps for smooth circular surface)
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

    # Weld center vertices at (0, 0, Z) to close top and bottom caps cleanly
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0003)

    # Recalculate normals outwards
    bmesh.ops.normal_update_coords(bm)
    bmesh.ops.reorient_faces(bm, faces=bm.faces)

    # Write to Blender mesh
    mesh = bpy.data.meshes.new("WineGlassMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("WineGlass", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def apply_brownish_gray_glass_material(obj):
    mat = bpy.data.materials.new(name="TintedGlass_BrownishGray")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        # Brownish-gray translucent tint color
        tint_rgb = (0.35, 0.30, 0.27, 1.0)
        
        bsdf.inputs["Base Color"].default_value = tint_rgb
        
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.02
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.52

        # Transmission setting across Blender versions (4.x / 5.0)
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.92
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = 0.92

    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def main():
    clear_scene()
    wine_glass = create_wine_glass_mesh()
    apply_brownish_gray_glass_material(wine_glass)

    # Set as active and selected object at origin
    bpy.context.view_layer.objects.active = wine_glass
    wine_glass.select_set(True)

if __name__ == "__main__":
    main()