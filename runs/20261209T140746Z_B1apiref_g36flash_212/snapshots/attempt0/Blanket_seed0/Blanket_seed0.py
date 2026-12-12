import bpy
import bmesh
import numpy as np
import math
from mathutils import Vector, Matrix

# 1. Clear scene and reset cursor
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.context.scene.cursor.location = (0, 0, 0)

# 2. Grid dimensions and resolution for high-detail fabric cloth modeling
nx, ny = 180, 135
lx, ly = 2.4, 1.8

x = np.linspace(-lx/2, lx/2, nx)
y = np.linspace(-ly/2, ly/2, ny)
xv, yv = np.meshgrid(x, y)

# 3. Procedural surface undulation & cloth rumples
# Multi-scale layered wave patterns to mimic a rumpled, soft fabric blanket laid out on a surface
zv = 0.042 * np.sin(1.8 * xv + 1.1 * yv) + 0.035 * np.cos(1.4 * xv - 2.0 * yv)

# Intersecting diagonal fold lines
d1 = 0.8 * xv + 0.6 * yv
d2 = -0.5 * xv + 0.85 * yv
zv += 0.022 * np.sin(5.5 * d1 + 1.2 * np.cos(3.5 * d2))
zv += 0.014 * np.sin(11.0 * d2 + 0.8 * np.sin(7.0 * d1))

# Fine micro-ripples across the fabric plane
zv += 0.005 * np.cos(22.0 * xv + 16.0 * yv) * np.sin(17.0 * xv - 21.0 * yv)

# Soft corner curling and edge draping behavior
dist_x = np.abs(xv) / (lx / 2.0)
dist_y = np.abs(yv) / (ly / 2.0)
corner_effect = (dist_x**3) * (dist_y**3)
zv += 0.038 * corner_effect * np.cos(2.5 * xv + 1.5 * yv)

# Simulate natural fabric wrinkle contraction (pulling vertices slightly towards crests)
dz_dx, dz_dy = np.gradient(zv, x[1] - x[0], y[1] - y[0])
xv_disp = xv - 0.009 * dz_dx
yv_disp = yv - 0.009 * dz_dy

# 4. Construct BMesh for Blanket Base Surface
bm = bmesh.new()

verts_grid = []
for j in range(ny):
    row = []
    for i in range(nx):
        vx = float(xv_disp[j, i])
        vy = float(yv_disp[j, i])
        vz = float(zv[j, i])
        v = bm.verts.new((vx, vy, vz))
        row.append(v)
    verts_grid.append(row)

bm.verts.ensure_lookup_table()

for j in range(ny - 1):
    for i in range(nx - 1):
        v1 = verts_grid[j][i]
        v2 = verts_grid[j][i+1]
        v3 = verts_grid[j+1][i+1]
        v4 = verts_grid[j+1][i]
        bm.faces.new((v1, v2, v3, v4))

bm.faces.ensure_lookup_table()

mesh = bpy.data.meshes.new("Blanket_Mesh")
bm.to_mesh(mesh)
bm.free()

blanket_obj = bpy.data.objects.new("Blanket", mesh)
bpy.context.collection.objects.link(blanket_obj)

# Set active object
bpy.context.view_layer.objects.active = blanket_obj
blanket_obj.select_set(True)

# 5. Apply Modifiers for Realistic Thickness and Fabric Softness
# Solidify for blanket thickness
mod_sol = blanket_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.008
mod_sol.offset = 0.0
mod_sol.use_rim = True

# Bevel for soft hem edge rounding
mod_bev = blanket_obj.modifiers.new(name="Bevel", type='BEVEL')
mod_bev.width = 0.0025
mod_bev.segments = 2
mod_bev.limit_method = 'ANGLE'

# Subdivision Surface for smooth organic cloth folds
mod_sub = blanket_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2

# Set smooth shading
bpy.ops.object.shade_smooth()

# 6. Add Detailed Perimeter Stitching / Hem Seam Geometry
stitch_margin_x = (lx / 2.0) - 0.035
stitch_margin_y = (ly / 2.0) - 0.035

def get_surface_z(x_val, y_val):
    ix = (x_val + lx/2.0) / lx * (nx - 1)
    iy = (y_val + ly/2.0) / ly * (ny - 1)
    ix0 = max(0, min(nx - 2, int(np.floor(ix))))
    iy0 = max(0, min(ny - 2, int(np.floor(iy))))
    fx = ix - ix0
    fy = iy - iy0
    z00 = zv[iy0, ix0]
    z10 = zv[iy0, ix0+1]
    z01 = zv[iy0+1, ix0]
    z11 = zv[iy0+1, ix0+1]
    return (1-fx)*(1-fy)*z00 + fx*(1-fy)*z10 + (1-fx)*fy*z01 + fx*fy*z11

stitches_bm = bmesh.new()

def add_stitch_line(p1, p2, num_stitches=80):
    for k in range(num_stitches):
        t1 = (k + 0.15) / num_stitches
        t2 = (k + 0.75) / num_stitches
        
        sx1 = float(p1[0] + t1 * (p2[0] - p1[0]))
        sy1 = float(p1[1] + t1 * (p2[1] - p1[1]))
        sz1 = float(get_surface_z(sx1, sy1) + 0.0045)

        sx2 = float(p1[0] + t2 * (p2[0] - p1[0]))
        sy2 = float(p1[1] + t2 * (p2[1] - p1[1]))
        sz2 = float(get_surface_z(sx2, sy2) + 0.0045)

        dir_vec = Vector((sx2 - sx1, sy2 - sy1, sz2 - sz1))
        length = dir_vec.length
        if length < 1e-6:
            continue
        
        mid = Vector(((sx1 + sx2)/2, (sy1 + sy2)/2, (sz1 + sz2)/2))
        
        res = bmesh.ops.create_cube(stitches_bm, size=1.0)
        verts = res['verts']
        
        rot = dir_vec.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        scale = Matrix.Scale(0.0012, 4, Vector((1, 0, 0))) @ \
                Matrix.Scale(0.0012, 4, Vector((0, 1, 0))) @ \
                Matrix.Scale(length / 2.0, 4, Vector((0, 0, 1)))
        
        transform_mat = Matrix.Translation(mid) @ rot @ scale
        bmesh.ops.transform(stitches_bm, matrix=transform_mat, verts=verts)

c1 = (-stitch_margin_x, -stitch_margin_y)
c2 = (stitch_margin_x, -stitch_margin_y)
c3 = (stitch_margin_x, stitch_margin_y)
c4 = (-stitch_margin_x, stitch_margin_y)

add_stitch_line(c1, c2, num_stitches=110)
add_stitch_line(c2, c3, num_stitches=80)
add_stitch_line(c3, c4, num_stitches=110)
add_stitch_line(c4, c1, num_stitches=80)

stitch_mesh = bpy.data.meshes.new("Stitches_Mesh")
stitches_bm.to_mesh(stitch_mesh)
stitches_bm.free()

stitch_obj = bpy.data.objects.new("Blanket_Stitches", stitch_mesh)
bpy.context.collection.objects.link(stitch_obj)
stitch_obj.parent = blanket_obj

# Re-select main object
bpy.ops.object.select_all(action='DESELECT')
blanket_obj.select_set(True)
bpy.context.view_layer.objects.active = blanket_obj
