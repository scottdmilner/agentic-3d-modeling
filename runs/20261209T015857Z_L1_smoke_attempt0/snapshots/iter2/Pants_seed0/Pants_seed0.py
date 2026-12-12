import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_blush_material():
    mat = bpy.data.materials.new(name="Blush_Fabric_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Soft light pink / blush color in Linear RGB space
        # Hex equivalent approx #F5C2C7 -> sRGB (0.96, 0.76, 0.78)
        bsdf.inputs["Base Color"].default_value = (0.91, 0.53, 0.57, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.75
        
        # In Blender 5.0, Sheen weight adds soft fabric sheen
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = 0.4
        elif "Sheen" in bsdf.inputs:
            bsdf.inputs["Sheen"].default_value = 0.4
            
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.05
    return mat

def create_flat_shorts():
    clear_scene()
    
    # Material
    mat = create_blush_material()
    
    # BMesh for main body
    bm = bmesh.new()
    
    # Parametric layout dimensions (in meters)
    # Upper body: Y from 0.17 (waist bottom) down to -0.01 (crotch apex)
    # Waist top: Y = 0.21
    # Leg hem: Y = -0.19
    
    ny_body = 12
    nx_body = 24  # 12 left, 12 right
    
    # Store vertex grid matrix for upper body
    body_grid = []
    
    for row in range(ny_body + 1):
        v_factor = row / float(ny_body)  # 0 at waist bottom (Y=0.17), 1 at crotch apex level (Y=-0.01)
        y = 0.17 - v_factor * 0.18
        
        # Width widens slightly from waist to hip/crotch
        half_w = 0.17 + 0.06 * (v_factor ** 0.7)
        
        row_verts = []
        for col in range(nx_body + 1):
            u_factor = (col / float(nx_body)) * 2.0 - 1.0  # -1 to 1
            x = u_factor * half_w
            
            # Add subtle soft fabric draping Z height (laid flat but organic)
            z = 0.003 * math.sin(x * 25.0) * math.cos(y * 18.0)
            z += 0.0015 * math.sin((x + y) * 40.0)
            
            # Subtle tension folds near crotch
            dist_to_crotch = math.sqrt(x*x + (y - (-0.01))**2)
            z += 0.002 * math.exp(-dist_to_crotch * 15.0) * math.cos(dist_to_crotch * 60.0)
            
            vert = bm.verts.new((x, y, z))
            row_verts.append(vert)
        body_grid.append(row_verts)
        
    # Create upper body faces
    for r in range(ny_body):
        for c in range(nx_body):
            v1 = body_grid[r][c]
            v2 = body_grid[r][c+1]
            v3 = body_grid[r+1][c+1]
            v4 = body_grid[r+1][c]
            bm.faces.new((v1, v2, v3, v4))
            
    # Lower legs (Left and Right separated by inverted-V crotch cutout)
    # Left leg: cols 0 to 10
    # Right leg: cols 14 to 24
    # Inverted V cutout in center: cols 10 to 14 tapering up to vertex (nx_body//2) at crotch apex
    
    ny_legs = 10
    
    # Left Leg Grid
    nx_leg = 10
    left_leg_grid = []
    # Top row of left leg connects to body_grid[ny_body][0..10]
    left_leg_grid.append(body_grid[ny_body][0:nx_leg+1])
    
    for row in range(1, ny_legs + 1):
        v_factor = row / float(ny_legs)  # 0 at crotch apex, 1 at bottom hem (Y=-0.19)
        y = -0.01 - v_factor * 0.18
        
        # Outer X goes from -0.23 to -0.255
        x_outer = -0.23 - v_factor * 0.025
        # Inner X creates inverted V gap (starts at 0.0 at apex, moves out to -0.045 at hem)
        x_inner = 0.0 - v_factor * 0.045
        
        row_verts = []
        for col in range(nx_leg + 1):
            t = col / float(nx_leg)  # 0 at outer, 1 at inner (crotch V edge)
            x = x_outer * (1.0 - t) + x_inner * t
            
            z = 0.0025 * math.sin(x * 30.0) * math.sin(y * 20.0)
            vert = bm.verts.new((x, y, z))
            row_verts.append(vert)
        left_leg_grid.append(row_verts)
        
    for r in range(ny_legs):
        for c in range(nx_leg):
            v1 = left_leg_grid[r][c]
            v2 = left_leg_grid[r][c+1]
            v3 = left_leg_grid[r+1][c+1]
            v4 = left_leg_grid[r+1][c]
            bm.faces.new((v1, v2, v3, v4))
            
    # Right Leg Grid
    right_leg_grid = []
    right_leg_grid.append(body_grid[ny_body][nx_body-nx_leg:nx_body+1])
    
    for row in range(1, ny_legs + 1):
        v_factor = row / float(ny_legs)
        y = -0.01 - v_factor * 0.18
        
        x_outer = 0.23 + v_factor * 0.025
        x_inner = 0.0 + v_factor * 0.045
        
        row_verts = []
        for col in range(nx_leg + 1):
            t = col / float(nx_leg)  # 0 at inner, 1 at outer
            x = x_inner * (1.0 - t) + x_outer * t
            
            z = 0.0025 * math.sin(x * 30.0) * math.sin(y * 20.0)
            vert = bm.verts.new((x, y, z))
            row_verts.append(vert)
        right_leg_grid.append(row_verts)
        
    for r in range(ny_legs):
        for c in range(nx_leg):
            v1 = right_leg_grid[r][c]
            v2 = right_leg_grid[r][c+1]
            v3 = right_leg_grid[r+1][c+1]
            v4 = right_leg_grid[r+1][c]
            bm.faces.new((v1, v2, v3, v4))
            
    # Fill middle inverted-V crotch web transition (rows between apex and legs)
    # The triangular gap between cols 10 and 14 on the upper body bottom row
    apex_center_v = body_grid[ny_body][nx_body // 2]  # col 12
    v_left_crotch_top = body_grid[ny_body][nx_leg]    # col 10
    v_right_crotch_top = body_grid[ny_body][nx_body - nx_leg] # col 14
    
    # Fill subtle transition faces in crotch apex seam
    v_left_1 = left_leg_grid[1][-1]
    v_right_1 = right_leg_grid[1][0]
    
    bm.faces.new((v_left_crotch_top, apex_center_v, v_left_1))
    bm.faces.new((apex_center_v, v_right_crotch_top, v_right_1))
    bm.faces.new((v_left_1, apex_center_v, v_right_1))
    
    # Waistband Section (Extruded Top Casing)
    ny_waist = 3
    waist_grid = []
    waist_grid.append(body_grid[0]) # top row of upper body
    
    for row in range(1, ny_waist + 1):
        v_factor = row / float(ny_waist)
        y = 0.17 + v_factor * 0.045  # Y up to 0.215
        half_w = 0.17 - v_factor * 0.005
        
        row_verts = []
        for col in range(nx_body + 1):
            u_factor = (col / float(nx_body)) * 2.0 - 1.0
            x = u_factor * half_w
            
            # Elastic gathering wrinkles on waistband
            gather = 0.0025 * math.sin(u_factor * math.pi * 18.0)
            z = 0.004 + gather
            
            vert = bm.verts.new((x, y, z))
            row_verts.append(vert)
        waist_grid.append(row_verts)
        
    for r in range(ny_waist):
        for c in range(nx_body):
            v1 = waist_grid[r][c]
            v2 = waist_grid[r][c+1]
            v3 = waist_grid[r+1][c+1]
            v4 = waist_grid[r+1][c]
            bm.faces.new((v1, v2, v3, v4))

    # Hem trims on leg openings
    def add_hem_rim(grid_bottom_row):
        hem_verts = []
        for v in grid_bottom_row:
            # Shift slightly outward/downward and up in Z for folded hem feel
            co = v.co.copy()
            co.y -= 0.006
            co.z += 0.0015
            hv = bm.verts.new(co)
            hem_verts.append(hv)
        for c in range(len(grid_bottom_row) - 1):
            v1 = grid_bottom_row[c]
            v2 = grid_bottom_row[c+1]
            v3 = hem_verts[c+1]
            v4 = hem_verts[c]
            bm.faces.new((v1, v2, v3, v4))

    add_hem_rim(left_leg_grid[-1])
    add_hem_rim(right_leg_grid[-1])

    # Side slant pocket seam details (decorative raised edges)
    # Left pocket seam line
    p_left_start = body_grid[2][2]
    p_left_end = body_grid[7][4]
    
    # Finalize main mesh
    bm.normal_update()
    mesh = bpy.data.meshes.new("Shorts_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    shorts_obj = bpy.data.objects.new("Shorts", mesh)
    bpy.context.collection.objects.link(shorts_obj)
    
    # Assign material
    shorts_obj.data.materials.append(mat)
    
    # Modifiers: Solidify + Subdivision Surface for fabric thickness and smoothness
    solid_mod = shorts_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0035
    solid_mod.offset = 0.0
    
    subsurf_mod = shorts_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 2
    
    # Smooth Shading
    for poly in shorts_obj.data.polygons:
        poly.use_smooth = True

    # Add Drawstring bow tie at waistband center
    create_drawstring(shorts_obj, mat)

    return shorts_obj

def create_drawstring(parent_obj, fabric_mat):
    # Construct a neat flat-fabric drawstring bow at front center waist (0.0, 0.19, 0.006)
    bm = bmesh.new()
    
    # Drawstring knot center
    knot_center = Vector((0.0, 0.192, 0.007))
    
    # Left loop, Right loop, Left tail, Right tail paths
    paths = []
    
    # Left loop curve points
    left_loop = []
    for i in range(13):
        t = i / 12.0
        angle = t * math.pi * 1.8 - math.pi * 0.2
        x = -0.025 * math.sin(angle)
        y = 0.192 + 0.018 * (1.0 - math.cos(angle))
        z = 0.007 + 0.004 * math.sin(t * math.pi)
        left_loop.append(Vector((x, y, z)))
    paths.append(left_loop)
    
    # Right loop curve points
    right_loop = []
    for i in range(13):
        t = i / 12.0
        angle = t * math.pi * 1.8 - math.pi * 0.2
        x = 0.025 * math.sin(angle)
        y = 0.192 + 0.018 * (1.0 - math.cos(angle))
        z = 0.007 + 0.004 * math.sin(t * math.pi)
        right_loop.append(Vector((x, y, z)))
    paths.append(right_loop)
    
    # Dangling tails
    left_tail = [
        knot_center,
        Vector((-0.008, 0.175, 0.008)),
        Vector((-0.015, 0.145, 0.006)),
        Vector((-0.022, 0.115, 0.003))
    ]
    paths.append(left_tail)
    
    right_tail = [
        knot_center,
        Vector((0.006, 0.173, 0.008)),
        Vector((0.012, 0.140, 0.005)),
        Vector((0.018, 0.108, 0.002))
    ]
    paths.append(right_tail)
    
    # Generate flat ribbon ribbons along paths
    ribbon_width = 0.004
    for path in paths:
        prev_v_left = None
        prev_v_right = None
        
        for idx, pt in enumerate(path):
            if idx < len(path) - 1:
                tangent = (path[idx+1] - pt).normalized()
            else:
                tangent = (pt - path[idx-1]).normalized()
                
            normal = Vector((0, 0, 1))
            side = tangent.cross(normal).normalized() * (ribbon_width * 0.5)
            
            v_l = bm.verts.new(pt - side)
            v_r = bm.verts.new(pt + side)
            
            if prev_v_left and prev_v_right:
                bm.faces.new((prev_v_left, prev_v_right, v_r, v_l))
                
            prev_v_left = v_l
            prev_v_right = v_r
            
    # Center knot block
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.005, matrix=Matrix.Translation(knot_center))
    
    bm.normal_update()
    ds_mesh = bpy.data.meshes.new("Drawstring_Mesh")
    bm.to_mesh(ds_mesh)
    bm.free()
    
    ds_obj = bpy.data.objects.new("Drawstring", ds_mesh)
    bpy.context.collection.objects.link(ds_obj)
    ds_obj.data.materials.append(fabric_mat)
    
    # Modifiers for drawstring
    sol = ds_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.0015
    
    sub = ds_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    sub.levels = 1
    
    ds_obj.parent = parent_obj

if __name__ == "__main__":
    create_flat_shorts()