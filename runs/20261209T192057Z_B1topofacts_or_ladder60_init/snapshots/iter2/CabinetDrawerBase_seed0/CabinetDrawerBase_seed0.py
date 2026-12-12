import bpy
import bmesh
import math

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Procedural Material Creation: Rich Dark Wood Grain
# ---------------------------------------------------------
def create_dark_wood_material():
    mat = bpy.data.materials.new(name="Rich_Dark_Wood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    # Material Output
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (600, 0)
    
    # Principled BSDF
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (300, 0)
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.32
    
    # Texture Coordinate
    node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
    node_tex_coord.location = (-600, 0)
    
    # Mapping
    node_mapping = nodes.new(type='ShaderNodeMapping')
    node_mapping.location = (-400, 0)
    if hasattr(node_mapping, 'inputs') and 'Scale' in node_mapping.inputs:
        node_mapping.inputs['Scale'].default_value = (1.2, 4.0, 0.8)
    
    # Noise Texture for organic dark wood grain
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.location = (-200, 0)
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 14.0
    if 'Detail' in node_noise.inputs:
        node_noise.inputs['Detail'].default_value = 5.0
    if 'Roughness' in node_noise.inputs:
        node_noise.inputs['Roughness'].default_value = 0.6
    
    # ColorRamp for rich dark espresso/walnut tone
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (0, 0)
    node_ramp.color_ramp.elements[0].position = 0.0
    node_ramp.color_ramp.elements[0].color = (0.035, 0.018, 0.008, 1.0)
    node_ramp.color_ramp.elements[1].position = 1.0
    node_ramp.color_ramp.elements[1].color = (0.130, 0.070, 0.032, 1.0)
    
    # Connect Shader Nodes
    links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])
    links.new(node_mapping.outputs['Vector'], node_noise.inputs['Vector'])
    fac_out = node_noise.outputs['Factor'] if 'Factor' in node_noise.outputs else node_noise.outputs[0]
    links.new(fac_out, node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    
    return mat

# ---------------------------------------------------------
# Clean Quad Mesh Construction Helpers
# ---------------------------------------------------------
def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)

def add_parametric_grid_box(bm, coord_func, nx, ny, nz):
    """
    Constructs a 3D grid box where coord_func(i, j, k) provides the 3D position
    for indices i in [0..nx], j in [0..ny], k in [0..nz].
    Only instantiates outer surface vertices on demand to avoid loose interior vertices,
    guaranteeing 100% clean manifold quad topology.
    """
    verts = {}

    def get_vert(i, j, k):
        key = (i, j, k)
        if key not in verts:
            verts[key] = bm.verts.new(coord_func(i, j, k))
        return verts[key]

    # 1. Bottom face (k = 0, normal -Z)
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((get_vert(i, j, 0), get_vert(i, j+1, 0), get_vert(i+1, j+1, 0), get_vert(i+1, j, 0)))

    # 2. Top face (k = nz, normal +Z)
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((get_vert(i, j, nz), get_vert(i+1, j, nz), get_vert(i+1, j+1, nz), get_vert(i, j+1, nz)))

    # 3. Front face (j = 0, normal -Y)
    for i in range(nx):
        for k in range(nz):
            bm.faces.new((get_vert(i, 0, k), get_vert(i+1, 0, k), get_vert(i+1, 0, k+1), get_vert(i, 0, k+1)))

    # 4. Back face (j = ny, normal +Y)
    for i in range(nx):
        for k in range(nz):
            bm.faces.new((get_vert(i, ny, k), get_vert(i, ny, k+1), get_vert(i+1, ny, k+1), get_vert(i+1, ny, k)))

    # 5. Left face (i = 0, normal -X)
    for j in range(ny):
        for k in range(nz):
            bm.faces.new((get_vert(0, j, k), get_vert(0, j, k+1), get_vert(0, j+1, k+1), get_vert(0, j+1, k)))

    # 6. Right face (i = nx, normal +X)
    for j in range(ny):
        for k in range(nz):
            bm.faces.new((get_vert(nx, j, k), get_vert(nx, j+1, k), get_vert(nx, j+1, k+1), get_vert(nx, j, k+1)))

def add_subdivided_box(bm, min_pt, max_pt, nx=1, ny=1, nz=1):
    x0, y0, z0 = min_pt
    x1, y1, z1 = max_pt
    
    def func(i, j, k):
        x = x0 + (i / nx) * (x1 - x0)
        y = y0 + (j / ny) * (y1 - y0)
        z = z0 + (k / nz) * (z1 - z0)
        return (x, y, z)
        
    add_parametric_grid_box(bm, func, nx, ny, nz)

# ---------------------------------------------------------
# Drawer Component Generators
# ---------------------------------------------------------
def add_front_panel(bm, W, D, T, H_front):
    nx, ny, nz = 16, 1, 4
    half_w = W / 2.0
    y_start = -D / 2.0
    scoop_w = 0.12
    scoop_d = 0.016
    
    def func(i, j, k):
        x = -half_w + (i / nx) * W
        y = y_start + (j / ny) * (T - 0.0003)
        
        # Ergonomic cutout/scoop in top edge
        t_x = x / (scoop_w / 2.0)
        top_drop = scoop_d * ((1.0 - t_x**2)**2) if abs(t_x) < 1.0 else 0.0
        z_max = H_front - top_drop
        z = (k / nz) * z_max
        return (x, y, z)
        
    add_parametric_grid_box(bm, func, nx, ny, nz)

def add_back_panel(bm, W, D, T, H_back):
    nx, ny, nz = 16, 1, 6
    half_w = W / 2.0
    y_start = D / 2.0 - T + 0.0003
    
    def func(i, j, k):
        x = -half_w + (i / nx) * W
        y = y_start + (j / ny) * (T - 0.0003)
        
        # Bottom clearance notches on back panel
        in_left_notch = (-half_w + 0.04) <= x <= (-half_w + 0.075)
        in_right_notch = (half_w - 0.075) <= x <= (half_w - 0.04)
        z_min = 0.014 if (in_left_notch or in_right_notch) else 0.0
        
        z = z_min + (k / nz) * (H_back - z_min)
        return (x, y, z)
        
    add_parametric_grid_box(bm, func, nx, ny, nz)

def add_side_wall(bm, W, D, T, H_front, H_back, is_left=True):
    nx, ny, nz = 1, 20, 4
    half_w = W / 2.0
    x_start = (-half_w + 0.0003) if is_left else (half_w - T + 0.0003)
    y_start = -D / 2.0 + T
    y_len = D - 2.0 * T
    
    def func(i, j, k):
        x = x_start + (i / nx) * (T - 0.0006)
        y = y_start + (j / ny) * y_len
        
        # Smooth curved side wall transition from front height to tall back height
        t_y = j / ny
        s = smoothstep(0.18, 0.75, t_y)
        h_y = H_front + s * (H_back - H_front)
        
        z = (k / nz) * h_y
        return (x, y, z)
        
    add_parametric_grid_box(bm, func, nx, ny, nz)

def add_bottom_panel(bm, W, D, T):
    half_w = W / 2.0
    half_d = D / 2.0
    dado = 0.002
    
    min_pt = (-half_w + T - dado, -half_d + T - dado, 0.008)
    max_pt = (half_w - T + dado, half_d - T + dado, 0.016)
    add_subdivided_box(bm, min_pt, max_pt, nx=12, ny=16, nz=1)

def add_internal_dividers(bm, W, D, T):
    half_w = W / 2.0
    half_d = D / 2.0
    
    # Main longitudinal divider
    x_div = -0.04
    div_t = 0.006
    add_subdivided_box(
        bm,
        (x_div - div_t/2, -half_d + T + 0.005, 0.017),
        (x_div + div_t/2, half_d - T - 0.005, 0.065),
        nx=1, ny=12, nz=2
    )
    
    # Right side cross dividers
    x_right_min = x_div + div_t/2 + 0.0003
    x_right_max = half_w - T - 0.005
    
    add_subdivided_box(
        bm,
        (x_right_min, -0.08 - div_t/2, 0.017),
        (x_right_max, -0.08 + div_t/2, 0.058),
        nx=8, ny=1, nz=2
    )
    add_subdivided_box(
        bm,
        (x_right_min, 0.08 - div_t/2, 0.017),
        (x_right_max, 0.08 + div_t/2, 0.058),
        nx=8, ny=1, nz=2
    )
    
    # Left side cross divider
    x_left_min = -half_w + T + 0.005
    x_left_max = x_div - div_t/2 - 0.0003
    add_subdivided_box(
        bm,
        (x_left_min, -div_t/2, 0.017),
        (x_left_max, div_t/2, 0.055),
        nx=6, ny=1, nz=2
    )

def add_under_runners(bm, W, D):
    half_w = W / 2.0
    half_d = D / 2.0
    runner_w = 0.025
    
    add_subdivided_box(
        bm,
        (-half_w + 0.01, -half_d + 0.02, -0.008),
        (-half_w + 0.01 + runner_w, half_d - 0.02, -0.0003),
        nx=1, ny=8, nz=1
    )
    add_subdivided_box(
        bm,
        (half_w - 0.01 - runner_w, -half_d + 0.02, -0.008),
        (half_w - 0.01, half_d - 0.02, -0.0003),
        nx=1, ny=8, nz=1
    )

# ---------------------------------------------------------
# Build Object
# ---------------------------------------------------------
W = 0.44         # Drawer Width (X)
D = 0.50         # Drawer Depth (Y)
T = 0.015        # Panel Thickness
H_front = 0.070  # Short Front Panel Height
H_back = 0.160   # Tall Back Panel Height

bm = bmesh.new()

add_front_panel(bm, W, D, T, H_front)
add_back_panel(bm, W, D, T, H_back)
add_side_wall(bm, W, D, T, H_front, H_back, is_left=True)
add_side_wall(bm, W, D, T, H_front, H_back, is_left=False)
add_bottom_panel(bm, W, D, T)
add_internal_dividers(bm, W, D, T)
add_under_runners(bm, W, D)

# Remove any unreferenced vertices to guarantee topological purity
loose_verts = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose_verts, context='VERTS')

# Update normals and create mesh object
bm.normal_update()

mesh_data = bpy.data.meshes.new("Cabinet_Drawer_Box_Mesh")
bm.to_mesh(mesh_data)
bm.free()

obj = bpy.data.objects.new("Cabinet_Drawer_Box", mesh_data)
bpy.context.collection.objects.link(obj)

# Smooth shading across faces
for poly in mesh_data.polygons:
    poly.use_smooth = True

# Apply Bevel Modifier for natural soft wooden edges
bevel_mod = obj.modifiers.new(name="Wood_Bevel", type='BEVEL')
bevel_mod.width = 0.0010
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)

# Assign procedural rich dark wood material
wood_mat = create_dark_wood_material()
obj.data.materials.append(wood_mat)

# Select object and make active
bpy.context.view_layer.objects.active = obj
obj.select_set(True)