import bpy
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh_data in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh_data, do_unlink=True)

def create_coral_material():
    mat = bpy.data.materials.new(name="LeatherCoral_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    output_node.location = (400, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-800, 0)

    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.location = (-600, 0)
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    # Large scale organic color variation
    noise_col = nodes.new(type='ShaderNodeTexNoise')
    noise_col.location = (-400, 100)
    noise_col.inputs['Scale'].default_value = 3.5
    noise_col.inputs['Detail'].default_value = 8.0
    noise_col.inputs['Roughness'].default_value = 0.65
    links.new(mapping.outputs['Vector'], noise_col.inputs['Vector'])

    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.location = (-150, 100)
    ramp = color_ramp.color_ramp
    
    # Palette: Dark olive green -> Olive green midtone -> Warm sandy brown
    ramp.elements[0].position = 0.15
    ramp.elements[0].color = (0.20, 0.25, 0.11, 1.0)

    ramp.elements[1].position = 0.85
    ramp.elements[1].color = (0.75, 0.59, 0.37, 1.0)

    e_mid = ramp.elements.new(0.48)
    e_mid.color = (0.46, 0.43, 0.22, 1.0)

    links.new(noise_col.outputs['Fac'], color_ramp.inputs['Fac'])

    # Micro bump for fine granular surface texture
    noise_bump = nodes.new(type='ShaderNodeTexNoise')
    noise_bump.location = (-400, -200)
    noise_bump.inputs['Scale'].default_value = 75.0
    noise_bump.inputs['Detail'].default_value = 10.0
    noise_bump.inputs['Roughness'].default_value = 0.85
    links.new(mapping.outputs['Vector'], noise_bump.inputs['Vector'])

    bump = nodes.new(type='ShaderNodeBump')
    bump.location = (-150, -200)
    bump.inputs['Strength'].default_value = 0.45
    bump.inputs['Distance'].default_value = 0.012
    links.new(noise_bump.outputs['Fac'], bump.inputs['Height'])

    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.88

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.22
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.22

    if 'Subsurface Radius' in bsdf.inputs:
        bsdf.inputs['Subsurface Radius'].default_value = (0.6, 0.4, 0.25)

    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def build_leather_coral_mesh():
    # Grid resolution for smooth, thick organic geometry
    S = 96           # Sector resolution (around full 360 deg)
    R_top = 24       # Top capitulum surface rings
    R_margin = 8     # Rounded outer margin lip rings
    R_under = 16     # Underside transition rings
    R_stalk = 12     # Pedicel stalk vertical rings

    verts = []
    faces = []

    def get_R_max(theta):
        # Broad lobed outline with 5 prominent fleshy lobed sections
        return 2.1 * (1.0 + 0.18 * math.sin(5 * theta + 0.2) + 0.10 * math.cos(3 * theta - 0.5) + 0.05 * math.sin(8 * theta))

    def get_z_spire(r, theta):
        # Organic rounded central spire blending naturally into the central mound
        shape = math.exp(-((r / 0.52) ** 1.6))
        asymmetry = 1.0 + 0.14 * math.cos(4 * theta + 0.3) + 0.08 * math.sin(2 * theta - 0.4)
        return 0.72 * shape * asymmetry

    def get_z_top(u, theta, R_max):
        r = u * R_max
        x = r * math.cos(theta)
        y = r * math.sin(theta)

        # Smooth, fleshy central spire rising from center
        z_spire = get_z_spire(r, theta)

        # Thick, fleshy radiating lobed folds (Sarcophyton capitulum shape)
        z_dish = 0.18 * (u ** 1.3)
        z_lobes = 0.26 * (u ** 1.6) * (math.sin(5 * theta + 0.3 * math.sin(3 * theta)) + 0.35 * math.cos(10 * theta))
        
        # Micro granular polyp bump displacement on top surface
        z_polyps = 0.022 * math.sin(25 * x) * math.cos(25 * y) + 0.012 * math.sin(50 * x + 30 * y)

        z_stalk_top = 0.42
        return z_stalk_top + z_spire + z_dish + z_lobes + z_polyps

    def get_thickness(theta):
        # Fleshy volume thickness at outer edge
        return 0.30 + 0.08 * (math.sin(5 * theta) ** 2)

    # 1. --- Top Center Vertex ---
    center_top_z = get_z_top(0.0, 0.0, get_R_max(0.0))
    verts.append(Vector((0.0, 0.0, center_top_z)))
    center_top_idx = 0

    # 2. --- Top Capitulum Rings ---
    grid_top = []
    for i in range(1, R_top + 1):
        u = i / R_top
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            r = u * R_max
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = get_z_top(u, theta, R_max)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_top.append(ring_verts)

    # Connect top center to ring 0
    for j in range(S):
        j_next = (j + 1) % S
        faces.append([center_top_idx, grid_top[0][j], grid_top[0][j_next]])

    # Connect top surface rings
    for i in range(R_top - 1):
        r_curr = grid_top[i]
        r_next = grid_top[i + 1]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([r_curr[j], r_next[j], r_next[j_next], r_curr[j_next]])

    # 3. --- Thick Rounded Outer Margin (Lip Roll) ---
    grid_margin = []
    last_top_ring = grid_top[-1]
    for k in range(1, R_margin + 1):
        phi = (k / (R_margin + 1)) * math.pi  # Arc from top edge (phi=0) around to bottom edge (phi=pi)
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            z_top_edge = get_z_top(1.0, theta, R_max)
            thickness = get_thickness(theta)

            # Smooth rounded semi-circular lip profile projecting outward and rolling under
            r_ext = (thickness / 2.0) * math.sin(phi)
            r = R_max + r_ext
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = z_top_edge - (thickness / 2.0) * (1.0 - math.cos(phi))

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_margin.append(ring_verts)

    # Stitch top ring to margin rings
    prev_ring = last_top_ring
    for k in range(R_margin):
        curr_ring = grid_margin[k]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], curr_ring[j], curr_ring[j_next], prev_ring[j_next]])
        prev_ring = curr_ring

    # 4. --- Fleshy Underside Rings ---
    grid_under = []
    last_margin_ring = grid_margin[-1]
    stalk_top_z = 0.42
    stalk_r_factor = 0.35

    for m in range(1, R_under + 1):
        v = m / (R_under + 1)  # v from 0 (margin bottom) to 1 (stalk top)
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            thickness = get_thickness(theta)
            z_top_edge = get_z_top(1.0, theta, R_max)
            z_margin_bottom = z_top_edge - thickness

            r_stalk_top = R_max * stalk_r_factor
            r = R_max * (1.0 - v) + r_stalk_top * v
            x = r * math.cos(theta)
            y = r * math.sin(theta)

            # Organic sagging curve on the underside
            sag = 0.10 * math.sin(math.pi * v)
            z = z_margin_bottom * (1.0 - v) + stalk_top_z * v - sag

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_under.append(ring_verts)

    # Stitch margin to underside rings
    prev_ring = last_margin_ring
    for m in range(R_under):
        curr_ring = grid_under[m]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], curr_ring[j], curr_ring[j_next], prev_ring[j_next]])
        prev_ring = curr_ring

    # 5. --- Pedicel Stalk Rings ---
    grid_stalk = []
    last_under_ring = grid_under[-1]

    for n in range(1, R_stalk + 1):
        w = n / R_stalk  # w from 0 (stalk top) to 1 (ground base)
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            r_stalk_top = R_max * stalk_r_factor

            # Subtle trunk fluting and slight taper toward ground base
            fluting = 1.0 + 0.05 * math.sin(6 * theta)
            r = r_stalk_top * (1.0 - 0.18 * w) * fluting
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = stalk_top_z * (1.0 - w)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_stalk.append(ring_verts)

    # Stitch underside to stalk rings
    prev_ring = last_under_ring
    for n in range(R_stalk):
        curr_ring = grid_stalk[n]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], curr_ring[j], curr_ring[j_next], prev_ring[j_next]])
        prev_ring = curr_ring

    # 6. --- Bottom Stalk Base Cap (at z=0) ---
    bottom_center_idx = len(verts)
    verts.append(Vector((0.0, 0.0, 0.0)))
    last_stalk_ring = grid_stalk[-1]
    for j in range(S):
        j_next = (j + 1) % S
        faces.append([bottom_center_idx, last_stalk_ring[j_next], last_stalk_ring[j]])

    # Build Blender mesh
    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    return mesh

def main():
    clear_scene()

    coral_mesh = build_leather_coral_mesh()
    coral_obj = bpy.data.objects.new("LeatherCoral", coral_mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Add Subdivision Surface Modifier for smooth, fleshy tissue curves
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    material = create_coral_material()
    coral_obj.data.materials.append(material)

    coral_obj.location = (0.0, 0.0, 0.0)

if __name__ == "__main__":
    main()
