import math
import bmesh
import bpy
import mathutils


def clear_scene():
    """Clear default scene objects and materials."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    for mesh in bpy.data.meshes:
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)

    for mat in bpy.data.materials:
        if mat.users == 0:
            bpy.data.materials.remove(mat)

    bpy.context.scene.cursor.location = (0, 0, 0)


def build_organic_pebble(name, scale_factors, noise_amplitude=1.0, seed_shift=0.0):
    """Generates an organic, smooth pebble mesh using quad-sphere topology and parametric deformation."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Base quad sphere topology via bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide(bm, verts=bm.verts[:], edges=bm.edges[:], faces=bm.faces[:], cuts=4, smooth=1.0)
    bm.to_mesh(mesh)
    bm.free()

    # Project to unit sphere
    for v in mesh.vertices:
        v.co.normalize()

    sx, sy, sz = scale_factors

    # Apply organic pebble deformation
    for v in mesh.vertices:
        nx, ny, nz = v.co.x, v.co.y, v.co.z

        # Asymmetric organic taper (pebble is slightly wider at one end)
        taper_x = 1.0 + 0.14 * nx - 0.06 * (nx ** 2)
        taper_y = 1.0 - 0.06 * nx + 0.03 * (ny ** 2)

        # Multi-frequency smooth harmonic noise for organic rock erosion undulations
        s = seed_shift
        n1 = 0.06 * math.sin(2.4 * nx + 1.8 * ny + 1.3 * nz + s)
        n2 = 0.03 * math.cos(4.8 * nx - 3.3 * ny + 2.6 * nz + s * 1.5)
        n3 = 0.015 * math.sin(8.5 * nx + 7.2 * ny + 6.1 * nz + s * 2.0)

        r_mod = 1.0 + (n1 + n2 + n3) * noise_amplitude

        # Flat top and bottom profile characteristic of river pebbles
        z_abs = abs(nz)
        z_flatten = math.copysign(math.pow(z_abs, 0.90), nz) if z_abs > 1e-4 else nz

        vx = nx * sx * taper_x * r_mod
        vy = ny * sy * taper_y * r_mod
        vz = z_flatten * sz * (1.0 + 0.05 * math.sin(2.2 * nx + 0.5 * ny)) * r_mod

        v.co = mathutils.Vector((vx, vy, vz))

    mesh.update()

    # Apply Subdivision Surface modifier for high geometric detail & smoothness
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 3

    bpy.ops.object.modifier_apply(modifier=subsurf.name)
    bpy.ops.object.shade_smooth()

    return obj


def create_outer_material():
    """Creates translucent pale white-to-cream material."""
    mat = bpy.data.materials.new(name="Translucent_Cream_Pebble")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        def safe_set(inp_name, val):
            if inp_name in bsdf.inputs:
                bsdf.inputs[inp_name].default_value = val

        safe_set("Base Color", (0.96, 0.94, 0.89, 1.0))
        safe_set("Roughness", 0.14)
        safe_set("Subsurface Weight", 0.8)
        safe_set("Subsurface Color", (0.98, 0.92, 0.83, 1.0))
        safe_set("Subsurface Radius", (1.2, 0.9, 0.6))
        safe_set("Transmission Weight", 0.3)
        safe_set("IOR", 1.48)

    return mat


def create_inner_material():
    """Creates soft glowing inner luminescence core material."""
    mat = bpy.data.materials.new(name="Inner_Luminescence_Core")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        def safe_set(inp_name, val):
            if inp_name in bsdf.inputs:
                bsdf.inputs[inp_name].default_value = val

        safe_set("Base Color", (1.0, 0.95, 0.82, 1.0))
        safe_set("Emission Color", (1.0, 0.91, 0.74, 1.0))
        safe_set("Emission Strength", 4.5)

    return mat


def main():
    clear_scene()

    # Create Outer Shell (Smooth flat elongated organic pebble rock)
    outer_pebble = build_organic_pebble(
        name="Smooth_White_Pebble_Outer",
        scale_factors=(1.6, 1.05, 0.48),
        noise_amplitude=1.0,
        seed_shift=0.0
    )

    # Create Inner Glowing Core (Scaled-down internal luminescent core)
    inner_core = build_organic_pebble(
        name="Pebble_Inner_Luminescence_Core",
        scale_factors=(1.15, 0.72, 0.30),
        noise_amplitude=0.7,
        seed_shift=1.5
    )

    # Parent inner core to outer pebble shell
    inner_core.parent = outer_pebble

    # Assign materials
    mat_outer = create_outer_material()
    mat_inner = create_inner_material()

    outer_pebble.data.materials.append(mat_outer)
    inner_core.data.materials.append(mat_inner)

    # Set active object back to the main pebble shell
    bpy.context.view_layer.objects.active = outer_pebble
    outer_pebble.select_set(True)


main()