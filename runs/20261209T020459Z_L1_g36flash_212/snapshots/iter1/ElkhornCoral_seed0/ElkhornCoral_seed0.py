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
    """Calculates the upper boundary profile for palmate branching tines."""
    val = 0.28  # Palm webbing height between tines
    for vk, hk, wk in zip(tine_centers, tine_heights, tine_widths):
        # Gaussian lobe for each tine finger
        g = math.exp(-((v - vk) ** 2) / (2.0 * wk * wk))
        val += hk * g * 0.65
        
    # Smooth outer boundary taper at lateral margins
    margin = math.cos(max(-1.0, min(1.0, v)) * math.pi * 0.48) ** 0.55
    return max(0.04, val * margin)

def create_palmate_blade(name, length=2.0, max_width=0.75, n_tines=4, seed=0):
    """Generates an organic flattened palmate elkhorn coral branch splitting into distinct tines."""
    random.seed(seed)
    bm = bmesh.new()
    
    Nu = 24  # Longitudinal resolution
    Nv = 24  # Cross-sectional resolution
    
    # Generate tine configuration along the top blade edge
    tine_centers = []
    tine_heights = []
    tine_widths = []
    tine_y_bends = []
    
    step = 1.4 / (n_tines - 1 if n_tines > 1 else 1)
    for k in range(n_tines):
        vk = -0.7 + k * step + random.uniform(-0.05, 0.05)
        tine_centers.append(vk)
        tine_heights.append(random.uniform(0.75, 1.05))
        tine_widths.append(random.uniform(0.12, 0.18))
        tine_y_bends.append(random.uniform(-0.12, 0.12))  # Organic 3D tine bending
        
    # Build 3D central surface grid C(u, v)
    grid_C = []
    grid_thickness = []
    
    for i in range(Nu + 1):
        u = i / Nu
        row_C = []
        row_T = []
        
        # Stem expands into broad palm, then splits into upper tines
        w_curr = 0.12 + (max_width - 0.12) * (u ** 0.85)
        
        for j in range(Nv + 1):
            v = -1.0 + 2.0 * j / Nv
            
            # Local tine profile height
            Hv = get_tine_profile(v, tine_centers, tine_heights, tine_widths)
            
            # Growth coordinate
            t_growth = u * Hv
            
            # Base skeletal path curves upward and outward
            z_raw = length * (t_growth + 0.12 * (t_growth ** 1.8))
            y_sweep = length * (0.22 * (t_growth ** 1.4))
            x_raw = w_curr * v * (0.6 + 0.4 * Hv)
            
            # Individual 3D tine bending out of flat plane
            tine_y = sum(
                yb * math.exp(-((v - vk) ** 2) / (2.0 * wk * wk)) * (u ** 1.5)
                for vk, yb, wk in zip(tine_centers, tine_y_bends, tine_widths)
            )
            
            # Organic ruffling and irregular edge wavy noise
            ruffle_y = 0.03 * length * math.sin(4.0 * u * math.pi + v * 3.5 + seed) * (abs(v) ** 1.1)
            ruffle_x = 0.02 * length * math.sin(3.0 * u * math.pi + seed) * (1.0 - abs(v))
            ruffle_z = 0.015 * length * math.cos(3.0 * v * math.pi + seed) * u
            
            px = x_raw + ruffle_x
            py = y_sweep + tine_y + ruffle_y
            pz = z_raw + ruffle_z
            
            row_C.append(Vector((px, py, pz)))
            
            # Thickness distribution: thick stem, flattened palm blade, thin rounded tips/edges
            thick_stem = 0.16 * ((1.0 - u) ** 1.3)
            thick_blade = 0.055 * u
            thick_total = thick_stem + thick_blade
            
            v_clamped = max(-0.99, min(0.99, v))
            oval_factor = math.sqrt(1.0 - v_clamped ** 2)
            row_T.append(max(0.016, thick_total * oval_factor))
            
        grid_C.append(row_C)
        grid_thickness.append(row_T)
        
    # Calculate surface normals for front/back offsetting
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
        
    # Generate front and back vertices forming a 3D manifold volumetric solid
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
        
    # Create front grid faces
    for i in range(Nu):
        for j in range(Nv):
            bm.faces.new((
                grid_front[i][j],
                grid_front[i+1][j],
                grid_front[i+1][j+1],
                grid_front[i][j+1]
            ))
            
    # Create back grid faces (reversed winding)
    for i in range(Nu):
        for j in range(Nv):
            bm.faces.new((
                grid_back[i][j],
                grid_back[i][j+1],
                grid_back[i+1][j+1],
                grid_back[i+1][j]
            ))
            
    # Bridge outer perimeter edges to form a completely watertight closed mesh
    # Left lateral margin (j = 0)
    for i in range(Nu):
        bm.faces.new((
            grid_front[i][0],
            grid_back[i][0],
            grid_back[i+1][0],
            grid_front[i+1][0]
        ))
        
    # Right lateral margin (j = Nv)
    for i in range(Nu):
        bm.faces.new((
            grid_front[i+1][Nv],
            grid_back[i+1][Nv],
            grid_back[i][Nv],
            grid_front[i][Nv]
        ))
        
    # Top edge outlining tines and notches (i = Nu)
    for j in range(Nv):
        bm.faces.new((
            grid_front[Nu][j],
            grid_front[Nu][j+1],
            grid_back[Nu][j+1],
            grid_back[Nu][j]
        ))
        
    # Bottom stem edge (i = 0)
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

def create_encrusting_base(name="CoralBase", radius=1.05, height=0.35):
    """Generates the solid encrusting basal mass from which all antler branches emerge."""
    bm = bmesh.new()
    
    n_rings = 8
    n_seg = 24
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = height * (1.0 - (v_factor ** 1.6))
        curr_rad = radius * (0.25 + 0.75 * v_factor)
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.12 * math.sin(5.0 * angle + r * 0.4) + 0.06 * math.cos(3.0 * angle)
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
            
    # Cap top center
    top_center = bm.verts.new((0, 0, height))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[0][s], rings[0][s_next], top_center))
        
    # Cap bottom center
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

def add_integrated_corallites(bm, ratio=0.12, seed=42):
    """Extrudes discrete corallite cups directly from mesh faces for realistic surface detail."""
    random.seed(seed)
    bm.faces.ensure_lookup_table()
    candidate_faces = [f for f in bm.faces if 0.0001 < f.calc_area() < 0.015 and f.normal.z > -0.7]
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
            # Scale face inward toward center and push outward along normal
            v.co = center + (v.co - center) * 0.70 + norm * 0.014

def add_granular_noise(bm, seed=123):
    """Applies fine procedural granular texture noise directly to vertex coordinates."""
    random.seed(seed)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        # High-frequency 3D procedural sin/cos noise for rough granular skeletal surface
        p = v.co
        n1 = math.sin(p.x * 55.0 + p.y * 37.0 + seed)
        n2 = math.cos(p.y * 48.0 + p.z * 41.0 + seed * 2)
        n3 = math.sin(p.z * 62.0 + p.x * 43.0 + seed * 3)
        disp = Vector((n1, n2, n3)) * 0.006
        v.co += disp

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # 1. Create central encrusting basal mass
    base_obj = create_encrusting_base("CoralBase", radius=1.05, height=0.35)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Define primary broad palmate fan branches (Elk antler configuration)
    blade_configs = [
        # Major outer sweeping antler blades (fanning outward and upward)
        {"length": 2.1, "max_width": 0.80, "n_tines": 4, "yaw": 0,   "tilt": 42, "roll": 6,   "pos": (0.12, 0, 0.08)},
        {"length": 1.9, "max_width": 0.70, "n_tines": 3, "yaw": 50,  "tilt": 48, "roll": -8,  "pos": (0.08, 0.08, 0.08)},
        {"length": 2.2, "max_width": 0.85, "n_tines": 5, "yaw": 105, "tilt": 38, "roll": 10,  "pos": (0, 0.12, 0.08)},
        {"length": 1.8, "max_width": 0.65, "n_tines": 4, "yaw": 155, "tilt": 52, "roll": -6,  "pos": (-0.08, 0.08, 0.08)},
        {"length": 2.3, "max_width": 0.88, "n_tines": 5, "yaw": 205, "tilt": 40, "roll": 8,   "pos": (-0.12, 0, 0.08)},
        {"length": 2.0, "max_width": 0.75, "n_tines": 4, "yaw": 255, "tilt": 46, "roll": -10, "pos": (-0.08, -0.08, 0.08)},
        {"length": 2.1, "max_width": 0.80, "n_tines": 4, "yaw": 310, "tilt": 44, "roll": 6,   "pos": (0.08, -0.08, 0.08)},
        
        # Secondary inner palmate blades filling the crown
        {"length": 1.4, "max_width": 0.52, "n_tines": 3, "yaw": 25,  "tilt": 28, "roll": 4,   "pos": (0.04, 0.04, 0.18)},
        {"length": 1.5, "max_width": 0.56, "n_tines": 3, "yaw": 130, "tilt": 32, "roll": -5,  "pos": (-0.04, 0.04, 0.18)},
        {"length": 1.4, "max_width": 0.50, "n_tines": 3, "yaw": 235, "tilt": 30, "roll": 5,   "pos": (-0.04, -0.04, 0.18)},
        {"length": 1.3, "max_width": 0.48, "n_tines": 3, "yaw": 330, "tilt": 26, "roll": -4,  "pos": (0.04, -0.04, 0.18)},
    ]
    
    for idx, cfg in enumerate(blade_configs):
        b_obj = create_palmate_blade(
            name=f"PalmateBlade_{idx}",
            length=cfg["length"],
            max_width=cfg["max_width"],
            n_tines=cfg["n_tines"],
            seed=idx * 23 + 7
        )
        bpy.context.collection.objects.link(b_obj)
        
        # Position and orient blade outward from central base
        b_obj.location = Vector(cfg["pos"])
        b_obj.rotation_mode = 'ZYX'
        b_obj.rotation_euler = Euler((
            math.radians(cfg["yaw"]),
            math.radians(cfg["tilt"]),
            math.radians(cfg["roll"])
        ), 'ZYX')
        
        created_objects.append(b_obj)
        
    # 3. Join all components into one single master mesh
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # 4. Extrude integrated corallite cups directly into mesh geometry & add granular surface noise
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    add_integrated_corallites(bm, ratio=0.12, seed=101)
    add_granular_noise(bm, seed=888)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    # 5. Apply Smooth Shading
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)
    bpy.ops.object.shade_smooth()
        
    # 6. Apply Subdivision Surface modifier for soft organic curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()