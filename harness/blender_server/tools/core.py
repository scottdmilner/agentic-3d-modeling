"""Session control: reset, raw Python execution, snapshots, export."""

import contextlib
import io
import os
import traceback

import bpy

from . import Shutdown, tool


@tool
def ping():
    return {"blender_version": bpy.app.version_string, "background": bpy.app.background}


@tool
def shutdown():
    raise Shutdown()


@tool
def reset():
    """Reproduce the scene upstream scripts start in (3DCodeBench core/export_glb.py + render.py
    `_clear_scene`): factory startup, then delete all objects and meshes/curves/cameras/lights/
    materials/node_groups. The World and the default "Collection" survive, and scripts rely on
    that (`scene.world.use_nodes`); an empty factory scene has no world."""
    bpy.ops.wm.read_factory_settings(use_empty=False)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for col in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras,
                bpy.data.lights, bpy.data.materials, bpy.data.node_groups):
        for item in list(col):
            col.remove(item)
    bpy.context.scene.cursor.location = (0, 0, 0)
    return {"objects": len(bpy.data.objects), "world": bpy.context.scene.world is not None}


@tool
def exec_python(code, filename="<agent>", run_name="__main__"):
    """Run code in a fresh namespace. Scene state persists between calls;
    Python globals do not (state should live in the scene, not in variables).
    run_name defaults to __main__ like upstream's runpy, so `if __name__ == "__main__":` scripts run."""
    out, err = io.StringIO(), io.StringIO()
    ns = {"__name__": run_name, "bpy": bpy}
    ok, tb = True, None
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            exec(compile(code, filename, "exec"), ns)
        except (Exception, SystemExit):  # a user sys.exit() must not take the server down
            ok, tb = False, traceback.format_exc()
    return {"ok": ok, "stdout": out.getvalue()[-20000:], "stderr": err.getvalue()[-20000:],
            "traceback": tb, "n_objects": len(bpy.data.objects)}


@tool
def snapshot(path):
    """Save the current scene to a .blend file (used for undo and per-iteration archiving)."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), copy=True, check_existing=False)
    return {"path": os.path.abspath(path)}


@tool
def restore(path):
    """Replace the current scene with a saved snapshot."""
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(path))
    return {"objects": len(bpy.data.objects)}


@tool
def export_glb(path, geometry_only=True):
    """Export all mesh objects to GLB. geometry_only=True matches 3DCodeBench's
    white geometry GLB used for Chamfer / Uni3D."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("no mesh objects to export")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    kwargs = dict(filepath=os.path.abspath(path), export_format="GLB",
                  use_selection=True, export_apply=True)
    if geometry_only:
        kwargs["export_materials"] = "NONE"
    bpy.ops.export_scene.gltf(**kwargs)
    return {"path": os.path.abspath(path), "n_meshes": len(meshes)}
