import math
import random
import bmesh
import bpy
import mathutils


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, float(t)))
    return (
        c1[0] + (c2[0] - c1[0]) * t,
        c1[1] + (c2[1] - c1[1]) * t,
        c1[2] + (c2[2] - c1[2]) * t,
    )


def create_honeycomb_coral():
    random.seed(42)

    # Base sphere with detailed subdivision for dense cellular vertex deformation
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=5, radius=1.0, location=(0, 0, 0)
    )
    obj = bpy.context.active_object
    obj.name = "HoneycombCoral"
    mesh = obj.data

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()
    bm.from_mesh(mesh)

    # 1. Transform sphere to rounded dome proportions
    for v in bm.verts:
        v.co.x *= 1.85
        v.co.y *= 1.75
        v.co.z = v.co.z * 0.95 + 0.35

    # 2. Flatten base smoothly with outward footprint flare
    for v in bm.verts:
        if v.co.z < 0.08:
            factor = max(0.0, v.co.z / 0.08)
            v.co.z = factor * v.co.z
            flare = 1.0 + 0.08 * (1.0 - factor)
            v.co.x *= flare
            v.co.y *= flare

    # Re-align bottom-most Z to zero boundary
    z_min = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= z_min

    bm.normal_update()

    # 3. Generate irregular Voronoi seed points distributed over dome surface
    num_seeds = 350
    seeds = []
    for i in range(num_seeds):
        phi = math.acos(1.0 - (i + 0.5) / num_seeds * 0.94)
        theta = math.pi * (1.0 + 5.0**0.5) * i

        sx = math.sin(phi) * math.cos(theta) * 1.85
        sy = math.sin(phi) * math.sin(theta) * 1.75
        sz = math.cos(phi) * 1.1 + 0.2

        # Organic seed placement jitter
        jx = random.uniform(-0.12, 0.12)
        jy = random.uniform(-0.12, 0.12)
        jz = random.uniform(-0.08, 0.08)

        seeds.append(mathutils.Vector((sx + jx, sy + jy, sz + jz)))

    kd = mathutils.kdtree.KDTree(len(seeds))
    for idx, s in enumerate(seeds):
        kd.insert(s, idx)
    kd.balance()

    # 4. Compute pitted cellular displacement and microporous surface details
    pit_factors = []
    r_cell = 0.22

    for v in bm.verts:
        pos = v.co.copy()
        norm = v.normal.copy()

        # Flat underside remains clean base contact
        if pos.z <= 0.02 and norm.z < -0.3:
            pit_factors.append(0.5)
            continue

        results = kd.find_n(pos, 2)
        d1 = results[0][2]
        d2 = results[1][2]

        cell_ratio = min(d1 / r_cell, 1.0)
        pit_profile = math.pow(cell_ratio, 0.75)

        edge_dist = d2 - d1
        rim_ridge = math.exp(-((edge_dist / 0.04) ** 2))

        # Main cellular pit indentation and rim ridge accentuation
        pit_disp = -0.16 * (1.0 - pit_profile) + 0.035 * rim_ridge

        # Polyp bump clusters and microscopic porous noise
        polyp_noise = (
            math.sin(pos.x * 32.0 + pos.y * 18.0)
            * math.cos(pos.y * 28.0 + pos.z * 22.0)
            + math.sin(pos.z * 38.0 + pos.x * 14.0)
        ) * 0.012

        pore_noise = (
            math.sin(pos.x * 65.0) * math.sin(pos.y * 65.0) * math.sin(pos.z * 65.0)
        ) * 0.006

        macro_noise = (
            math.sin(pos.x * 2.2) * math.cos(pos.y * 2.2)
            + math.sin(pos.z * 3.5 + pos.x * 1.5)
        ) * 0.045

        height_fade = min(max(pos.z / 0.15, 0.0), 1.0)
        total_disp = (
            pit_disp + polyp_noise + pore_noise + macro_noise
        ) * height_fade

        v.co += norm * total_disp

        # Relative depth metric: 0.0 = deep pit interior, 1.0 = raised rim ridge
        depth_factor = pit_profile * (1.0 - 0.3 * rim_ridge) + 0.3 * rim_ridge
        depth_factor = min(max(depth_factor, 0.0), 1.0)
        pit_factors.append(depth_factor)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    bpy.ops.object.shade_smooth()

    # 5. Create vertex attribute for organic coloring (sandy beige to algae greenish pits)
    color_layer = mesh.color_attributes.new(
        name="PitColor", type="FLOAT_COLOR", domain="POINT"
    )

    c_green = (0.20, 0.27, 0.17)
    c_ochre = (0.55, 0.47, 0.35)
    c_beige = (0.84, 0.76, 0.62)

    for idx, f in enumerate(pit_factors):
        if f < 0.4:
            t = f / 0.4
            col = lerp_color(c_green, c_ochre, t)
        else:
            t = (f - 0.4) / 0.6
            col = lerp_color(c_ochre, c_beige, t)

        noise_var = random.uniform(-0.015, 0.015)
        r = min(max(col[0] + noise_var, 0.0), 1.0)
        g = min(max(col[1] + noise_var, 0.0), 1.0)
        b = min(max(col[2] + noise_var, 0.0), 1.0)

        color_layer.data[idx].color = (r, g, b, 1.0)

    return obj


def create_coral_material():
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (600, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 0)
    bsdf.inputs["Roughness"].default_value = 0.92

    # Color attribute node fetching procedurally baked pit depths
    attr = nodes.new("ShaderNodeAttribute")
    attr.location = (-300, 100)
    attr.attribute_name = "PitColor"

    # Secondary micro-surface procedural bump texture
    noise_bump = nodes.new("ShaderNodeTexNoise")
    noise_bump.location = (-300, -200)
    noise_bump.inputs["Scale"].default_value = 45.0
    noise_bump.inputs["Detail"].default_value = 4.0

    bump = nodes.new("ShaderNodeBump")
    bump.location = (0, -200)
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.008

    links.new(noise_bump.outputs["Factor"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    return mat


def main():
    setup_scene()

    coral_obj = create_honeycomb_coral()
    mat = create_coral_material()
    coral_obj.data.materials.append(mat)

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


if __name__ == "__main__":
    main()
