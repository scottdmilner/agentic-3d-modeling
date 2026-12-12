import bpy
import bmesh
import math
import numpy as np
import random

# Clear existing objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)
for img in list(bpy.data.images):
    bpy.data.images.remove(img, do_unlink=True)

# ---------------------------------------------------------
# 1. Texture Generation via Numpy
# ---------------------------------------------------------
res = 1024
img_data = np.zeros((res, res, 4), dtype=np.float32)

# Linear RGB Color definitions
c_bg = np.array([0.77, 0.01, 0.18, 1.0], dtype=np.float32)       # Vibrant Magenta-Pink
c_blue = np.array([0.01, 0.05, 0.76, 1.0], dtype=np.float32)     # Bold Blue
c_pink = np.array([1.00, 0.14, 0.44, 1.0], dtype=np.float32)     # Bright Pink
c_lavender = np.array([0.35, 0.16, 0.78, 1.0], dtype=np.float32) # Lavender
c_green = np.array([0.01, 0.66, 0.11, 1.0], dtype=np.float32)    # Bright Green
c_black = np.array([0.01, 0.01, 0.01, 1.0], dtype=np.float32)    # Black

# Fill background
img_data[:, :] = c_bg

# Helper to draw filled circle
y_grid, x_grid = np.ogrid[:res, :res]
def draw_circle(img, cx, cy, r, color):
    mask = (x_grid - cx)**2 + (y_grid - cy)**2 <= r**2
    img[mask] = color

# Helper to draw line stroke
def draw_line(img, x0, y0, x1, y1, color, thickness=3):
    length = int(np.hypot(x1 - x0, y1 - y0)) + 1
    xs = np.linspace(x0, x1, length)
    ys = np.linspace(y0, y1, length)
    r = thickness / 2.0
    for x, y in zip(xs, ys):
        ix, iy = int(round(x)), int(round(y))
        if 0 <= ix < res and 0 <= iy < res:
            x_min, x_max = max(0, int(ix - r - 1)), min(res, int(ix + r + 2))
            y_min, y_max = max(0, int(iy - r - 1)), min(res, int(iy + r + 2))
            sub_y, sub_x = np.ogrid[y_min:y_max, x_min:x_max]
            mask = (sub_x - ix)**2 + (sub_y - iy)**2 <= r**2
            img[sub_y, sub_x][mask] = color

# A. Add Blue Color Blocks across regions
img_data[600:850, 80:320] = c_blue
img_data[150:450, 600:900] = c_blue
img_data[650:900, 650:900] = c_blue
img_data[100:350, 100:400] = c_blue

# B. Add Pink and Lavender Circles
random.seed(42)
for _ in range(22):
    cx = random.randint(30, res - 30)
    cy = random.randint(30, res - 30)
    r = random.randint(22, 55)
    draw_circle(img_data, cx, cy, r, c_pink)

for _ in range(22):
    cx = random.randint(30, res - 30)
    cy = random.randint(30, res - 30)
    r = random.randint(18, 48)
    draw_circle(img_data, cx, cy, r, c_lavender)

# C. Add Green Dotted Clusters
cluster_centers = [(200, 200), (800, 300), (300, 800), (750, 750), (450, 450), (150, 650)]
for ccx, ccy in cluster_centers:
    for dx in range(-40, 41, 16):
        for dy in range(-40, 41, 16):
            if (dx**2 + dy**2) <= 45**2:
                draw_circle(img_data, ccx + dx, ccy + dy, 5, c_green)

# D. Handwritten-style Black Scribbled Text on Top Face Region (Top-Left Quadrant: Y 512..1024, X 0..512)
for line_y in [620, 720, 820, 920]:
    t = np.linspace(0, 5 * np.pi, 400)
    xs = np.linspace(50, 460, 400)
    ys = line_y + 22 * np.sin(2.5 * t) + 12 * np.sin(10 * t) + 8 * np.cos(20 * t)
    for i in range(len(xs) - 1):
        draw_line(img_data, xs[i], ys[i], xs[i+1], ys[i+1], c_black, thickness=3.5)

# Convert to Blender Image (flip vertically for UV space)
tex_image = bpy.data.images.new("PackagingPattern", width=res, height=res, alpha=True)
flipped_data = np.flipud(img_data)
tex_image.pixels.foreach_set(flipped_data.ravel())

# ---------------------------------------------------------
# 2. Geometry Construction
# ---------------------------------------------------------
w, d, h = 0.16, 0.12, 0.20  # Food box proportions

mesh = bpy.data.meshes.new("FoodBoxMesh")
obj = bpy.data.objects.new("FoodBox", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)

for v in bm.verts:
    v.co.x *= w / 2.0
    v.co.y *= d / 2.0
    v.co.z *= h / 2.0

bm.normal_update()

# Explicit UV mapping for box faces
uv_layer = bm.loops.layers.uv.verify()
for f in bm.faces:
    n = f.normal
    if n.z > 0.8:       # Top face -> Scribble quadrant (Top-Left)
        u_min, u_max, v_min, v_max = 0.0, 0.5, 0.5, 1.0
        coords = [v.co.xy for v in f.verts]
    elif n.y > 0.8:     # Front face
        u_min, u_max, v_min, v_max = 0.5, 1.0, 0.5, 1.0
        coords = [(v.co.x, v.co.z) for v in f.verts]
    elif n.y < -0.8:    # Back face
        u_min, u_max, v_min, v_max = 0.0, 0.5, 0.0, 0.5
        coords = [(v.co.x, v.co.z) for v in f.verts]
    else:               # Side / Bottom faces
        u_min, u_max, v_min, v_max = 0.5, 1.0, 0.0, 0.5
        coords = [(v.co.y, v.co.z) for v in f.verts]

    xs = [c[0] for c in coords]
    ys = [c[1] for c in coords]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    dx = max_x - min_x if max_x > min_x else 1.0
    dy = max_y - min_y if max_y > min_y else 1.0

    for loop in f.loops:
        v = loop.vert
        if abs(n.z) > 0.8:
            lx, ly = (v.co.x - min_x) / dx, (v.co.y - min_y) / dy
        elif abs(n.y) > 0.8:
            lx, ly = (v.co.x - min_x) / dx, (v.co.z - min_y) / dy
        else:
            lx, ly = (v.co.y - min_x) / dx, (v.co.z - min_y) / dy

        u = u_min + lx * (u_max - u_min)
        v_uv = v_min + ly * (v_max - v_min)
        loop[uv_layer].uv = (u, v_uv)

bm.to_mesh(mesh)
bm.free()

# Cardboard edge bevel
bevel = obj.modifiers.new(name="BoxBevel", type='BEVEL')
bevel.width = 0.0025
bevel.segments = 3
bevel.limit_method = 'ANGLE'
bevel.angle_limit = math.radians(40)

# ---------------------------------------------------------
# 3. Material Application
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="PrintedPackagingMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

out_node = nodes.new('ShaderNodeOutputMaterial')
bsdf = nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Roughness'].default_value = 0.35

tex_node = nodes.new('ShaderNodeTexImage')
tex_node.image = tex_image

links.new(tex_node.outputs['Color'], bsdf.inputs['Base Color'])
links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

obj.data.materials.append(mat)