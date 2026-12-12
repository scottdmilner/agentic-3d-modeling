import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Clear all existing objects and data blocks from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.curves]:
        for block in list(collection):
            collection.remove(block)

def get_tine_profile(v, tine_centers, tine_heights, tine_widths):
    """Calculates upper boundary profile for broad, rounded palmate lobes."""
    # Substantial webbing between lobes to avoid thin needle-like fingers
    val = 0.52
    for vk, hk, wk in zip(tine_centers, tine_heights, tine_widths):
        # Broad Gaussian lobe for rounded palmate fan structure
        g = math.exp(-((v - vk) ** 2) / (2.0 * wk * wk))
        val += hk * g * 0.42
        
    # Smooth rounded margin taper
    margin = math.cos(max(-1.0, min(1.0, v)) * math.pi * 0.46) ** 0.45
    return max(0.14, val * margin)

def create_palmate_blade(name, length=2.0, max_width=0.85, n_tines=3, seed=0):
    """Generates a broad, flattened palmate elkhorn branch with rounded lobes."""
    random.seed(seed)
    bm = bmesh.new()
    
    Nu = 24  # Longitudinal resolution
    Nv = 24  # Cross-sectional resolution
    
    # Generate broad tine lobe configuration
    tine_centers = []
    tine_heights = []
    tine_widths = []
    tine_y_bends = []
    
    step = 1.2 / (n_tines - 1 if n_tines > 1 else 1)
    for k in range(n_tines):
        vk = -0.6 + k * step + random.uniform(-0.04, 0.04)
        tine_centers.append(vk)
        tine_heights.append(random.uniform(0.65, 0.95))
        # Wide lobe width prevents thin spiky tips
        tine_widths.append(random.uniform(0.24, 0.36))
        tine_y_bends.append(random.uniform(-0.10, 0.10))
        
    grid_C = []
    grid_thickness = []
    
    for i in range(Nu + 1):
        u = i / Nu
        row_C = []
        row_T = []
        
        # Base expands into broad blade
        w_curr = 0.16 + (max_width - 0.16) * (u ** 0.8)
        
        for j in range(Nv + 1):
            v = -1.0 + 2.0 * j / Nv
            
            # Local profile height for rounded lobes
            Hv = get_tine_profile(v, tine_centers, tine_heights, tine_widths)
            
            t_growth = u * Hv
            
            # Curved growth vector upward and outward
            z_raw = length * (t_growth + 0.10 * (t_growth ** 1.6))
            y_sweep = length * (0.18 * (t_growth ** 1.3))
            x_raw = w_curr * v * (0.65 + 0.35 * Hv)
            
            tine_y = sum(
                yb * math.exp(-((v - vk) ** 2) / (2.0 * wk * wk)) * (u ** 1.4)
                for vk, yb, wk in zip(tine_centers, tine_y_bends, tine_widths)
            )
            
            # Gentle organic surface wave noise
            ruffle_y = 0.025 * length * math.sin(3.5 * u * math.pi + v * 3.0 + seed) * (abs(v) ** 1.1)
            ruffle_x = 0.015 * length * math.sin(2.5 * u * math.pi + seed) * (1.0 - abs(v))
            ruffle_z = 0.012 * length * math.cos(2.5 * v * math.pi + seed) * u
            
            px = x_raw + ruffle_x
            py = y_sweep + tine_y + ruffle_y
            pz = z_raw + ruffle_z
            
            row_C.append(Vector((px, py, pz)))
            
            # Substantial blunt thickness throughout top lobes and outer edges
            thick_stem = 0.22 * ((1.0 - u) ** 1.2)
            thick_blade = 0.08 * u
            thick_total = thick_stem + thick_blade
            
            v_clamped = max(-0.96, min(0.96, v))
            oval_factor = (1.0 - v_clamped ** 2) ** 0.4
            row_T.append(max(0.032, thick_total * oval_factor))
            
        grid_C.append(row_C)
        grid_thickness.append(row_T)
        
    # Surface normals
    grid_normals = []
    for i in range(Nu + 1):
        row_N = []
        for j in range(Nv + 1):
            if i == 0:
                du = grid_C[1][j] - grid_C[0][j]
            elif i == Nu:
                du = grid_C[Nu][j] - grid_C[Nu - 1][j]
            else:
                du = grid_C[i + 1][j] - grid_C[i - 1][j]
                
            if j == 0:
                dv = grid_C[i][1] - grid_C[i][0]
            elif j == Nv:
                dv = grid_C[i][Nv] - grid_C[i][Nv - 1]
            else:
                dv = grid_C[i][j + 1] - grid_C[i][j - 1]
                
            n = du.cross(dv)
            if n.length > 1e-6:
                n.normalize()
            else:
                n = Vector((0, 0, 1))
            row_N.append(n)
        grid_normals.append(row_N)
        
    # Build 3D solid volume grid
    grid_front = []
    grid_back = []
    
    for i in range(Nu + 1):
        row_f = []
        row_b = []
        for j in range(Nv + 1):
            c = grid_C[i][j]
            n = grid_normals[i][j]
            th = grid_thickness[i][j]
            
            vf = bm.verts.new(c + n * (th * 0.5))
            vb = bm.verts.new(c - n * (th * 0.5))
            row_f.append(vf)
            row_b.append(vb)
        grid_front.append(row_f)
        grid_back.append(row_b)
        
    for i in range(Nu):
        for j in range(Nv):
            bm.faces.new((
                grid_front[i][j],
                grid_front[i+1][j],
                grid_front[i+1][j+1],
                grid_front[i][j+1]
            ))
            
    for i in range(Nu):
        for j in range(Nv):
            bm.faces.new((
                grid_back[i][j],
                grid_back[i][j+1],
                grid_back[i+1][j+1],
                grid_back[i+1][j]
            ))
            
    # Bridge boundary margins
    for i in range(Nu):
        bm.faces.new((
            grid_front[i][0],
            grid_back[i][0],
            grid_back[i+1][0],
            grid_front[i+1][0]
        ))
        
    for i in range(Nu):
        bm.faces.new((
            grid_front[i+1][Nv],
            grid_back[i+1][Nv],
            grid_back[i][Nv],
            grid_front[i][Nv]
        ))
        
    for j in range(Nv):
        bm.faces.new((
            grid_front[Nu][j],
            grid_front[Nu][j+1],
            grid_back[Nu][j+1],
            grid_back[Nu][j]
        ))
        
    for j in range(Nv):
        bm.faces.new((
            grid_front[0][j+1],
            grid_front[0][j],
            grid_back[0][j],
            grid_back[0][j+1]
        ))
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj

def create_encrusting_base(name="CoralBase", radius=1.1, height=0.4):
    """Generates the solid encrusting basal mass."""
    bm = bmesh.new()
    
    n_rings = 10
    n_seg = 28
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = height * (1.0 - (v_factor ** 1.5))
        curr_rad = radius * (0.2 + 0.8 * v_factor)
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.10 * math.sin(5.0 * angle + r * 0.4) + 0.05 * math.cos(3.0 * angle)
            x = math.cos(angle) * curr_rad * r_noise
            y = math.sin(angle) * curr_rad * r_noise
            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)
        
    for r in range(n_rings - 1):
        r1 = rings[r]
        r2 = rings[r+1]
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            
    top_center = bm.verts.new((0, 0, height))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[0][s], rings[0][s_next], top_center))
        
    bot_center = bm.verts.new((0, 0, 0))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[-1][s_next], rings[-1][s], bot_center))
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj

def add_integrated_corallites(bm, ratio=0.06, seed=42):
    """Extrudes small corallite cups directly across surface faces."""
    random.seed(seed)
    bm.faces.ensure_lookup_table()
    candidate_faces = [f for f in bm.faces if f.normal.z > -0.5]
    if not candidate_faces:
        return
        
    k = int(len(candidate_faces) * ratio)
    if k == 0:
        return
    selected_faces = random.sample(candidate_faces, k)
    
    res = bmesh.ops.extrude_discrete_faces(bm, faces=selected_faces)
    extruded_faces = [elem for elem in res['faces'] if isinstance(elem, bmesh.types.BMFace)]
    
    for f in extruded_faces:
        center = f.calc_center_median()
        norm = f.normal.copy()
        if norm.length < 1e-5:
            norm = Vector((0, 0, 1))
        else:
            norm.normalize()
            
        for v in f.verts:
            v.co = center + (v.co - center) * 0.65 + norm * 0.012

def add_granular_noise(bm, seed=123):
    """Applies fine procedural granular surface texture noise."""
    random.seed(seed)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        p = v.co
        n1 = math.sin(p.x * 45.0 + p.y * 33.0 + seed)
        n2 = math.cos(p.y * 40.0 + p.z * 35.0 + seed * 2)
        n3 = math.sin(p.z * 50.0 + p.x * 38.0 + seed * 3)
        disp = Vector((n1, n2, n3)) * 0.0035
        v.co += disp

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # 1. Encrusting basal mass
    base_obj = create_encrusting_base("CoralBase", radius=1.1, height=0.4)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Broad antler palmate blade configuration
    blade_configs = [
        # Outer fanning palmate antler blades
        {"length": 2.2, "max_width": 0.90, "n_tines": 3, "yaw": 0,   "tilt": 42, "roll": 5,   "pos": (0.10, 0, 0.05)},
        {"length": 2.0, "max_width": 0.82, "n_tines": 3, "yaw": 52,  "tilt": 46, "roll": -7,  "pos": (0.06, 0.06, 0.05)},
        {"length": 2.3, "max_width": 0.95, "n_tines": 4, "yaw": 102, "tilt": 38, "roll": 8,   "pos": (0, 0.10, 0.05)},
        {"length": 1.9, "max_width": 0.78, "n_tines": 3, "yaw": 152, "tilt": 48, "roll": -5,  "pos": (-0.06, 0.06, 0.05)},
        {"length": 2.4, "max_width": 0.98, "n_tines": 4, "yaw": 202, "tilt": 40, "roll": 7,   "pos": (-0.10, 0, 0.05)},
        {"length": 2.1, "max_width": 0.85, "n_tines": 3, "yaw": 252, "tilt": 44, "roll": -8,  "pos": (-0.06, -0.06, 0.05)},
        {"length": 2.2, "max_width": 0.90, "n_tines": 3, "yaw": 308, "tilt": 42, "roll": 5,   "pos": (0.06, -0.06, 0.05)},
        
        # Inner crown filling blades
        {"length": 1.5, "max_width": 0.62, "n_tines": 2, "yaw": 28,  "tilt": 26, "roll": 3,   "pos": (0.03, 0.03, 0.12)},
        {"length": 1.6, "max_width": 0.65, "n_tines": 3, "yaw": 132, "tilt": 30, "roll": -4,  "pos": (-0.03, 0.03, 0.12)},
        {"length": 1.5, "max_width": 0.60, "n_tines": 2, "yaw": 232, "tilt": 28, "roll": 4,   "pos": (-0.03, -0.03, 0.12)},
        {"length": 1.4, "max_width": 0.58, "n_tines": 2, "yaw": 332, "tilt": 24, "roll": -3,  "pos": (0.03, -0.03, 0.12)},
    ]
    
    for idx, cfg in enumerate(blade_configs):
        b_obj = create_palmate_blade(
            name=f"PalmateBlade_{idx}",
            length=cfg["length"],
            max_width=cfg["max_width"],
            n_tines=cfg["n_tines"],
            seed=idx * 19 + 11
        )
        bpy.context.collection.objects.link(b_obj)
        
        b_obj.location = Vector(cfg["pos"])
        b_obj.rotation_mode = 'ZYX'
        b_obj.rotation_euler = Euler((
            math.radians(cfg["yaw"]),
            math.radians(cfg["tilt"]),
            math.radians(cfg["roll"])
        ), 'ZYX')
        
        created_objects.append(b_obj)
        
    # 3. Join all separate elements into one object
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # 4. Voxel Remesh to weld all intersecting branches seamlessly into a unified 3D manifold (0% hidden internal surfaces)
    coral_obj.data.remesh_voxel_size = 0.022
    bpy.ops.object.voxel_remesh()
    
    # 5. Detail the surface with corallites and granular noise
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    add_integrated_corallites(bm, ratio=0.06, seed=101)
    add_granular_noise(bm, seed=888)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    # 6. Apply Smooth Shading
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)
    bpy.ops.object.shade_smooth()
    
    # 7. Add Subdivision Surface modifier for high quality finish
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()