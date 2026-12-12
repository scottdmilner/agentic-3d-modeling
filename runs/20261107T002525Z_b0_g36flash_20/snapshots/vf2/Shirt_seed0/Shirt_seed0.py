import bpy
import bmesh
import math
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Materials Setup
# ---------------------------------------------------------
# 1. Blush Pink Fabric Material
mat_fabric = bpy.data.materials.new(name="BlushPinkFabric")
mat_fabric.use_nodes = True
nodes_f = mat_fabric.node_tree.nodes
bsdf_f = nodes_f.get("Principled BSDF")
if bsdf_f:
    bsdf_f.inputs['Base Color'].default_value = (0.93, 0.74, 0.77, 1.0)  # Light blush pink
    bsdf_f.inputs['Roughness'].default_value = 0.45

# 2. Dark Patterned Trim Material (Dark Charcoal with procedural subtle pattern)
mat_trim = bpy.data.materials.new(name="DarkPatternedTrim")
mat_trim.use_nodes = True
nodes_t = mat_trim.node_tree.nodes
links_t = mat_trim.node_tree.links
nodes_t.clear()

out_t = nodes_t.new('ShaderNodeOutputMaterial')
bsdf_t = nodes_t.new('ShaderNodeBsdfPrincipled')
bsdf_t.inputs['Roughness'].default_value = 0.35

tex_coord = nodes_t.new('ShaderNodeTexCoord')
wave_tex = nodes_t.new('ShaderNodeTexWave')
wave_tex.inputs['Scale'].default_value = 65.0
wave_tex.inputs['Distortion'].default_value = 1.2
wave_tex.inputs['Detail'].default_value = 2.0
wave_tex.wave_type = 'BANDS'
wave_tex.bands_direction = 'DIAGONAL'

color_ramp = nodes_t.new('ShaderNodeValToRGB')
color_ramp.color_ramp.elements[0].position = 0.35
color_ramp.color_ramp.elements[0].color = (0.08, 0.09, 0.12, 1.0)  # Dark charcoal
color_ramp.color_ramp.elements[1].position = 0.65
color_ramp.color_ramp.elements[1].color = (0.18, 0.20, 0.26, 1.0)  # Subtle lighter navy pattern

links_t.new(tex_coord.outputs['Object'], wave_tex.inputs['Vector'])
links_t.new(wave_tex.outputs['Color'], color_ramp.inputs['Factor'])
links_t.new(color_ramp.outputs['Color'], bsdf_t.inputs['Base Color'])
links_t.new(bsdf_t.outputs['BSDF'], out_t.inputs['Surface'])


# ---------------------------------------------------------
# Garment Geometry Construction
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("ShirtMesh")
obj = bpy.data.objects.new("Shirt", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.data.materials.append(mat_fabric)  # Slot 0
obj.data.materials.append(mat_trim)    # Slot 1

bm = bmesh.new()

# Parameters
NX = 18
NY = 26
x_min, x_max = -0.22, 0.22
y_min, y_max = -0.36, 0.22

# 1. Torso Grid
grid_verts = []
for iy in range(NY + 1):
    row = []
    ty = iy / NY
    y = y_min + ty * (y_max - y_min)
    for ix in range(NX + 1):
        tx = ix / NX
        x = x_min + tx * (x_max - x_min)
        v = bm.verts.new((x, y, 0.0))
        row.append(v)
    grid_verts.append(row)

bm.verts.ensure_lookup_table()

for iy in range(NY):
    for ix in range(NX):
        v1 = grid_verts[iy][ix]
        v2 = grid_verts[iy][ix+1]
        v3 = grid_verts[iy+1][ix+1]
        v4 = grid_verts[iy+1][ix]
        bm.faces.new((v1, v2, v3, v4))

# 2. Sleeves (Extending outward & raised in Z)
iy_sleeve_start = 15  # Sleeve connection along torso upper body
N_ARM = 12

shoulder_y_center = (grid_verts[iy_sleeve_start][0].co.y + grid_verts[NY][0].co.y) * 0.5
wrist_y_center = 0.02

# Left Sleeve
left_arm_rows = [[grid_verts[iy][0] for iy in range(iy_sleeve_start, NY + 1)]]
for step in range(1, N_ARM + 1):
    t_arm = step / N_ARM
    curr_x = x_min - t_arm * (0.74 - abs(x_min))
    center_y = shoulder_y_center + t_arm * (wrist_y_center - shoulder_y_center)
    curr_z = t_arm * 0.07 + 0.012 * math.sin(t_arm * math.pi)  # Raised arm height
    scale_w = 1.0 - 0.28 * t_arm
    
    row = []
    for iy in range(iy_sleeve_start, NY + 1):
        orig_y = grid_verts[iy][0].co.y
        curr_y = center_y + (orig_y - shoulder_y_center) * scale_w
        v = bm.verts.new((curr_x, curr_y, curr_z))
        row.append(v)
    left_arm_rows.append(row)

for step in range(N_ARM):
    r1 = left_arm_rows[step]
    r2 = left_arm_rows[step+1]
    for i in range(len(r1) - 1):
        bm.faces.new((r1[i], r2[i], r2[i+1], r1[i+1]))

# Right Sleeve
right_arm_rows = [[grid_verts[iy][NX] for iy in range(iy_sleeve_start, NY + 1)]]
for step in range(1, N_ARM + 1):
    t_arm = step / N_ARM
    curr_x = x_max + t_arm * (0.74 - abs(x_min))
    center_y = shoulder_y_center + t_arm * (wrist_y_center - shoulder_y_center)
    curr_z = t_arm * 0.07 + 0.012 * math.sin(t_arm * math.pi)  # Raised arm height
    scale_w = 1.0 - 0.28 * t_arm
    
    row = []
    for iy in range(iy_sleeve_start, NY + 1):
        orig_y = grid_verts[iy][NX].co.y
        curr_y = center_y + (orig_y - shoulder_y_center) * scale_w
        v = bm.verts.new((curr_x, curr_y, curr_z))
        row.append(v)
    right_arm_rows.append(row)

for step in range(N_ARM):
    r1 = right_arm_rows[step]
    r2 = right_arm_rows[step+1]
    for i in range(len(r1) - 1):
        bm.faces.new((r1[i], r1[i+1], r2[i+1], r2[i]))

bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

# Default material for main shirt body: Blush Pink
for f in bm.faces:
    f.material_index = 0

# 3. Smooth Neck Opening Cutout
neck_cx, neck_cy = 0.0, 0.13
rx, ry = 0.085, 0.065

for v in bm.verts:
    if abs(v.co.x) <= 0.23 and v.co.y >= 0.02:
        dx = (v.co.x - neck_cx) / rx
        dy = (v.co.y - neck_cy) / ry
        dist = math.sqrt(dx*dx + dy*dy)
        if dist < 1.0:
            factor = 1.0 / max(dist, 0.001)
            v.co.x = neck_cx + (v.co.x - neck_cx) * factor
            v.co.y = neck_cy + (v.co.y - neck_cy) * factor

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.006)

faces_to_delete = []
for f in bm.faces:
    f_center = f.calc_center_median()
    dx = (f_center.x - neck_cx) / rx
    dy = (f_center.y - neck_cy) / ry
    if math.sqrt(dx*dx + dy*dy) < 0.92:
        faces_to_delete.append(f)

bmesh.ops.delete(bm, geom=faces_to_delete, context='FACES')

orphan_verts = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=orphan_verts, context='VERTS')

# 4. Apply Procedural Cloth Wrinkles & Soft Surface Drapery
for v in bm.verts:
    x, y = v.co.x, v.co.y
    sag = -0.004 * (1.0 - (x / 0.75)**2)
    w1 = 0.005 * math.sin(x * 18.0 + y * 14.0)
    w2 = 0.003 * math.cos(x * 32.0 - y * 22.0)
    w3 = 0.004 * math.sin((abs(x) + y) * 16.0)
    
    if abs(x) > 0.22:
        arm_fac = (abs(x) - 0.22) / 0.52
        sleeve_fold = 0.004 * math.sin(arm_fac * math.pi * 4.0)
        v.co.z += sleeve_fold
        
    v.co.z += sag + w1 + w2 + w3

# 5. Build Extruded Border Trims (Collar, Cuffs, Hem) with Dark Patterned Material
# Hem Trim
hem_edges = [e for e in bm.edges if e.is_boundary and all(v.co.y < -0.35 for v in e.verts)]
if hem_edges:
    res = bmesh.ops.extrude_edge_ring_face(bm, edges=hem_edges)
    extruded_faces = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMFace)]
    extruded_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    for v in extruded_verts:
        v.co.y -= 0.022
    for f in extruded_faces:
        f.material_index = 1

# Left Cuff Trim
lc_edges = [e for e in bm.edges if e.is_boundary and all(v.co.x < -0.72 for v in e.verts)]
if lc_edges:
    res = bmesh.ops.extrude_edge_ring_face(bm, edges=lc_edges)
    extruded_faces = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMFace)]
    extruded_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    for v in extruded_verts:
        v.co.x -= 0.024
    for f in extruded_faces:
        f.material_index = 1

# Right Cuff Trim
rc_edges = [e for e in bm.edges if e.is_boundary and all(v.co.x > 0.72 for v in e.verts)]
if rc_edges:
    res = bmesh.ops.extrude_edge_ring_face(bm, edges=rc_edges)
    extruded_faces = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMFace)]
    extruded_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    for v in extruded_verts:
        v.co.x += 0.024
    for f in extruded_faces:
        f.material_index = 1

# Collar Trim
neck_edges = [e for e in bm.edges if e.is_boundary and abs(e.verts[0].co.x) < 0.22 and e.verts[0].co.y > 0.02]
if neck_edges:
    res = bmesh.ops.extrude_edge_ring_face(bm, edges=neck_edges)
    extruded_faces = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMFace)]
    extruded_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    for v in extruded_verts:
        dx = v.co.x - neck_cx
        dy = v.co.y - neck_cy
        d = math.sqrt(dx*dx + dy*dy)
        if d > 0.001:
            v.co.x -= (dx / d) * 0.015
            v.co.y -= (dy / d) * 0.015
        v.co.z += 0.005
    for f in extruded_faces:
        f.material_index = 1

# Finalize Mesh Operations
bm.to_mesh(mesh)
bm.free()

# ---------------------------------------------------------
# Modifiers & Smooth Shading
# ---------------------------------------------------------
# 1. Solidify Modifier for realistic fabric thickness
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.006
mod_solid.offset = 0.0
mod_solid.use_rim = True

# 2. Subdivision Surface for organic smoothness
mod_subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Apply shade smooth
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.ops.object.shade_smooth()
