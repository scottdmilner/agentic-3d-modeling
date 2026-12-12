import math
import bmesh
import bpy
from mathutils import Vector, noise

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

for block in [
    bpy.data.meshes,
    bpy.data.materials,
    bpy.data.cameras,
    bpy.data.lights,
]:
    for item in list(block):
        block.remove(item)


# ---------------------------------------------------------
# Deform function for organic, smooth pebble shape
# ---------------------------------------------------------
def deform_point(p, is_inner=False):
    length = p.length
    if length == 0:
        return Vector((0, 0, 0))

    norm_p = p.normalized()

    # Base proportions: elongated along X, medium Y, flattened Z
    scale_x = 1.65
    scale_y = 1.10
    scale_z = 0.45

    x = p.x * scale_x
    y = p.y * scale_y
    z = p.z * scale_z

    # Asymmetry: Taper along X axis (one end broader, one end narrower)
    x_factor = x / scale_x
    taper = 1.0 - 0.20 * x_factor
    y *= taper
    z *= taper**0.8

    # Gentle organic curve in XY plane
    y += 0.14 * (1.0 - x_factor**2)

    # Flatten top and bottom with natural surface variation
    if z > 0:
        z *= 0.92 + 0.08 * math.sin(x_factor * math.pi * 0.5)
    else:
        z *= 0.85

    # Organic noise displacement for tumbled river-pebble contours
    v1 = Vector((x * 0.85, y * 1.05, z * 1.8))
    n1 = noise.noise(v1, noise_basis=noise.types.STDPERLIN)

    v2 = Vector((x * 2.1 + 4.0, y * 2.1 + 2.0, z * 3.2 + 1.5))
    n2 = noise.noise(v2, noise_basis=noise.types.STDPERLIN)

    disp = n1 * 0.12 + n2 * 0.035
    out_pos = Vector((x, y, z)) + norm_p * disp

    if is_inner:
        # Inner core is a scaled inner shell for luminescence
        out_pos *= 0.65

    return out_pos


# ---------------------------------------------------------
# Material creation
# ---------------------------------------------------------
def create_outer_material():
    mat = bpy.data.materials.new(name="Pebble_Outer_Translucent")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (300, 0)

    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)

    def set_val(name, val):
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = val

    # Pale white-to-cream surface properties
    set_val("Base Color", (0.95, 0.93, 0.88, 1.0))
    set_val("Roughness", 0.15)
    set_val("IOR", 1.48)

    # Subsurface translucency setup
    set_val("Subsurface Weight", 0.5)
    set_val("Subsurface Scale", 0.25)
    set_val("Subsurface Color", (0.98, 0.91, 0.80, 1.0))
    set_val("Subsurface Radius", (1.0, 0.85, 0.65))

    mat.node_tree.links.new(bsdf.outputs["BSDF"], node_out.inputs["Surface"])
    return mat


def create_inner_material():
    mat = bpy.data.materials.new(name="Pebble_Inner_Glow")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (300, 0)

    emission = nodes.new(type="ShaderNodeEmission")
    emission.location = (0, 0)
    # Warm glowing luminescence
    emission.inputs["Color"].default_value = (1.0, 0.85, 0.62, 1.0)
    emission.inputs["Strength"].default_value = 3.5

    mat.node_tree.links.new(
        emission.outputs["Emission"], node_out.inputs["Surface"]
    )
    return mat


# ---------------------------------------------------------
# Create Mesh Objects
# ---------------------------------------------------------
# 1. Outer Pebble Shell
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0)
pebble_outer = bpy.context.active_object
pebble_outer.name = "Pebble_Outer"

# Deform outer vertices
mesh_outer = pebble_outer.data
for v in mesh_outer.vertices:
    v.co = deform_point(v.co, is_inner=False)

mesh_outer.update()

# Set smooth shading
for poly in mesh_outer.polygons:
    poly.use_smooth = True

# Add Subsurf modifier for smooth surface
subsurf_out = pebble_outer.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_out.levels = 2
subsurf_out.render_levels = 2

# Assign outer translucent material
mat_outer = create_outer_material()
pebble_outer.data.materials.append(mat_outer)

# 2. Inner Glowing Core
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1.0)
pebble_inner = bpy.context.active_object
pebble_inner.name = "Pebble_Inner_Core"

# Deform inner vertices
mesh_inner = pebble_inner.data
for v in mesh_inner.vertices:
    v.co = deform_point(v.co, is_inner=True)

mesh_inner.update()

# Set smooth shading
for poly in mesh_inner.polygons:
    poly.use_smooth = True

subsurf_in = pebble_inner.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_in.levels = 1
subsurf_in.render_levels = 1

# Assign inner glowing material
mat_inner = create_inner_material()
pebble_inner.data.materials.append(mat_inner)

# Parent inner core to outer pebble
pebble_inner.parent = pebble_outer

# Select outer pebble as active object
bpy.ops.object.select_all(action="DESELECT")
pebble_outer.select_set(True)
bpy.context.view_layer.objects.active = pebble_outer