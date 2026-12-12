import bpy, math
bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=2, location=(0,0,1))
for i in range(40):
    a = i*2.39996; z = 0.1 + 1.8*i/40
    bpy.ops.mesh.primitive_plane_add(size=0.2, location=(0.05*math.cos(a) + 0.1*math.cos(a), 0.05*math.sin(a) + 0.1*math.sin(a), z), rotation=(0,0,a))
