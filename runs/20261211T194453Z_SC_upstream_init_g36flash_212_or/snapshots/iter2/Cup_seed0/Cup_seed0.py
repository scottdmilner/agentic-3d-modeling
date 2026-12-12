import math
import bmesh
import bpy

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)


def create_ceramic_material(name, color_rgba, roughness=0.3):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = color_rgba
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


# Create materials
# Dark gray-blue exterior (subtle dark slate blue)
mat_exterior = create_ceramic_material(
    "Mat_Exterior_DarkGrayBlue",
    (0.012, 0.022, 0.045, 1.0),
    roughness=0.35,
)

# Light gray interior and rim
mat_interior = create_ceramic_material(
    "Mat_Interior_LightGray",
    (0.45, 0.47, 0.50, 1.0),
    roughness=0.25,
)

# Mesh & Object setup
mesh = bpy.data.meshes.new("DrinkingCupMesh")
obj = bpy.data.objects.new("DrinkingCup", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.data.materials.append(mat_exterior)  # Material 0: Exterior
obj.data.materials.append(mat_interior)  # Material 1: Interior/Rim

bm = bmesh.new()

segments = 64

# Profile for a slightly tapered cylindrical cup (Radius, Height, Material Index)
# Straight-walled cylinder tapering very slightly inward toward base
profile = [
    # Flat base bottom
    (0.000, 0.000, 0),
    (0.390, 0.000, 0),
    (0.405, 0.002, 0),  # Tight base edge corner
    (0.410, 0.012, 0),  # Chamfer to wall
    # Very slight taper on exterior wall (0.415 at bottom -> 0.450 at rim)
    (0.420, 0.150, 0),
    (0.435, 0.650, 0),
    (0.450, 1.140, 0),
    # Rim top transition (Material index 1 for light gray rim)
    (0.450, 1.170, 1),
    (0.444, 1.185, 1),
    (0.434, 1.185, 1),
    (0.426, 1.170, 1),
    # Inner wall & floor
    (0.410, 0.650, 1),
    (0.390, 0.120, 1),
    (0.380, 0.065, 1),
    (0.370, 0.060, 1),
    (0.000, 0.060, 1),
]

ring_verts = []

for r, z, mat_idx in profile:
    if r == 0.0:
        v = bm.verts.new((0.0, 0.0, z))
        ring_verts.append([v])
    else:
        ring = []
        for i in range(segments):
            angle = 2.0 * math.pi * i / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        ring_verts.append(ring)

# Connect profile rings
for p_idx in range(len(profile) - 1):
    r1, z1, mat1 = profile[p_idx]
    r2, z2, mat2 = profile[p_idx + 1]
    mat_idx = mat2

    ring1 = ring_verts[p_idx]
    ring2 = ring_verts[p_idx + 1]

    if r1 == 0.0:
        v_center = ring1[0]
        for i in range(segments):
            i_next = (i + 1) % segments
            if z1 == 0.0:
                f = bm.faces.new((ring2[i_next], ring2[i], v_center))
            else:
                f = bm.faces.new((v_center, ring2[i], ring2[i_next]))
            f.material_index = mat_idx
    elif r2 == 0.0:
        v_center = ring2[0]
        for i in range(segments):
            i_next = (i + 1) % segments
            f = bm.faces.new((ring1[i], ring1[i_next], v_center))
            f.material_index = mat_idx
    else:
        for i in range(segments):
            i_next = (i + 1) % segments
            f = bm.faces.new((ring1[i], ring1[i_next], ring2[i_next], ring2[i]))
            f.material_index = mat_idx

bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add subdivision surface modifier
subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.render_levels = 2
subsurf.levels = 2

obj.select_set(True)
bpy.context.view_layer.objects.active = obj