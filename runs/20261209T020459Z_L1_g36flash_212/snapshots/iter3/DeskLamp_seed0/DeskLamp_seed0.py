import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects and data
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)
for curve in list(bpy.data.curves):
    bpy.data.curves.remove(curve, do_unlink=True)

collection = bpy.context.scene.collection

# Helper to build materials
def create_material(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

# Materials
mat_glossy_dark = create_material("Dark_Glossy_Base", (0.04, 0.04, 0.05, 1.0), roughness=0.15, metallic=0.2)
mat_dark_stem   = create_material("Dark_Stem_Metal", (0.07, 0.07, 0.08, 1.0), roughness=0.3, metallic=0.8)
mat_brass       = create_material("Brass_Accent", (0.68, 0.50, 0.18, 1.0), roughness=0.25, metallic=0.9)
mat_shade       = create_material("OffWhite_Fabric_Shade", (0.92, 0.89, 0.83, 1.0), roughness=0.8, metallic=0.0)
mat_dark_rim     = create_material("Dark_Rim_Trim", (0.03, 0.03, 0.03, 1.0), roughness=0.6, metallic=0.0)
mat_bulb        = create_material("Bulb_Glass", (0.96, 0.95, 0.92, 1.0), roughness=0.1, metallic=0.0)

# Helper function to generate rotational mesh geometry from a profile
def create_revolute_mesh(name, profile, segments=64, material=None):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    rings = []
    for r, z in profile:
        if abs(r) < 1e-6:
            v = bm.verts.new((0, 0, z))
            rings.append([v])
        else:
            ring = []
            for i in range(segments):
                angle = 2 * math.pi * i / segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            rings.append(ring)
            
    for i in range(len(profile) - 1):
        ring1 = rings[i]
        ring2 = rings[i+1]
        r1 = profile[i][0]
        r2 = profile[i+1][0]
        
        if abs(r1) < 1e-6 and abs(r2) >= 1e-6:
            for j in range(segments):
                j_next = (j + 1) % segments
                bm.faces.new([ring1[0], ring2[j_next], ring2[j]])
        elif abs(r2) < 1e-6 and abs(r1) >= 1e-6:
            for j in range(segments):
                j_next = (j + 1) % segments
                bm.faces.new([ring2[0], ring1[j], ring1[j_next]])
        elif abs(r1) >= 1e-6 and abs(r2) >= 1e-6:
            for j in range(segments):
                j_next = (j + 1) % segments
                bm.faces.new([ring1[j], ring1[j_next], ring2[j_next], ring2[j]])

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    if material:
        obj.data.materials.append(material)
    return obj

# Helper function to generate tube mesh along 3D path points
def create_tube_along_path(name, path_points, radius=0.0025, segments=12, material=None):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    num_pts = len(path_points)
    rings = []
    
    for i in range(num_pts):
        p = Vector(path_points[i])
        if i == 0:
            tangent = (Vector(path_points[1]) - p).normalized()
        elif i == num_pts - 1:
            tangent = (p - Vector(path_points[i-1])).normalized()
        else:
            tangent = (Vector(path_points[i+1]) - Vector(path_points[i-1])).normalized()
            
        if abs(tangent.z) < 0.99:
            up = Vector((0, 0, 1))
        else:
            up = Vector((1, 0, 0))
            
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring = []
        for s in range(segments):
            angle = 2 * math.pi * s / segments
            offset = normal * (radius * math.cos(angle)) + binormal * (radius * math.sin(angle))
            v = bm.verts.new(p + offset)
            ring.append(v)
        rings.append(ring)
        
    for i in range(num_pts - 1):
        ring1 = rings[i]
        ring2 = rings[i+1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new([ring1[s], ring1[s_next], ring2[s_next], ring2[s]])
            
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    if material:
        obj.data.materials.append(material)
    return obj

# 1. Flat Circular Foot Plate
foot_plate_profile = [
    (0.0, 0.0),
    (0.115, 0.0),
    (0.115, 0.003),
    (0.112, 0.006),
    (0.112, 0.010),
    (0.108, 0.012),
    (0.108, 0.015),
    (0.085, 0.015)
]
foot_plate = create_revolute_mesh("Foot_Plate", foot_plate_profile, segments=64, material=mat_glossy_dark)

# 2. Glossy Dark Truncated Cone Base
truncated_cone_profile = [
    (0.085, 0.015),
    (0.085, 0.018),
    (0.082, 0.022),
    (0.065, 0.055),
    (0.063, 0.056),
    (0.063, 0.058),
    (0.065, 0.059),
    (0.046, 0.095),
    (0.040, 0.104),
    (0.030, 0.108),
    (0.026, 0.115)
]
truncated_cone = create_revolute_mesh("Truncated_Cone_Base", truncated_cone_profile, segments=64, material=mat_glossy_dark)

# 3. Base Brass Accent Collar
base_ring_profile = [
    (0.026, 0.115),
    (0.029, 0.118),
    (0.029, 0.125),
    (0.024, 0.129),
    (0.016, 0.130)
]
base_ring = create_revolute_mesh("Base_Accent_Ring", base_ring_profile, segments=64, material=mat_brass)

# 4. Short Dark Stem Pipe
stem_profile = [
    (0.012, 0.130),
    (0.012, 0.330)
]
stem_pipe = create_revolute_mesh("Stem_Pipe", stem_profile, segments=32, material=mat_dark_stem)

# 5. Middle Brass Accent Ring on Stem
stem_mid_profile = [
    (0.012, 0.218),
    (0.016, 0.220),
    (0.016, 0.228),
    (0.012, 0.230)
]
stem_mid_ring = create_revolute_mesh("Stem_Middle_Ring", stem_mid_profile, segments=32, material=mat_brass)

# 6. Socket Body
socket_profile = [
    (0.012, 0.330),
    (0.020, 0.335),
    (0.020, 0.342),
    (0.018, 0.345),
    (0.018, 0.395),
    (0.0195, 0.397),
    (0.0195, 0.402),
    (0.014, 0.402)
]
socket_body = create_revolute_mesh("Socket_Body", socket_profile, segments=32, material=mat_dark_stem)

# 7. Rotary Switch Key
def create_switch_key(material=None):
    mesh = bpy.data.meshes.new("Switch_Key")
    bm = bmesh.new()
    
    # Base collar
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.0045, radius2=0.0035, depth=0.006,
        matrix=Matrix.Translation((0.020, 0, 0.365)) @ Matrix.Rotation(math.radians(90), 4, 'Y')
    )
    # Shaft
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.0025, radius2=0.0025, depth=0.022,
        matrix=Matrix.Translation((0.033, 0, 0.365)) @ Matrix.Rotation(math.radians(90), 4, 'Y')
    )
    # Key paddle
    bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0.046, 0, 0.365)) @ Matrix.Scale(0.003, 4, (1,0,0)) @ Matrix.Scale(0.016, 4, (0,1,0)) @ Matrix.Scale(0.022, 4, (0,0,1))
    )
    
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Switch_Key", mesh)
    if material:
        obj.data.materials.append(material)
    return obj

switch_key = create_switch_key(mat_brass)

# 8. Light Bulb Assembly
def create_light_bulb():
    mesh = bpy.data.meshes.new("Light_Bulb")
    bm = bmesh.new()
    
    profile = []
    for z_i in [0.402, 0.406, 0.410, 0.414, 0.418, 0.422]:
        profile.append((0.0135, z_i))
        
    z_center = 0.465
    r_bulb = 0.032
    for i in range(25):
        t = i / 24.0
        ang = -math.pi/2 + 0.3 + t * (math.pi - 0.3)
        z = z_center + r_bulb * math.sin(ang)
        r = r_bulb * math.cos(ang)
        if z >= 0.422 and r >= 0:
            profile.append((r, z))
    profile.append((0.0, z_center + r_bulb))
    
    segments = 32
    rings = []
    for r, z in profile:
        if abs(r) < 1e-6:
            v = bm.verts.new((0, 0, z))
            rings.append([v])
        else:
            ring = []
            for i in range(segments):
                angle = 2 * math.pi * i / segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            rings.append(ring)
            
    for i in range(len(profile) - 1):
        ring1 = rings[i]
        ring2 = rings[i+1]
        r1, r2 = profile[i][0], profile[i+1][0]
        if abs(r1) < 1e-6:
            for j in range(segments):
                j_next = (j + 1) % segments
                bm.faces.new([ring1[0], ring2[j_next], ring2[j]])
        elif abs(r2) < 1e-6:
            for j in range(segments):
                j_next = (j + 1) % segments
                bm.faces.new([ring2[0], ring1[j], ring1[j_next]])
        else:
            for j in range(segments):
                j_next = (j + 1) % segments
                bm.faces.new([ring1[j], ring1[j_next], ring2[j_next], ring2[j]])
                
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Light_Bulb", mesh)
    obj.data.materials.append(mat_bulb)
    return obj

light_bulb = create_light_bulb()

# 9. Top Finial Cap
top_finial_profile = [
    (0.0, 0.525),
    (0.012, 0.525),
    (0.012, 0.529),
    (0.007, 0.531),
    (0.007, 0.542),
    (0.014, 0.548),
    (0.016, 0.556),
    (0.010, 0.566),
    (0.004, 0.572),
    (0.0, 0.574)
]
top_finial = create_revolute_mesh("Top_Finial", top_finial_profile, segments=32, material=mat_brass)

# 10. Tapered Conical Fabric Shade
shade_pts_outer = []
N_pts = 20
for i in range(N_pts + 1):
    t = i / N_pts
    z = 0.340 + t * (0.525 - 0.340)
    r = 0.175 * (1.0 - t) + 0.105 * t + 0.004 * math.sin(math.pi * t)
    shade_pts_outer.append((r, z))
    
shade_pts_inner = []
for r, z in reversed(shade_pts_outer):
    r_in = max(0.001, r - 0.0025)
    shade_pts_inner.append((r_in, z))
    
shade_profile = shade_pts_outer + shade_pts_inner + [shade_pts_outer[0]]
shade_obj = create_revolute_mesh("Fabric_Shade", shade_profile, segments=64, material=mat_shade)

# 11 & 12. Dark Rim Trims
bottom_rim_profile = [
    (0.171, 0.345),
    (0.177, 0.345),
    (0.179, 0.343),
    (0.179, 0.337),
    (0.177, 0.335),
    (0.171, 0.335),
    (0.169, 0.337),
    (0.169, 0.343),
    (0.171, 0.345)
]
bottom_rim = create_revolute_mesh("Shade_Bottom_Rim", bottom_rim_profile, segments=64, material=mat_dark_rim)

top_rim_profile = [
    (0.101, 0.528),
    (0.107, 0.528),
    (0.109, 0.526),
    (0.109, 0.522),
    (0.107, 0.520),
    (0.099, 0.520),
    (0.099, 0.522),
    (0.099, 0.526),
    (0.101, 0.528)
]
top_rim = create_revolute_mesh("Shade_Top_Rim", top_rim_profile, segments=64, material=mat_dark_rim)

# 13. Shade Harp Wires
pts_left = []
num_sub = 16
for i in range(num_sub + 1):
    t = i / num_sub
    z = 0.340 + t * (0.535 - 0.340)
    y = 0.015 + 0.042 * math.sin(math.pi * t)
    if t > 0.85:
        y *= (1.0 - (t - 0.85)/0.15 * 0.8)
    pts_left.append((0.0, y, z))

pts_right = [(x, -y, z) for (x, y, z) in pts_left]

harp_left = create_tube_along_path("Harp_Left", pts_left, radius=0.002, segments=12, material=mat_brass)
harp_right = create_tube_along_path("Harp_Right", pts_right, radius=0.002, segments=12, material=mat_brass)

# 14. Shade Spider Wire Spokes
spider_spokes = []
z_spoke = 0.525
r_in = 0.010
r_out = 0.104
for idx, angle_deg in enumerate([0, 120, 240]):
    rad = math.radians(angle_deg)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    p1 = (r_in * cos_a, r_in * sin_a, z_spoke)
    p2 = (r_out * cos_a, r_out * sin_a, z_spoke)
    spokes_obj = create_tube_along_path(f"Spider_Spoke_{idx}", [p1, p2], radius=0.0018, segments=10, material=mat_brass)
    spider_spokes.append(spokes_obj)

# Assemble all mesh components into scene
all_objs = [
    foot_plate,
    truncated_cone,
    base_ring,
    stem_pipe,
    stem_mid_ring,
    socket_body,
    switch_key,
    light_bulb,
    top_finial,
    shade_obj,
    bottom_rim,
    top_rim,
    harp_left,
    harp_right
] + spider_spokes

for obj in all_objs:
    collection.objects.link(obj)

# Smooth polygon shading across components
for obj in all_objs:
    if obj.type == 'MESH':
        for poly in obj.data.polygons:
            poly.use_smooth = True

bpy.ops.object.select_all(action='DESELECT')
for obj in all_objs:
    obj.select_set(True)

bpy.context.view_layer.objects.active = foot_plate
bpy.ops.object.join()

final_desk_lamp = bpy.context.view_layer.objects.active
final_desk_lamp.name = "Desk_Lamp"
final_desk_lamp.location = (0, 0, 0)
