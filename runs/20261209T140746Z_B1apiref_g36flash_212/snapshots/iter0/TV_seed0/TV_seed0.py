import bpy
import bmesh
import math

def clean_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_materials():
    # 0: Abstract Pink and Mauve Screen Artwork
    mat_screen = bpy.data.materials.new(name="Mat_Screen_Art")
    nodes = mat_screen.node_tree.nodes
    links = mat_screen.node_tree.links
    nodes.clear()
    
    out = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (1.5, 0.9, 1.0)
    mapping.inputs['Rotation'].default_value = (0.0, 0.0, math.radians(15))
    
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 3.2
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Roughness'].default_value = 0.5
    
    ramp = nodes.new('ShaderNodeValToRGB')
    el = ramp.color_ramp.elements
    el[0].position = 0.0
    el[0].color = (0.26, 0.08, 0.22, 1.0)  # Deep Mauve / Plum
    
    e1 = el.new(0.30)
    e1.color = (0.64, 0.20, 0.46, 1.0)  # Rich Violet-Pink
    
    e2 = el.new(0.60)
    e2.color = (0.88, 0.38, 0.58, 1.0)  # Vibrant Pink
    
    e3 = el.new(0.82)
    e3.color = (0.94, 0.68, 0.80, 1.0)  # Soft Rose Mauve
    
    el[1].position = 1.0
    el[1].color = (0.98, 0.88, 0.84, 1.0)  # Warm Cream Accent
    
    links.new(tex_coord.outputs['Generated'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Factor'], ramp.inputs['Fac'])
    
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 0.40
    bsdf.inputs['Roughness'].default_value = 0.06
    
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    
    # 1: Gold Metallic Bezel & Feet
    mat_gold = bpy.data.materials.new(name="Mat_Gold_Bezel")
    gnodes = mat_gold.node_tree.nodes
    glinks = mat_gold.node_tree.links
    gnodes.clear()
    gout = gnodes.new('ShaderNodeOutputMaterial')
    gbsdf = gnodes.new('ShaderNodeBsdfPrincipled')
    gbsdf.inputs['Base Color'].default_value = (0.88, 0.72, 0.38, 1.0)  # Satin Champagne Gold
    gbsdf.inputs['Metallic'].default_value = 0.95
    gbsdf.inputs['Roughness'].default_value = 0.20
    glinks.new(gbsdf.outputs['BSDF'], gout.inputs['Surface'])
    
    # 2: Dark Metallic Bottom Strip & Accents
    mat_dark = bpy.data.materials.new(name="Mat_Dark_Metal")
    dnodes = mat_dark.node_tree.nodes
    dlinks = mat_dark.node_tree.links
    dnodes.clear()
    dout = dnodes.new('ShaderNodeOutputMaterial')
    dbsdf = dnodes.new('ShaderNodeBsdfPrincipled')
    dbsdf.inputs['Base Color'].default_value = (0.08, 0.08, 0.10, 1.0)  # Dark Charcoal Metallic
    dbsdf.inputs['Metallic'].default_value = 0.90
    dbsdf.inputs['Roughness'].default_value = 0.25
    dlinks.new(dbsdf.outputs['BSDF'], dout.inputs['Surface'])
    
    # 3: Rear Plastic Housing
    mat_rear = bpy.data.materials.new(name="Mat_Back_Plastic")
    rnodes = mat_rear.node_tree.nodes
    rlinks = mat_rear.node_tree.links
    rnodes.clear()
    rout = rnodes.new('ShaderNodeOutputMaterial')
    rbsdf = rnodes.new('ShaderNodeBsdfPrincipled')
    rbsdf.inputs['Base Color'].default_value = (0.04, 0.04, 0.05, 1.0)  # Dark Matte Grey
    rbsdf.inputs['Metallic'].default_value = 0.05
    rbsdf.inputs['Roughness'].default_value = 0.60
    rlinks.new(rbsdf.outputs['BSDF'], rout.inputs['Surface'])
    
    return [mat_screen, mat_gold, mat_dark, mat_rear]

def add_box(bm, x_min, x_max, y_min, y_max, z_min, z_max, mat_index=0):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    dx = x_max - x_min
    dy = y_max - y_min
    dz = z_max - z_min
    cx = (x_min + x_max) * 0.5
    cy = (y_min + y_max) * 0.5
    cz = (z_min + z_max) * 0.5
    
    for v in verts:
        v.co.x = cx + v.co.x * dx
        v.co.y = cy + v.co.y * dy
        v.co.z = cz + v.co.z * dz
        
    faces = set()
    for v in verts:
        for f in v.link_faces:
            faces.add(f)
    for f in faces:
        f.material_index = mat_index
    return verts

def add_foot_base(bm, center_x, y_min, y_max, width, height, mat_index=1):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    
    y_center = (y_min + y_max) * 0.5
    y_len = y_max - y_min
    
    for v in verts:
        py = y_center + v.co.y * y_len
        pz = (v.co.z + 0.5) * height
        
        # Slight aesthetic taper towards ends of the foot base bar
        norm_y = abs(v.co.y) * 2.0
        taper_x = 1.0 - 0.35 * (norm_y ** 2)
        taper_z = 1.0 - 0.25 * (norm_y ** 2) if v.co.z > 0 else 1.0
        
        px = center_x + v.co.x * width * taper_x
        pz = pz * taper_z
        
        v.co.x = px
        v.co.y = py
        v.co.z = pz
        
    faces = set()
    for v in verts:
        for f in v.link_faces:
            faces.add(f)
    for f in faces:
        f.material_index = mat_index

def build_tv():
    clean_scene()
    materials = create_materials()
    
    bm = bmesh.new()
    
    # TV Chassis Dimensions (65-inch 16:9 widescreen proportions)
    # Z: Ground plane touch point of feet at Z = 0.00
    # Chassis bottom edge at Z = 0.08, top edge at Z = 0.93 m.
    
    # --- 1. Slim Metallic Gold Bezel (Top, Left, Right outer framing) ---
    # Top Bezel
    add_box(bm, -0.750, 0.750, -0.008, 0.008, 0.922, 0.930, mat_index=1)
    # Left Bezel
    add_box(bm, -0.750, -0.742, -0.008, 0.008, 0.115, 0.922, mat_index=1)
    # Right Bezel
    add_box(bm, 0.742, 0.750, -0.008, 0.008, 0.115, 0.922, mat_index=1)
    
    # --- 2. Widescreen Display Panel (Abstract Artwork) ---
    add_box(bm, -0.742, 0.742, -0.006, -0.002, 0.115, 0.922, mat_index=0)
    
    # --- 3. Dark Metallic Bottom Strip & Gold Logo Accent ---
    # Bottom Strip Frame
    add_box(bm, -0.750, 0.750, -0.010, 0.012, 0.080, 0.115, mat_index=2)
    # Horizontal Inset Gold Accent Line
    add_box(bm, -0.730, 0.730, -0.011, -0.009, 0.095, 0.098, mat_index=1)
    # Center Gold Brand Emblem Badge
    add_box(bm, -0.018, 0.018, -0.011, -0.008, 0.091, 0.102, mat_index=1)
    
    # --- 4. Rear Housing & Component Enclosure ---
    # Main rear backing plate
    add_box(bm, -0.742, 0.742, 0.001, 0.010, 0.115, 0.922, mat_index=3)
    # Electronics housing bulge
    add_box(bm, -0.420, 0.420, 0.010, 0.045, 0.130, 0.520, mat_index=3)
    
    # Heat vent details on rear housing
    for i in range(8):
        zv = 0.425 + i * 0.010
        add_box(bm, -0.360, 0.360, 0.044, 0.0465, zv, zv + 0.004, mat_index=2)
        
    # I/O Port Cutout Panel
    add_box(bm, 0.300, 0.380, 0.015, 0.044, 0.200, 0.360, mat_index=2)
    
    # --- 5. T-Shaped Metallic Feet (Bottom Left & Right Corners) ---
    foot_x_positions = [-0.56, 0.56]
    for fx in foot_x_positions:
        # T-Foot Horizontal Base Bar (running front-to-back along Y axis)
        add_foot_base(bm, center_x=fx, y_min=-0.120, y_max=0.090, width=0.024, height=0.012, mat_index=1)
        
        # Vertical Stem connecting base bar up to TV bottom strip
        add_box(bm, fx - 0.010, fx + 0.010, -0.025, 0.008, 0.012, 0.080, mat_index=1)
        
        # Rubber non-slip pads under feet bases
        add_box(bm, fx - 0.011, fx + 0.011, 0.068, 0.082, -0.002, 0.000, mat_index=3)
        add_box(bm, fx - 0.011, fx + 0.011, -0.112, -0.098, -0.002, 0.000, mat_index=3)

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Create Object and Mesh
    mesh = bpy.data.meshes.new("Mesh_Widescreen_TV")
    bm.to_mesh(mesh)
    bm.free()
    
    tv_obj = bpy.data.objects.new("Widescreen_TV", mesh)
    bpy.context.collection.objects.link(tv_obj)
    
    # Assign Materials
    for mat in materials:
        tv_obj.data.materials.append(mat)
        
    # Set active object
    bpy.context.view_layer.objects.active = tv_obj
    tv_obj.select_set(True)
    
    # Smooth Shading
    bpy.ops.object.shade_smooth()
    
    # Add Subtle Edge Bevel Modifier for clean metallic highlights
    bevel = tv_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0012
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)
    
    # Rotate TV slightly to showcase widescreen front display & thin profile dynamic 3/4 view
    tv_obj.rotation_euler = (math.radians(1.5), math.radians(-2.0), math.radians(-22.0))

build_tv()
