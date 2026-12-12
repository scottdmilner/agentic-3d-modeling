import math
import bpy
import bmesh
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_ribbed_mesh(name, path_fn, radius_fn, num_rings=100, num_sides=120, num_ribs=10):
    bm = bmesh.new()
    
    rings_verts = []
    
    for r in range(num_rings + 1):
        u = r / float(num_rings)
        pos, tangent, normal, binormal = path_fn(u)
        base_radius = radius_fn(u)
        
        ring = []
        is_top_ring = (r == num_rings)
        
        for s in range(num_sides):
            angle = (2.0 * math.pi * s) / float(num_sides)
            
            # Lobed rib profile: wide rounded crests and narrow deep valleys
            rib_factor = 1.0 + 0.16 * math.cos(num_ribs * angle) - 0.04 * math.cos(2 * num_ribs * angle)
            r_final = base_radius * rib_factor
            
            offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * r_final
            v_pos = pos + offset
            
            v = bm.verts.new(v_pos)
            ring.append(v)
            
        rings_verts.append(ring)
        
    # Connect rings with quad faces
    for r in range(num_rings):
        ring_curr = rings_verts[r]
        ring_next = rings_verts[r + 1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            v1 = ring_curr[s]
            v2 = ring_curr[s_next]
            v3 = ring_next[s_next]
            v4 = ring_next[s]
            bm.faces.new((v1, v2, v3, v4))
            
    # Bottom cap (u = 0)
    pos_bot, tan_bot, _, _ = path_fn(0.0)
    v_bot_center = bm.verts.new(pos_bot - tan_bot * 0.04)
    ring_bot = rings_verts[0]
    for s in range(num_sides):
        s_next = (s + 1) % num_sides
        bm.faces.new((v_bot_center, ring_bot[s_next], ring_bot[s]))
        
    # Top cap (sunken crown apex at u = 1.0)
    pos_top, tan_top, _, _ = path_fn(1.0)
    v_top_center = bm.verts.new(pos_top - tan_top * 0.03)
    ring_top = rings_verts[-1]
    for s in range(num_sides):
        s_next = (s + 1) % num_sides
        bm.faces.new((v_top_center, ring_top[s], ring_top[s_next]))
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def main_stem_path(u):
    height = 4.5
    if u <= 0.90:
        z = (u / 0.90) * 4.0
    else:
        t = (u - 0.90) / 0.10
        z = 4.0 + 0.50 * math.sin(t * math.pi * 0.5)
        
    pos = Vector((0.0, 0.0, z))
    tangent = Vector((0.0, 0.0, 1.0))
    normal = Vector((1.0, 0.0, 0.0))
    binormal = Vector((0.0, 1.0, 0.0))
    return pos, tangent, normal, binormal


def main_stem_radius(u):
    if u <= 0.90:
        z = (u / 0.90) * 4.0
        if z < 0.35:
            return 0.40 + 0.04 * ((0.35 - z) / 0.35) ** 2
        return 0.40
    else:
        t = (u - 0.90) / 0.10
        return 0.40 * math.cos(t * math.pi * 0.5)


def arm_path(u):
    # Bezier control points for the curved side arm branching from lower left
    p0 = Vector((-0.15, 0.0, 1.30))
    p1 = Vector((-1.05, 0.0, 1.35))
    p2 = Vector((-1.35, 0.0, 2.20))
    p3 = Vector((-1.35, 0.0, 3.30))
    
    # Cubic Bezier evaluation
    u_inv = 1.0 - u
    pos = (u_inv**3) * p0 + 3.0 * (u_inv**2) * u * p1 + 3.0 * u_inv * (u**2) * p2 + (u**3) * p3
    
    # Tangent vector
    dpos = 3.0 * (u_inv**2) * (p1 - p0) + 6.0 * u_inv * u * (p2 - p1) + 3.0 * (u**2) * (p3 - p2)
    tangent = dpos.normalized()
    
    # Frame in X-Z plane
    y_axis = Vector((0.0, 1.0, 0.0))
    normal = y_axis.cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()
    
    return pos, tangent, normal, binormal


def arm_radius(u):
    if u <= 0.86:
        if u < 0.15:
            return 0.31 + 0.05 * ((0.15 - u) / 0.15) ** 2
        return 0.31
    else:
        t = (u - 0.86) / 0.14
        return 0.31 * math.cos(t * math.pi * 0.5)


def build_columnar_cactus():
    clear_scene()
    
    # 1. Generate Main Stem
    stem_obj = create_ribbed_mesh(
        name="MainStem",
        path_fn=main_stem_path,
        radius_fn=main_stem_radius,
        num_rings=110,
        num_sides=120,
        num_ribs=10
    )
    
    # 2. Generate Side Arm
    arm_obj = create_ribbed_mesh(
        name="SideArm",
        path_fn=arm_path,
        radius_fn=arm_radius,
        num_rings=90,
        num_sides=120,
        num_ribs=10
    )
    
    # 3. Combine Main Stem and Side Arm into a single mesh model
    bpy.ops.object.select_all(action='DESELECT')
    stem_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = stem_obj
    
    # Try Boolean Union first for seamless joint, fallback to Join if solver diverges
    v_count_before = len(stem_obj.data.vertices)
    bool_mod = stem_obj.modifiers.new(name="ArmUnion", type='BOOLEAN')
    bool_mod.operation = 'UNION'
    bool_mod.solver = 'FLOAT'
    bool_mod.object = arm_obj
    
    union_succeeded = False
    try:
        bpy.ops.object.modifier_apply(modifier=bool_mod.name)
        if len(stem_obj.data.vertices) > v_count_before * 0.5:
            bpy.data.objects.remove(arm_obj, do_unlink=True)
            union_succeeded = True
    except Exception:
        pass
        
    if not union_succeeded:
        if bool_mod.name in stem_obj.modifiers:
            stem_obj.modifiers.remove(bool_mod)
        arm_obj.select_set(True)
        stem_obj.select_set(True)
        bpy.context.view_layer.objects.active = stem_obj
        bpy.ops.object.join()
        
    cactus_obj = stem_obj
    cactus_obj.name = "ColumnarCactus"
    
    # 4. Apply smooth shading across polygons
    for poly in cactus_obj.data.polygons:
        poly.use_smooth = True
    cactus_obj.data.update()
    
    # 5. Create Plain White Material (untextured)
    mat = bpy.data.materials.new(name="PlainWhiteCactus")
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = (0.90, 0.90, 0.90, 1.0)
        principled.inputs["Roughness"].default_value = 0.40
        principled.inputs["Metallic"].default_value = 0.0
        
    if len(cactus_obj.data.materials) == 0:
        cactus_obj.data.materials.append(mat)
    else:
        cactus_obj.data.materials[0] = mat
        
    # Ensure final object selection and active state
    bpy.ops.object.select_all(action='DESELECT')
    cactus_obj.select_set(True)
    bpy.context.view_layer.objects.active = cactus_obj


build_columnar_cactus()
