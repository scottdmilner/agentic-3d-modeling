import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images):
        for item in block:
            block.remove(item)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_outer_material():
    mat = bpy.data.materials.new(name="Mat_Mussel_Outer")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.45

    tex_coord = nodes.new("ShaderNodeTextureCoordinate")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])

    # Wave texture for concentric growth bands
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'RINGS'
    wave.rings_direction = 'Y'
    wave.inputs["Scale"].default_value = 6.5
    wave.inputs["Distortion"].default_value = 1.8
    wave.inputs["Detail"].default_value = 4.0
    wave.inputs["Detail Scale"].default_value = 2.5

    # Fine noise modulation
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 24.0
    noise.inputs["Detail"].default_value = 3.0

    mix_tex = nodes.new("ShaderNodeMixRGB")
    mix_tex.blend_type = 'MIX'
    mix_tex.inputs["Factor"].default_value = 0.15
    links.new(wave.outputs["Color"], mix_tex.inputs[1])
    links.new(noise.outputs["Factor"], mix_tex.inputs[2])

    links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    # Color ramp: Brown and cream tones
    ramp = nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.05
    cr.elements[0].color = (0.11, 0.06, 0.03, 1.0)   # Deep brown-black

    e1 = cr.elements.new(0.35)
    e1.color = (0.32, 0.18, 0.09, 1.0)   # Rich chestnut brown

    e2 = cr.elements.new(0.68)
    e2.color = (0.78, 0.68, 0.52, 1.0)   # Cream/tan band

    cr.elements[1].position = 0.95
    cr.elements[1].color = (0.16, 0.09, 0.05, 1.0)   # Dark outer lip line

    links.new(mix_tex.outputs["Color"], ramp.inputs["Factor"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    return mat

def create_inner_material():
    mat = bpy.data.materials.new(name="Mat_Mussel_Inner")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    
    # Dark iridescent nacre interior
    bsdf.inputs["Base Color"].default_value = (0.03, 0.04, 0.06, 1.0)  # Dark charcoal blue
    bsdf.inputs["Roughness"].default_value = 0.15
    bsdf.inputs["Metallic"].default_value = 0.15
    bsdf.inputs["Specular IOR Level"].default_value = 0.65

    links.new(bsdf.outputs["BSDF"], node_out.inputs["Surface"])
    return mat

def create_ligament_material():
    mat = bpy.data.materials.new(name="Mat_Mussel_Ligament")
    nodes = mat.node_tree.nodes
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.05, 0.03, 0.01, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.7
    return mat

def generate_valve_mesh(is_left=False):
    mesh = bpy.data.meshes.new("MusselValveMesh")
    obj = bpy.data.objects.new("MusselValve", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    Nu = 110  # Longitudinal resolution (umbo to posterior)
    Nv = 36   # Transverse resolution (dorsal to ventral)

    verts_grid = []

    for i in range(Nu + 1):
        u = i / Nu  # 0.0 (umbo tip) to 1.0 (posterior margin)
        row = []
        
        # Length axis along Y
        y = u * 3.4

        # Teardrop envelope width profile
        # Max width around u = 0.65, tapering to sharp umbo at u=0
        w = 1.35 * (u ** 0.55) * (1.0 - 0.72 * ((u - 0.68) ** 2))
        if u < 0.04:
            w *= (u / 0.04) ** 0.6

        # Height / Convexity profile
        h = 0.55 * (u ** 0.45) * (1.0 - 0.28 * u)

        for j in range(Nv + 1):
            v_frac = j / Nv
            v = (v_frac - 0.5) * 2.0  # -1 (ventral) to +1 (dorsal)

            # Asymmetric lateral profile (dorsal side slightly broader/humped)
            v_skew = v + 0.14 * (1.0 - v * v) * u

            x = w * v_skew
            z = h * math.cos(v * math.pi * 0.47)

            # Longitudinal arc curvature (crescent curve)
            z += -0.16 * math.sin(math.pi * (u ** 0.85))

            # Umbo beak hooked tip near u=0
            if u < 0.1:
                f = (0.1 - u) / 0.1
                z += -0.12 * (f ** 2)
                x *= (1.0 - 0.35 * f)

            # Concentric growth ridges (geometric displacement)
            r1 = 0.024 * (math.sin(u * math.pi * 16.0) ** 3)
            r2 = 0.010 * math.sin(u * math.pi * 42.0)
            r3 = 0.004 * math.sin(u * math.pi * 105.0)
            
            fade = math.sin(math.pi * (u ** 0.5))
            disp = (r1 + r2 + r3) * fade

            z += disp * 0.85
            y += disp * 0.22

            if is_left:
                x = -x

            v_ent = bm.verts.new((x, y, z))
            row.append(v_ent)
            
        verts_grid.append(row)

    # Build Quad Mesh
    for i in range(Nu):
        for j in range(Nv):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i + 1][j]
            v3 = verts_grid[i + 1][j + 1]
            v4 = verts_grid[i][j + 1]
            bm.faces.new((v1, v2, v3, v4))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    # Apply Solidify to create shell thickness and separate interior/exterior
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.038
    mod_solid.offset = -1.0
    mod_solid.material_offset = 1      # Interior faces get slot 1
    mod_solid.material_offset_rim = 0  # Edge rim gets outer slot 0

    # Smooth Subdivision
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    return obj

def build_hinge_ligament(mat_ligament):
    # Small fibrous connector band at the umbo hinge
    curve_data = bpy.data.curves.new('HingeCurve', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.032
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(2)

    pts = spline.bezier_points
    pts[0].co = (0.0, 0.15, -0.06)
    pts[0].handle_left = (-0.08, 0.15, -0.06)
    pts[0].handle_right = (0.08, 0.15, -0.06)

    pts[1].co = (0.0, 0.55, -0.08)
    pts[1].handle_left = (-0.1, 0.55, -0.08)
    pts[1].handle_right = (0.1, 0.55, -0.08)

    pts[2].co = (0.0, 0.95, -0.12)
    pts[2].handle_left = (-0.08, 0.95, -0.12)
    pts[2].handle_right = (0.08, 0.95, -0.12)

    obj = bpy.data.objects.new("HingeLigament", curve_data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_ligament)
    return obj

def main():
    clear_scene()

    # Materials
    mat_outer = create_outer_material()
    mat_inner = create_inner_material()
    mat_ligament = create_ligament_material()

    # Build Right Valve
    val_right = generate_valve_mesh(is_left=False)
    val_right.name = "Mussel_Valve_Right"
    val_right.data.materials.append(mat_outer)
    val_right.data.materials.append(mat_inner)

    # Build Left Valve
    val_left = generate_valve_mesh(is_left=True)
    val_left.name = "Mussel_Valve_Left"
    val_left.data.materials.append(mat_outer)
    val_left.data.materials.append(mat_inner)

    # Hinge Ligament
    ligament = build_hinge_ligament(mat_ligament)

    # Position and open valves at hinge line (pointed umbo end)
    # Open angle ~ 36 degrees total spread
    open_angle_rad = math.radians(18.0)

    # Set pivots / rotations for hinged partially-open state
    val_right.rotation_euler = Euler((math.radians(3.0), open_angle_rad, math.radians(-2.0)), 'XYZ')
    val_right.location = Vector((0.03, 0.0, 0.02))

    val_left.rotation_euler = Euler((math.radians(3.0), -open_angle_rad, math.radians(2.0)), 'XYZ')
    val_left.location = Vector((-0.03, 0.0, 0.02))

    # Master Container / Display Assembly
    assembly = bpy.data.objects.new("MusselShell_Assembly", None)
    bpy.context.collection.objects.link(assembly)

    val_right.parent = assembly
    val_left.parent = assembly
    ligament.parent = assembly

    # Apply Smooth Shading
    for obj in (val_right, val_left):
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.shade_smooth()
        obj.select_set(False)

    # Orient assembly into an elegant 3/4 perspective presentation sitting at origin
    assembly.rotation_mode = 'XYZ'
    assembly.rotation_euler = Euler((math.radians(-25.0), math.radians(20.0), math.radians(-125.0)), 'XYZ')
    assembly.location = Vector((0.0, -0.2, 0.3))

    # Deselect all
    bpy.ops.object.select_all(action='DESELECT')

main()
