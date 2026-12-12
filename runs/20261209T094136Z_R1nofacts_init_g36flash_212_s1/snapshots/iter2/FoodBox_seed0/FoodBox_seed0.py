import bpy
import bmesh
import math

# Clear existing scene objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Geometry Construction: Boxy Food Packaging Box
# ---------------------------------------------------------
def create_food_packaging_box():
    # Adjust box proportions to be squat and cube-like (Width X, Depth Y, Height Z in meters)
    w, d, h = 0.16, 0.14, 0.16

    mesh = bpy.data.meshes.new("FoodBoxMesh")
    obj = bpy.data.objects.new("FoodBox", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Create base cube scaled to boxy packaging dimensions
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h

    # Integrated Top Flap Crease / Fold Details (manifold geometric detail)
    top_faces = [f for f in bm.faces if f.normal.z > 0.9]
    if top_faces:
        bmesh.ops.inset_individual(bm, faces=top_faces, thickness=0.003, depth=-0.0006)

    # Integrated Bottom Flap Seam Details
    bottom_faces = [f for f in bm.faces if f.normal.z < -0.9]
    if bottom_faces:
        bmesh.ops.inset_individual(bm, faces=bottom_faces, thickness=0.003, depth=-0.0006)

    # Integrated Paperboard Side Glue Seam Ridge (along back-right vertical edge)
    for v in bm.verts:
        if abs(v.co.x - (w / 2.0)) < 0.001 and abs(v.co.y - (d / 2.0)) < 0.001:
            v.co.x += 0.001

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # Bevel Modifier for realistic soft cardboard edges
    bevel = obj.modifiers.new(name="PaperBevel", type='BEVEL')
    bevel.width = 0.002
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    # Align strictly with global XYZ axes (Z-up, standard orientation)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.location = (0.0, 0.0, 0.0)

    return obj

box_object = create_food_packaging_box()