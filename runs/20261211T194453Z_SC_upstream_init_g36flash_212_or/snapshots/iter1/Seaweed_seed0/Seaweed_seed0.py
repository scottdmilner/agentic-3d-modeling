import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# Clear existing objects in scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create procedural seaweed material with gradient from dark base to green top
mat_seaweed = bpy.data.materials.new(name="Seaweed_Mat")
mat_seaweed.use_nodes = True
nodes = mat_seaweed.node_tree.nodes
links = mat_seaweed.node_tree.links

# Clear default nodes
nodes.clear()

# Create Shader Nodes
output = nodes.new('ShaderNodeOutputMaterial')
bsdf = nodes.new('ShaderNodeBsdfPrincipled')

tex_coord = nodes.new('ShaderNodeTexCoord')
sep_xyz = nodes.new('ShaderNodeSeparateXYZ')
map_range = nodes.new('ShaderNodeMapRange')
color_ramp = nodes.new('ShaderNodeValToRGB')

# Position nodes nicely
output.location = (400, 0)
bsdf.location = (150, 0)
color_ramp.location = (-100, 0)
map_range.location = (-300, 0)
sep_xyz.location = (-480, 0)
tex_coord.location = (-650, 0)

# Configure Map Range (Z height 0.0 to 2.2)
map_range.inputs['From Min'].default_value = 0.0
map_range.inputs['From Max'].default_value = 2.2

# Configure Color Ramp (Dark brownish-green base -> Rich kelp green -> Bright leaf tips)
ramp = color_ramp.color_ramp
ramp.elements[0].position = 0.0
ramp.elements[0].color = (0.015, 0.035, 0.01, 1.0)  # Dark base
ramp.elements[1].position = 0.20
ramp.elements[1].color = (0.03, 0.12, 0.04, 1.0)   # Deep green transition

e2 = ramp.elements.new(0.65)
e2.color = (0.05, 0.22, 0.07, 1.0)                 # Lush mid-blade green

e3 = ramp.elements.new(1.0)
e3.color = (0.09, 0.30, 0.09, 1.0)                 # Vibrantly lit tips

# Connect texture nodes to BSDF Base Color
links.new(tex_coord.outputs['Object'], sep_xyz.inputs['Vector'])
links.new(sep_xyz.outputs['Z'], map_range.inputs['Value'])
links.new(map_range.outputs['Result'], color_ramp.inputs['Factor'])
links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

# Material settings
bsdf.inputs['Roughness'].default_value = 0.2
if 'Subsurface Weight' in bsdf.inputs:
    bsdf.inputs['Subsurface Weight'].default_value = 0.25
elif 'Subsurface' in bsdf.inputs:
    bsdf.inputs['Subsurface'].default_value = 0.25

def build_seaweed():
    bm_master = bmesh.new()

    random.seed(101)

    # 1. Dark Holdfast Root Cluster (Base)
    num_roots = 36
    for r in range(num_roots):
        angle = (r / num_roots) * math.pi * 2 + random.uniform(-0.1, 0.1)
        dist = random.uniform(0.06, 0.20)
        height = random.uniform(0.12, 0.28)

        p0 = Vector((0, 0, height))
        p1 = Vector((math.cos(angle) * dist * 0.5, math.sin(angle) * dist * 0.5, height * 0.4))
        p2 = Vector((math.cos(angle) * dist, math.sin(angle) * dist, random.uniform(-0.02, 0.02)))

        segments = 8
        ring_sides = 6
        prev_verts = []
        p_prev_pos = p0

        for i in range(segments + 1):
            t = i / segments
            p = (1 - t)**2 * p0 + 2 * (1 - t) * t * p1 + t**2 * p2
            radius = (1.0 - t * 0.5) * random.uniform(0.018, 0.028)

            if i < segments:
                t_next = (i + 1) / segments
                p_next = (1 - t_next)**2 * p0 + 2 * (1 - t_next) * t_next * p1 + t_next**2 * p2
                tangent = (p_next - p).normalized()
            else:
                tangent = (p - p_prev_pos).normalized()
            p_prev_pos = p

            up = Vector((0, 0, 1)) if abs(tangent.z) < 0.85 else Vector((0, 1, 0))
            binormal = tangent.cross(up).normalized()
            normal = binormal.cross(tangent).normalized()

            ring_verts = []
            for s in range(ring_sides):
                a = (s / ring_sides) * math.pi * 2
                offset = (math.cos(a) * binormal + math.sin(a) * normal) * radius
                v = bm_master.verts.new(p + offset)
                ring_verts.append(v)

            if prev_verts:
                for s in range(ring_sides):
                    s_next = (s + 1) % ring_sides
                    bm_master.faces.new([prev_verts[s], prev_verts[s_next], ring_verts[s_next], ring_verts[s]])
            prev_verts = ring_verts

    # 2. Broad, Ruffled Seaweed Blades
    # Config format: (length, max_width, ruffle_freq, ruffle_amp, bend_curve, twist_total, rot_z, offset_z)
    blade_configs = [
        # Center tall broad fronds
        (2.40, 0.42, 12.0, 0.040, 0.25,  0.25, 0.0, 0.08),
        (2.55, 0.45, 14.0, 0.045, 0.20, -0.30, 0.8, 0.10),
        (2.30, 0.40, 13.0, 0.038, 0.28,  0.35, 1.9, 0.07),
        (2.25, 0.44, 15.0, 0.042, 0.22, -0.20, 3.2, 0.09),
        (2.50, 0.38, 13.5, 0.040, 0.26,  0.30, 4.5, 0.08),
        # Mid-ring spreading ruffled blades
        (1.90, 0.38, 16.0, 0.050, 0.40, -0.40, 0.4, 0.06),
        (2.00, 0.42, 17.0, 0.055, 0.35,  0.45, 1.4, 0.05),
        (1.80, 0.36, 15.0, 0.048, 0.42, -0.30, 2.6, 0.06),
        (1.95, 0.40, 16.5, 0.052, 0.38,  0.35, 3.9, 0.05),
        (1.75, 0.37, 18.0, 0.050, 0.45, -0.45, 5.1, 0.06),
        # Outer dynamic overlapping lobed blades
        (1.45, 0.34, 18.0, 0.058, 0.52,  0.50, 0.2, 0.03),
        (1.35, 0.32, 19.0, 0.054, 0.58, -0.45, 1.7, 0.02),
        (1.50, 0.35, 17.5, 0.060, 0.48,  0.40, 2.9, 0.03),
        (1.30, 0.31, 20.0, 0.052, 0.60, -0.50, 4.3, 0.02),
        (1.40, 0.33, 18.5, 0.056, 0.54,  0.45, 5.6, 0.03),
    ]

    for idx, cfg in enumerate(blade_configs):
        length, max_w, ruffle_f, ruffle_a, bend_c, twist_t, rot_z, offset_z = cfg
        u_steps = 18
        v_steps = 50
        seed = idx * 97 + 23

        random.seed(seed)
        phase1 = random.uniform(0, math.pi * 2)
        phase2 = random.uniform(0, math.pi * 2)
        bend_side = random.uniform(-0.12, 0.12)
        lobe_freq = random.uniform(4.0, 7.0)

        rot_mat = Matrix.Rotation(rot_z, 4, 'Z')
        grid_verts = []

        for i in range(v_steps + 1):
            v = i / v_steps

            # Backbone trajectory upward
            z_sp = v * length + offset_z
            y_sp = math.sin(v * math.pi * 0.6) * bend_c + (v**2.0) * 0.22
            x_sp = math.sin(v * math.pi * 0.8) * bend_side
            p_curr = Vector((x_sp, y_sp, z_sp))

            # Tangent calculation
            dz = length
            dy = math.cos(v * math.pi * 0.6) * math.pi * 0.6 * bend_c + 2.0 * v * 0.22
            dx = math.cos(v * math.pi * 0.8) * math.pi * 0.8 * bend_side
            tangent = Vector((dx, dy, dz)).normalized()

            up_ref = Vector((0, 1, 0)) if abs(tangent.z) > 0.85 else Vector((0, 0, 1))
            binormal = tangent.cross(up_ref).normalized()
            normal = binormal.cross(tangent).normalized()

            # Smooth gradual twist
            twist_angle = (v - 0.05) * twist_t if v > 0.05 else 0
            rot_t = Quaternion(tangent, twist_angle)
            binormal = rot_t @ binormal
            normal = rot_t @ normal

            # Broad ruffled profile with distinct lobed edges
            if v < 0.10:
                w_factor = (v / 0.10)**1.5 * 0.25 + 0.05
            elif v > 0.85:
                w_factor = math.sin(((1.0 - v) / 0.15) * math.pi * 0.5) * 0.85
            else:
                vb = (v - 0.10) / 0.75
                lobing = 0.16 * math.sin(vb * math.pi * lobe_freq + phase1)
                w_factor = math.sin(vb * math.pi)**0.45 * (1.0 + lobing)

            width = max_w * w_factor

            row = []
            for j in range(u_steps + 1):
                u = (j / u_steps) - 0.5
                x_loc = u * width

                # Shallow cross-sectional cupping
                cup = (1.0 - (2.0 * u)**2) * (0.02 * width)

                # Edge ruffling, mostly pronounced at margins
                margin = max(0.0, (abs(u) - 0.15) / 0.35)**1.3
                r1 = math.sin(v * ruffle_f + phase1 + u * 3.5) * ruffle_a * margin
                r2 = math.cos(v * ruffle_f * 1.8 + phase2) * (ruffle_a * 0.4) * margin

                y_loc = cup + r1 + r2

                pos_local = p_curr + (x_loc * binormal) + (y_loc * normal)
                pos_world = rot_mat @ pos_local

                v_mesh = bm_master.verts.new(pos_world)
                row.append(v_mesh)
            grid_verts.append(row)

        for i in range(v_steps):
            for j in range(u_steps):
                bm_master.faces.new([
                    grid_verts[i][j],
                    grid_verts[i][j + 1],
                    grid_verts[i + 1][j + 1],
                    grid_verts[i + 1][j]
                ])

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm_master, faces=bm_master.faces)

    # Convert BMesh to Mesh Object
    mesh_data = bpy.data.meshes.new("Seaweed_Mesh")
    bm_master.to_mesh(mesh_data)
    bm_master.free()

    obj = bpy.data.objects.new("Seaweed_Plant", mesh_data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Assign material
    mesh_data.materials.append(mat_seaweed)

    # Smooth shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Modifiers
    sol_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_mod.thickness = 0.004
    sol_mod.offset = 0.0

    sub_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    sub_mod.levels = 1
    sub_mod.render_levels = 2

    return obj

# Run model generation
build_seaweed()