import bmesh
import bpy
import math
from mathutils import Vector

# ---------------------------------------------------------
# Scene Initialization
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

bpy.context.scene.cursor.location = (0, 0, 0)


# ---------------------------------------------------------
# Profile Coordinate Generator
# ---------------------------------------------------------
def generate_pot_profile():
    coords = []

    # Key design parameters for wide hemispherical pot
    r_hole = 0.07  # Central drainage hole radius
    z_bottom = 0.0  # Base level
    z_recess = 0.035  # Height of recessed base cavity
    r_recess_out = 0.32  # Inner radius of bottom foot ring
    r_foot = 0.38  # Outer radius of bottom foot ring contact point

    r_rim_out = 1.00  # Wide open outer rim radius
    z_rim = 0.72  # Pot height

    r_rim_in = 0.92  # Inner rim radius (gives wall thickness ~0.08)
    z_in_bottom = 0.06  # Interior floor Z position

    # 1. Drainage hole bottom exit & recessed base profile
    coords.append((r_hole, 0.0, z_bottom))
    coords.append((r_hole, 0.0, z_recess))
    coords.append((r_recess_out, 0.0, z_recess))
    coords.append((r_foot, 0.0, z_bottom))

    # 2. Outer hemispherical bowl curve
    n_outer = 32
    for i in range(1, n_outer + 1):
        t = i / n_outer
        angle = t * (math.pi / 2.0)
        # Smooth outward curvature for a rounded bowl shape
        r = r_foot + (r_rim_out - r_foot) * (math.sin(angle) ** 0.82)
        z = z_bottom + z_rim * (1.0 - math.cos(angle))
        coords.append((r, 0.0, z))

    # 3. Smooth rolled lip top profile
    n_lip = 10
    r_lip_ctr = (r_rim_out + r_rim_in) / 2.0
    r_lip_rad = (r_rim_out - r_rim_in) / 2.0
    z_lip_height = 0.035

    for i in range(1, n_lip):
        t = i / n_lip
        ang = t * math.pi
        r = r_lip_ctr + r_lip_rad * math.cos(ang)
        z = z_rim + z_lip_height * math.sin(ang)
        coords.append((r, 0.0, z))

    coords.append((r_rim_in, 0.0, z_rim))

    # 4. Inner hemispherical wall cavity
    n_inner = 32
    for i in range(1, n_inner + 1):
        t = i / n_inner
        angle = (1.0 - t) * (math.pi / 2.0)
        r = r_hole + (r_rim_in - r_hole) * (math.sin(angle) ** 0.82)
        z = z_in_bottom + (z_rim - z_in_bottom) * (1.0 - math.cos(angle))
        coords.append((r, 0.0, z))

    # 5. Inner drain hole top edge (connects back down to bottom exit)
    coords.append((r_hole, 0.0, z_in_bottom))

    return coords


# ---------------------------------------------------------
# Mesh & Object Construction
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("HemisphericalPlantPot_Mesh")
pot_obj = bpy.data.objects.new("HemisphericalPlantPot", mesh)
bpy.context.collection.objects.link(pot_obj)

bpy.context.view_layer.objects.active = pot_obj
pot_obj.select_set(True)

# Build 2D cross-section profile in bmesh
coords = generate_pot_profile()
bm = bmesh.new()
verts = [bm.verts.new(c) for c in coords]

for i in range(len(verts)):
    v1 = verts[i]
    v2 = verts[(i + 1) % len(verts)]
    bm.edges.new((v1, v2))

bm.to_mesh(mesh)
bm.free()
mesh.update()

# Revolute profile 360 degrees using Screw Modifier
screw_mod = pot_obj.modifiers.new(name="Screw", type="SCREW")
screw_mod.axis = "Z"
screw_mod.angle = 2.0 * math.pi
screw_mod.steps = 64
screw_mod.render_steps = 64
screw_mod.use_smooth_shade = True
screw_mod.use_merge_vertices = True
screw_mod.merge_threshold = 0.0005

bpy.ops.object.modifier_apply(modifier=screw_mod.name)

# ---------------------------------------------------------
# Mesh Cleaning & Subdivision Surface
# ---------------------------------------------------------
bm = bmesh.new()
bm.from_mesh(pot_obj.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(pot_obj.data)
bm.free()
pot_obj.data.update()

# Refine mesh curvature smoothness
subsurf = pot_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf.levels = 1
subsurf.render_levels = 1
bpy.ops.object.modifier_apply(modifier=subsurf.name)

# Final smooth shading setup
bpy.ops.object.shade_smooth()