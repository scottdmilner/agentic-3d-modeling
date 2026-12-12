import bpy
bpy.ops.mesh.primitive_cube_add(location=(0,0,0.5)); bpy.context.object.scale=(0.5,0.5,0.05)
for x in (-0.4,0.4):
    for y in (-0.4,0.4):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=0.5, location=(x,y,0.25))
bpy.ops.mesh.primitive_cube_add(location=(0,0.45,0.9)); bpy.context.object.scale=(0.5,0.05,0.45)
