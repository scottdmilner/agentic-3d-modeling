import math
import bmesh
import bpy

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Dimensions for rectangular pillow
length = 0.65       # X axis
width = 0.48        # Y axis
height_top = 0.13   # Max top plumpness
height_bottom = 0.09 # Max bottom plumpness

# Grid resolution for clean quad cage
nx = 32
ny = 24

# Create mesh and object
mesh = bpy.data.meshes.new("PillowMesh")
pillow_obj = bpy.data.objects.new("SoftLavenderPillow", mesh)
bpy.context.scene.collection.objects.link(pillow_obj)

bm = bmesh.new()

top_verts = {}
bot_verts = {}

half_l = length / 2.0
half_w = width / 2.0

for i in range(nx + 1):
    u = (i / nx) * 2.0 - 1.0  # Normalized [-1, 1]
    for j in range(ny + 1):
        v = (j / ny) * 2.0 - 1.0  # Normalized [-1, 1]
        
        x0 = u * half_l
        y0 = v * half_w
        
        # Smooth pillow envelope (1 at center, 0 at edges)
        env = (1.0 - u**2) * (1.0 - v**2)
        env = max(0.0, env)
        
        # Realistic tension wrinkles across top/bottom surface
        w1 = math.sin(u * 7.0 + v * 5.0) * math.cos(v * 9.0 - u * 4.0) * 0.007 * env
        w2 = math.cos(u * 12.0 - v * 11.0) * 0.0035 * env
        
        # Corner stress wrinkles radiating inward
        d_c1 = math.sqrt((u - 1.0)**2 + (v - 1.0)**2)
        d_c2 = math.sqrt((u + 1.0)**2 + (v - 1.0)**2)
        d_c3 = math.sqrt((u - 1.0)**2 + (v + 1.0)**2)
        d_c4 = math.sqrt((u + 1.0)**2 + (v + 1.0)**2)
        
        w_corners = (
            math.sin(d_c1 * 18.0) * math.exp(-d_c1 * 2.5) +
            math.sin(d_c2 * 18.0) * math.exp(-d_c2 * 2.5) +
            math.sin(d_c3 * 18.0) * math.exp(-d_c3 * 2.5) +
            math.sin(d_c4 * 18.0) * math.exp(-d_c4 * 2.5)
        ) * 0.004
        
        # Slight central weight indentation on top surface
        center_sag = -0.006 * math.exp(- (u * 2.0)**2 - (v * 2.0)**2)
        
        # Corner tucking / pull down
        corner_dist = math.sqrt((abs(u) - 1.0)**2 + (abs(v) - 1.0)**2)
        corner_factor = max(0.0, 1.0 - corner_dist * 1.2)
        tuck = (1.0 - 0.25 * corner_factor)
        
        z_top = (env ** 0.55) * height_top * tuck + w1 + w2 + w_corners + center_sag
        z_bot = -((env ** 0.65) * height_bottom * tuck) - (w1 + w2) * 0.5
        
        # Plump expansion in XY
        xy_puff = 1.0 + 0.06 * env
        x_p = x0 * xy_puff
        y_p = y0 * xy_puff
        
        # Irregular relaxed resting edge variation
        x_final = x_p + (math.sin(v * 9.0) * 0.004 + math.cos(u * 5.0 + v * 3.0) * 0.0025)
        y_final = y_p + (math.cos(u * 8.0) * 0.004 + math.sin(v * 6.0 - u * 4.0) * 0.0025)
        
        top_verts[(i, j)] = bm.verts.new((x_final, y_final, z_top))
        bot_verts[(i, j)] = bm.verts.new((x_final, y_final, z_bot))

# Create top faces (quad grid)
for i in range(nx):
    for j in range(ny):
        v1 = top_verts[(i, j)]
        v2 = top_verts[(i + 1, j)]
        v3 = top_verts[(i + 1, j + 1)]
        v4 = top_verts[(i, j + 1)]
        bm.faces.new((v1, v2, v3, v4))

# Create bottom faces (quad grid)
for i in range(nx):
    for j in range(ny):
        v1 = bot_verts[(i, j)]
        v2 = bot_verts[(i, j + 1)]
        v3 = bot_verts[(i + 1, j + 1)]
        v4 = bot_verts[(i + 1, j)]
        bm.faces.new((v1, v2, v3, v4))

# Create side seam faces
for i in range(nx):
    bm.faces.new((top_verts[(i, 0)], bot_verts[(i, 0)], bot_verts[(i + 1, 0)], top_verts[(i + 1, 0)]))
    bm.faces.new((top_verts[(i + 1, ny)], bot_verts[(i + 1, ny)], bot_verts[(i, ny)], top_verts[(i, ny)]))

for j in range(ny):
    bm.faces.new((top_verts[(nx, j)], bot_verts[(nx, j)], bot_verts[(nx, j + 1)], top_verts[(nx, j + 1)]))
    bm.faces.new((top_verts[(0, j + 1)], bot_verts[(0, j + 1)], bot_verts[(0, j)], top_verts[(0, j)]))

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

mesh.update()

# Set active object
bpy.context.view_layer.objects.active = pillow_obj
pillow_obj.select_set(True)

# Add Subdivision Surface modifier
subdiv = pillow_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subdiv.subdivision_type = 'CATMULL_CLARK'
subdiv.levels = 2
subdiv.render_levels = 2

# Create Light Lavender Material
mat = bpy.data.materials.new(name="LightLavenderFabric")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.73, 0.67, 0.84, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.72
    if 'Sheen Weight' in bsdf.inputs:
        bsdf.inputs['Sheen Weight'].default_value = 0.55
    elif 'Sheen' in bsdf.inputs:
        bsdf.inputs['Sheen'].default_value = 0.55

pillow_obj.data.materials.append(mat)