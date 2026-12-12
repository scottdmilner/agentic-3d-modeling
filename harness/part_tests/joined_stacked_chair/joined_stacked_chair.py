import bpy, runpy, os
runpy.run_path(os.path.join(os.path.dirname(__file__), "..", "stacked_chair", "stacked_chair.py"))
bpy.ops.object.select_all(action="SELECT"); bpy.context.view_layer.objects.active = bpy.context.scene.objects[0]
bpy.ops.object.join()
