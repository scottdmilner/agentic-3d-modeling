import math
import bpy


def create_globular_cactus():
    # Clear all existing objects in the scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # Create a base cube to generate a pure quad-sphere cage
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    cactus_obj = bpy.context.active_object
    cactus_obj.name = "GlobularCactus"

    # Subdivide cube to build clean, grid-capped quad sphere topology
    sub_init = cactus_obj.modifiers.new(name="InitSubsurf", type="SUBSURF")
    sub_init.levels = 4
    sub_init.render_levels = 4
    bpy.ops.object.modifier_apply(modifier="InitSubsurf")

    mesh = cactus_obj.data

    # Parametric shape controls
    N_ribs = 14
    H_scale = 1.35  # Height scaling
    R_scale = 1.20  # Base radius scaling

    for v in mesh.vertices:
        x, y, z = v.co

        dist = math.sqrt(x * x + y * y + z * z)
        if dist < 1e-6:
            continue

        # Spherical mapping
        nx, ny, nz = x / dist, y / dist, z / dist
        nz_clamped = max(-1.0, min(1.0, nz))
        phi = math.asin(nz_clamped)  # Latitude [-pi/2, pi/2]
        theta = math.atan2(ny, nx)  # Longitude [-pi, pi]

        # Normalized vertical parameter t in [0, 1]
        t = (nz_clamped + 1.0) / 2.0

        # Organic helical twist along vertical axis
        twist_angle = 0.38 * math.sin(math.pi * t)
        theta_eff = theta + twist_angle

        # Rib profile: trigonometric wave with shaped crests and grooves
        rib_cos = math.cos(N_ribs * theta_eff)
        # Power shaping gives broad rounded rib crests and sharp, defined troughs
        rib_shaped = math.copysign(math.pow(abs(rib_cos), 0.58), rib_cos)

        # Smooth rib amplitude tapering towards apical and basal poles
        pole_taper = math.pow(math.cos(phi), 0.35)
        rib_amplitude = 0.22 * pole_taper

        # Globular / ovoid radial envelope (fuller middle, tapered top/bottom)
        r_envelope = R_scale * math.pow(math.cos(phi), 0.25)

        # Secondary organic vertical lobing along rib crests (areole swells)
        crest_mask = max(0.0, rib_cos)
        lobed_factor = 1.0 + 0.04 * crest_mask * math.cos(24.0 * math.pi * t)

        # Final radial displacement
        r_total = (r_envelope + rib_amplitude * rib_shaped) * lobed_factor

        # Base vertical elevation
        z_height = H_scale * math.sin(phi)

        # Apical depression (cactus top crown dip)
        if t > 0.65:
            dip_factor = math.pow((t - 0.65) / 0.35, 2.2)
            crown_decay = math.exp(-2.2 * r_total)
            z_height -= 0.28 * dip_factor * crown_decay

        # Gentle basal flattening
        if t < 0.12:
            base_flat = math.pow((0.12 - t) / 0.12, 2.0)
            z_height += 0.06 * base_flat

        # Set final deformed vertex coordinates
        v.co.x = r_total * math.cos(theta)
        v.co.y = r_total * math.sin(theta)
        v.co.z = z_height

    # Update geometry and enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    mesh.update()

    # Add final Subdivision Surface modifier for high-fidelity render geometry
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Create plain untextured white material
    mat = bpy.data.materials.new(name="PlainWhiteCactusMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.38
    cactus_obj.data.materials.append(mat)


create_globular_cactus()