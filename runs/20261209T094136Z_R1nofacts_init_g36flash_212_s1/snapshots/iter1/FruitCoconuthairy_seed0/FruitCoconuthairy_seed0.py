import math
import random
import bpy
from mathutils import Vector

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_coir_material():
    mat = bpy.data.materials.new(name="CoconutCoirMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    
    tex_coord = nodes.new("ShaderNodeTexCoord")
    sep_xyz = nodes.new("ShaderNodeSeparateXYZ")
    map_range = nodes.new("ShaderNodeMapRange")
    color_ramp = nodes.new("ShaderNodeValToRGB")
    noise = nodes.new("ShaderNodeTexNoise")
    bump = nodes.new("ShaderNodeBump")

    # Map object Z position (-0.10 to +0.10) to 0.0 - 1.0 for height-based fiber coloring
    map_range.inputs["From Min"].default_value = -0.10
    map_range.inputs["From Max"].default_value = 0.10
    map_range.inputs["To Min"].default_value = 0.0
    map_range.inputs["To Max"].default_value = 1.0

    # Color gradient: Lower = Light cream-yellow, Middle = Golden tan, Upper = Reddish-orange
    elements = color_ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (0.85, 0.72, 0.45, 1.0)  # Lighter cream-yellow

    e_mid = elements.new(0.45)
    e_mid.color = (0.76, 0.44, 0.15, 1.0)        # Warm golden tan

    elements[-1].position = 1.0
    elements[-1].color = (0.58, 0.19, 0.05, 1.0) # Reddish-orange tint

    # Procedural noise bump for subtle organic fiber texture
    if "Scale" in noise.inputs:
        noise.inputs["Scale"].default_value = 35.0
    bump.inputs["Strength"].default_value = 0.25

    # Connect node graph
    links.new(tex_coord.outputs["Object"], sep_xyz.inputs["Vector"])
    links.new(sep_xyz.outputs["Z"], map_range.inputs["Value"])
    links.new(map_range.outputs["Result"], color_ramp.inputs["Factor"])
    links.new(color_ramp.outputs["Color"], bsdf.inputs["Base Color"])
    
    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    if "Factor" in noise.outputs:
        links.new(noise.outputs["Factor"], bump.inputs["Height"])
    else:
        links.new(noise.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Roughness"].default_value = 0.85

    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    return mat

def get_coconut_surface_point(x_raw, y_raw, z_raw, rx=0.075, ry=0.070, rz=0.095):
    # Tri-lobed angular distortion characteristic of a coconut inner nut
    phi = math.atan2(y_raw, x_raw)
    tri_lobe = 1.0 + 0.045 * math.cos(3.0 * phi)
    
    px = x_raw * rx * tri_lobe
    py = y_raw * ry * tri_lobe
    pz = z_raw * rz
    return Vector((px, py, pz))

def create_coconut_core(material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=1.0)
    core_obj = bpy.context.active_object
    core_obj.name = "CoconutCore"
    
    mesh = core_obj.data
    random.seed(101)

    # Deform sphere into coconut nut shape with subtle germination eyes
    for v in mesh.vertices:
        pos = v.co.normalized()
        surf_pt = get_coconut_surface_point(pos.x, pos.y, pos.z, rx=0.072, ry=0.068, rz=0.090)
        
        # Germination eyes dimples near top pole
        if pos.z > 0.7:
            for angle in [0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0]:
                eye_dir = Vector((math.cos(angle) * 0.35, math.sin(angle) * 0.35, 0.88)).normalized()
                dist = (pos - eye_dir).length
                if dist < 0.22:
                    surf_pt -= pos * (0.008 * (1.0 - dist / 0.22))
        
        # Micro surface roughness
        n_val = (random.random() - 0.5) * 0.0015
        v.co = surf_pt + pos * n_val

    mesh.update()
    sub_mod = core_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    sub_mod.levels = 1
    sub_mod.render_levels = 2
    
    core_obj.data.materials.append(material)
    return core_obj

def create_fibrous_hairs(parent_obj, material):
    random.seed(42)
    
    curve_data = bpy.data.curves.new(name="CoconutHairsData", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.00045  # Thin individual fiber radius
    curve_data.bevel_resolution = 1   # Low resolution per fiber strand for performance
    
    # Layer definitions: [count, min_len, max_len, outward_push, tangle_factor]
    hair_layers = [
        # Dense matted under-coat
        (3000, 0.018, 0.038, 0.15, 0.45),
        # Dense body coir fibers
        (2500, 0.035, 0.065, 0.30, 0.60),
        # Wild long outer coir fibers
        (1800, 0.045, 0.090, 0.45, 0.75)
    ]

    radii_profile = [1.0, 0.85, 0.55, 0.15]

    for count, min_len, max_len, outward_push, tangle in hair_layers:
        for i in range(count):
            # Fibonacci sphere distribution with jitter
            idx = i + random.random()
            y_norm = 1.0 - (idx / float(count)) * 2.0
            r_at_y = math.sqrt(max(0.0, 1.0 - y_norm * y_norm))
            phi = idx * math.pi * (3.0 - math.sqrt(5.0))
            
            x_raw = math.cos(phi) * r_at_y
            z_raw = y_norm
            y_raw = math.sin(phi) * r_at_y

            root_pt = get_coconut_surface_point(x_raw, y_raw, z_raw, rx=0.073, ry=0.069, rz=0.091)
            
            # Approximate surface normal
            norm = Vector((root_pt.x / (0.073**2), root_pt.y / (0.069**2), root_pt.z / (0.091**2))).normalized()
            
            # Fiber flow along longitude + random curl
            flow_dir = Vector((0.0, 0.0, -1.0 if root_pt.z > 0 else 1.0))
            tangent = (flow_dir - norm * flow_dir.dot(norm)).normalized()
            if tangent.length < 0.1:
                tangent = Vector((1.0, 0.0, 0.0))
                
            binormal = norm.cross(tangent).normalized()

            strand_len = random.uniform(min_len, max_len)
            
            # Create Bezier spline with 4 control points
            spline = curve_data.splines.new(type='BEZIER')
            spline.bezier_points.add(3)

            p0 = root_pt
            
            # Growth direction mix of normal outward push and natural longitudinal flow
            grow_dir = (norm * outward_push + tangent * (1.0 - outward_push)).normalized()
            
            p1 = p0 + (grow_dir + binormal * random.uniform(-tangle, tangle) * 0.5).normalized() * (strand_len * 0.3)
            p2 = p1 + (grow_dir + binormal * random.uniform(-tangle, tangle) + norm * random.uniform(-0.2, 0.2)).normalized() * (strand_len * 0.4)
            p3 = p2 + (grow_dir + binormal * random.uniform(-tangle, tangle) * 1.2 - norm * 0.1).normalized() * (strand_len * 0.3)

            pts = [p0, p1, p2, p3]

            for pt_i, co in enumerate(pts):
                bp = spline.bezier_points[pt_i]
                bp.co = co
                bp.radius = radii_profile[pt_i]
                bp.handle_left_type = 'AUTO'
                bp.handle_right_type = 'AUTO'

    hairs_obj = bpy.data.objects.new("CoconutHairCoat", curve_data)
    bpy.context.collection.objects.link(hairs_obj)
    hairs_obj.data.materials.append(material)

    # Convert curve hairs to mesh geometry
    bpy.ops.object.select_all(action='DESELECT')
    hairs_obj.select_set(True)
    bpy.context.view_layer.objects.active = hairs_obj
    bpy.ops.object.convert(target='MESH')

    return hairs_obj

def build_hairy_coconut():
    clear_scene()
    
    coir_mat = create_coir_material()
    core_obj = create_coconut_core(coir_mat)
    hairs_obj = create_fibrous_hairs(core_obj, coir_mat)
    
    # Combine core shell and fibrous coat into one final model
    bpy.ops.object.select_all(action='DESELECT')
    core_obj.select_set(True)
    hairs_obj.select_set(True)
    bpy.context.view_layer.objects.active = core_obj
    bpy.ops.object.join()
    
    core_obj.name = "HairyCoconut"
    
    # Ensure object is active and selected
    bpy.ops.object.select_all(action='DESELECT')
    core_obj.select_set(True)
    bpy.context.view_layer.objects.active = core_obj

if __name__ == "__main__":
    build_hairy_coconut()