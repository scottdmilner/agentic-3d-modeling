import math
import bpy

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create base cube primitive for all-quad topology (cubesphere base)
bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
obj = bpy.context.active_object
obj.name = "GlobularCactus_BaseMesh"

# Subdivide cube to generate a clean, high-density quad grid sphere
sub_mod = obj.modifiers.new(name="Subdiv_Base", type="SUBSURF")
sub_mod.levels = 5
sub_mod.render_levels = 5
bpy.ops.object.modifier_apply(modifier=sub_mod.name)

# Access mesh geometry
mesh = obj.data

# Normalize base vertices to a perfect unit sphere
for v in mesh.vertices:
    v.co.normalize()

# Parametric form parameters for globular/melon cactus shape
height_scale = 1.35
radius_scale = 1.05
num_ribs = 14
twist_angle = 0.42  # Helical rotation from top to bottom
pit_depth = 0.15  # Apical depression depth at center top
pit_width = 0.30  # Angular extent of apical pit
bottom_pit_depth = 0.06

# Procedurally deform quad grid vertices into globular ribbed cactus form
for v in mesh.vertices:
    x0, y0, z0 = v.co.x, v.co.y, v.co.z

    # Spherical coordinates
    z_clamped = max(-1.0, min(1.0, z0))
    v_angle = math.acos(z_clamped)  # Polar angle: 0 at top apex, pi at base
    phi = math.atan2(y0, x0)  # Azimuthal angle [-pi, pi]

    # Apical depression at top center (smooth pit dipping inward at apex)
    pit = pit_depth * math.exp(-((v_angle / pit_width) ** 2))

    # Base indentation at bottom center
    bottom_pit = bottom_pit_depth * math.exp(
        -(((math.pi - v_angle) / 0.35) ** 2)
    )

    # Rib depth tapering toward poles
    rib_taper = math.sin(v_angle) ** 0.65
    rib_amp = 0.22 * rib_taper

    # Vertical lobing undulation along ribs (melon-like segments)
    notch_freq = 28.0
    notch_wave = math.sin(notch_freq * v_angle)
    notch_amp = 0.025 * rib_taper

    # Twisted angle around longitudinal axis for helical ribs
    angle = phi + twist_angle * (0.5 - 0.5 * math.cos(v_angle))

    # Rib profile: broad lobed crests and deep narrow channels
    x_rib = num_ribs * angle
    cos1 = math.cos(x_rib)
    cos2 = math.cos(2.0 * x_rib)
    f_rib = (cos1 + 0.28 * cos2) / 1.28

    # Radial displacement factor combining apex pit, rib lobes, and segment notches
    disp = (
        1.0
        - pit
        - bottom_pit
        + rib_amp * f_rib
        + notch_amp * notch_wave * (f_rib + 0.3)
    )

    # Position scaled into globular ovoid shape with central apical pit
    px = x0 * disp * radius_scale
    py = y0 * disp * radius_scale
    pz = z0 * disp * height_scale

    v.co = (px, py, pz)

mesh.update()

# Apply smooth shading
bpy.ops.object.shade_smooth()

# Add final Subdivision Surface Modifier for smooth organic curvature
subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 1
subsurf.render_levels = 2

# Apply Plain White Material (untextured clean geometry display)
mat = bpy.data.materials.new(name="PlainWhiteMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")
if principled:
    principled.inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1.0)
    principled.inputs["Roughness"].default_value = 0.35

obj.data.materials.append(mat)