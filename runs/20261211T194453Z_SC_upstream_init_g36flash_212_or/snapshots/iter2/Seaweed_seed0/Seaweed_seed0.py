import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create seaweed material with depth gradient and translucency
mat_seaweed = bpy.data.materials.new(name="Seaweed_Mat")
mat_seaweed.use_nodes = True
nodes = mat_seaweed.node_tree.nodes
links = mat_seaweed.node_tree.links
nodes.clear()

output = nodes.new('ShaderNodeOutputMaterial')
bsdf = nodes.new('ShaderNodeBsdfPrincipled')
tex_coord = nodes.new('ShaderNodeTexCoord')
sep_xyz = nodes.new('ShaderNodeSeparateXYZ')
map_range = nodes.new('ShaderNodeMapRange')
color_ramp = nodes.new('ShaderNodeValToRGB')

output.location = (400, 0)
bsdf.location = (150, 0)
color_ramp.location = (-100, 0)
map_range.location = (-300, 0)
sep_xyz.location = (-480, 0)
tex_coord.location = (-650, 0)

map_range.inputs['From Min'].default_value = 0.0
map_range.inputs['From Max'].default_value = 2.4

ramp = color_ramp.color_ramp
ramp.elements[0].position = 0.0
ramp.elements[0].color = (0.02, 0.04, 0.015, 1.0)  # Dark holdfast base

ramp.elements[1].position = 0.15
ramp.elements[1].color = (0.04, 0.12, 0.03, 1.0)   # Deep olive stipe

e2 = ramp.elements.new(0.55)
e2.color = (0.08, 0.25, 0.06, 1.0)                 # Lush kelp blade

e3 = ramp.elements.new(1.0)
e3.color = (0.15, 0.38, 0.10, 1.0)                 # Translucent leaf tips

links.new(tex_coord.outputs['Object'], sep_xyz.inputs['Vector'])
links.new(sep_xyz.outputs['Z'], map_range.inputs['Value'])
links.new(map_range.outputs['Result'], color_ramp.inputs['Factor'])
links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

bsdf.inputs['Roughness'].default_value = 0.25
if 'Subsurface Weight' in bsdf.inputs:
    bsdf.inputs['Subsurface Weight'].default_value = 0.35
elif 'Subsurface' in bsdf.inputs:
    bsdf.inputs['Subsurface'].default_value = 0.35

def build_seaweed():
    bm = bmesh.new()
    random.seed(42)

    # 1. Holdfast Base (Gnarled root mass)
    num_haptera = 28
    for i in range(num_haptera):
        angle = (i / num_haptera) * math.pi * 2 + random.uniform(-0.1, 0.1)
        radius = random.uniform(0.12, 0.25)
        height = random.uniform(0.1, 0.22)
        
        # Root curve control points
        p0 = Vector((0, 0, height))
        p1 = Vector((math.cos(angle) * radius * 0.6, math.sin(angle) * radius * 0.6, height * 0.3))
        p2 = Vector((math.cos(angle) * radius, math.sin(angle) * radius, -0.02))

        segments = 6
        sides = 5
        prev_ring = []

        for seg in range(segments + 1):
            t = seg / segments
            pos = (1 - t)**2 * p0 + 2 * (1 - t) * t * p1 + t**2 * p2
            r = (1.0 - t * 0.4) * random.uniform(0.02, 0.03)

            # Local coordinate system along tangent
            if seg < segments:
                t_next = (seg + 1) / segments
                pos_next = (1 - t_next)**2 * p0 + 2 * (1 - t_next) * t_next * p1 + t_next**2 * p2
                tangent = (pos_next - pos).normalized()
            else:
                tangent = (p2 - p1).normalized()

            up = Vector((0, 0, 1)) if abs(tangent.z) < 0.85 else Vector((0, 1, 0))
            binormal = tangent.cross(up).normalized()
            normal = binormal.cross(tangent).normalized()

            ring = []
            for s in range(sides):
                a = (s / sides) * math.pi * 2
                v_pos = pos + (math.cos(a) * binormal + math.sin(a) * normal) * r
                ring.append(bm.verts.new(v_pos))

            if prev_ring:
                for s in range(sides):
                    bm.faces.new([prev_ring[s], prev_ring[(s + 1) % sides], ring[(s + 1) % sides], ring[s]])
            prev_ring = ring

    # 2. Seaweed Blades (Broad, organic ruffled ribbons)
    # List of blades: (length, width, sway_angle, sway_dir, ruffle_freq, ruffle_amp)
    blade_specs = [
        # Tall central fronds
        (2.5, 0.45, 0.15, 0.0, 10.0, 0.045),
        (2.6, 0.48, 0.20, 1.2, 11.0, 0.050),
        (2.4, 0.42, 0.18, 2.5, 9.5,  0.040),
        (2.7, 0.46, 0.22, 3.8, 10.5, 0.048),
        (2.3, 0.40, 0.16, 5.0, 12.0, 0.042),
        # Medium spreading fronds
        (2.0, 0.40, 0.35, 0.6, 11.0, 0.052),
        (2.1, 0.44, 0.38, 1.8, 12.5, 0.055),
        (1.9, 0.38, 0.32, 3.1, 10.0, 0.048),
        (2.0, 0.42, 0.36, 4.4, 11.5, 0.050),
        (1.8, 0.36, 0.40, 5.7, 13.0, 0.054),
        # Outer dynamic lower blades
        (1.5, 0.35, 0.55, 0.3, 13.0, 0.058),
        (1.4, 0.32, 0.60, 1.5, 14.0, 0.060),
        (1.6, 0.36, 0.50, 2.8, 12.0, 0.055),
        (1.3, 0.30, 0.65, 4.1, 15.0, 0.062),
        (1.5, 0.34, 0.52, 5.3, 13.5, 0.056),
    ]

    for b_idx, spec in enumerate(blade_specs):
        length, max_w, sway_mag, rot_z, ruffle_f, ruffle_a = spec
        v_steps = 45
        u_steps = 14
        
        rnd_phase1 = random.uniform(0, math.pi * 2)
        rnd_phase2 = random.uniform(0, math.pi * 2)
        twist_total = random.uniform(-0.6, 0.6)

        rot_mat = Matrix.Rotation(rot_z, 4, 'Z')
        grid = []

        for i in range(v_steps + 1):
            v = i / v_steps  # 0 to 1 along length

            # Smooth organic backbone path
            z = v * length + 0.1
            # Underwater gentle S-curve sway
            sway_x = math.sin(v * math.pi * 0.85) * sway_mag * 0.4
            sway_y = (v**1.5) * sway_mag * 0.8 + math.sin(v * math.pi * 1.5 + rnd_phase1) * 0.05
            p_center = Vector((sway_x, sway_y, z))

            # Tangent vector
            dz = length
            dy = 1.5 * (v**0.5) * sway_mag * 0.8 + 1.5 * math.pi * 0.05 * math.cos(v * math.pi * 1.5 + rnd_phase1)
            dx = 0.85 * math.pi * 0.4 * sway_mag * math.cos(v * math.pi * 0.85)
            tangent = Vector((dx, dy, dz)).normalized()

            up_ref = Vector((0, 1, 0)) if abs(tangent.z) > 0.88 else Vector((0, 0, 1))
            binormal = tangent.cross(up_ref).normalized()
            normal = binormal.cross(tangent).normalized()

            # Progressive fluid twist along blade
            twist = v * twist_total
            rot_twist = Quaternion(tangent, twist)
            binormal = rot_twist @ binormal
            normal = rot_twist @ normal

            # Organic width profile (smooth transition from stipe to broad blade to rounded tip)
            if v < 0.12:
                # Stipe / narrow base
                w_factor = 0.1 + (v / 0.12)**2 * 0.4
            elif v > 0.80:
                # Rounded smooth natural tip taper
                w_factor = math.sin(((1.0 - v) / 0.20) * (math.pi * 0.5))
            else:
                # Main broad ruffled blade body
                vb = (v - 0.12) / 0.68
                w_factor = 0.5 + 0.5 * math.sin(vb * math.pi)**0.5

            width = max_w * w_factor

            row = []
            for j in range(u_steps + 1):
                u = (j / u_steps) - 0.5  # -0.5 to 0.5
                
                # Cross-sectional subtle arch/cup
                cup = (0.25 - u**2) * 0.08 * width

                # Wavy ruffled edge displacement (concentrated at the outer margins)
                margin = (abs(u) * 2.0)**1.5
                wave1 = math.sin(v * ruffle_f + rnd_phase1 + u * 2.0) * ruffle_a * margin
                wave2 = math.cos(v * ruffle_f * 2.1 + rnd_phase2) * (ruffle_a * 0.4) * margin

                x_loc = u * width
                y_loc = cup + wave1 + wave2

                pos_local = p_center + (x_loc * binormal) + (y_loc * normal)
                pos_world = rot_mat @ pos_local

                v_mesh = bm.verts.new(pos_world)
                row.append(v_mesh)

            grid.append(row)

        # Connect grid faces
        for i in range(v_steps):
            for j in range(u_steps):
                bm.faces.new([
                    grid[i][j],
                    grid[i][j + 1],
                    grid[i + 1][j + 1],
                    grid[i + 1][j]
                ])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh_data = bpy.data.meshes.new("Seaweed_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()

    obj = bpy.data.objects.new("Seaweed_Plant", mesh_data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    mesh_data.materials.append(mat_seaweed)

    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Modifiers for organic volume & smoothness
    sol_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_mod.thickness = 0.003
    sol_mod.offset = 0.0

    sub_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    sub_mod.levels = 1
    sub_mod.render_levels = 2

    return obj

build_seaweed()