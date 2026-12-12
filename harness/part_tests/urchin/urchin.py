import bpy, math
bpy.ops.mesh.primitive_uv_sphere_add(radius=1)
for i in range(50):
    z = 1 - 2*(i+0.5)/50; r = math.sqrt(1-z*z); t = i*2.39996
    d = (r*math.cos(t), r*math.sin(t), z)
    bpy.ops.mesh.primitive_cone_add(radius1=0.06, depth=0.8, location=tuple(0.9*c + 0.4*c for c in d))
    o = bpy.context.object; o.rotation_mode = "QUATERNION"
    from mathutils import Vector; o.rotation_quaternion = Vector((0,0,1)).rotation_difference(Vector(d))
