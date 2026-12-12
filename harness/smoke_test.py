"""End-to-end check of the Blender server. Run: python3 harness/smoke_test.py [out_dir]"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from session import BlenderSession, SessionCrashed, ToolError  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "runs/smoke").resolve()

# A two-part object: a subdivided box body plus a deliberately floating sphere.
CODE = """
import bpy
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
body = bpy.context.active_object; body.name = "Body"
body.modifiers.new("Subsurf", "SUBSURF").levels = 2
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=(0, 0, 1.0))
bpy.context.active_object.name = "Floater"
print("built", len(bpy.data.objects))
"""


def check(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    return cond


def main():
    ok = True
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    with BlenderSession(log_path=str(OUT / "blender.log")) as s:
        info = s.call("ping")
        print("Blender", info["blender_version"], f"(startup {time.time()-t0:.1f}s)")
        s.call("reset")
        r = s.call("exec_python", code=CODE)
        ok &= check("exec_python runs and captures stdout", r["ok"] and "built" in r["stdout"])
        bad = s.call("exec_python", code="raise ValueError('boom')")
        ok &= check("exec_python reports tracebacks", not bad["ok"] and "boom" in bad["traceback"])

        summ = s.call("scene_summary")
        ok &= check("scene_summary sees 2 meshes", summ["n_meshes"] == 2)
        st = s.call("mesh_stats", name="Body")
        ok &= check(f"mesh_stats on subdivided cube: quads={st['quads']} manifold",
                    st["quad_ratio"] == 1.0 and st["non_manifold_edges"] == 0 and st["loose_parts"] == 1)

        snap = s.call("snapshot", path=str(OUT / "iter_0.blend"))["path"]
        s.call("exec_python", code="import bpy; bpy.data.objects.remove(bpy.data.objects['Floater'])")
        s.call("restore", path=snap)
        ok &= check("snapshot/restore round-trips", s.call("scene_summary")["n_meshes"] == 2)

        glb = s.call("export_glb", path=str(OUT / "iter_0.glb"))
        ok &= check("export_glb writes file", Path(glb["path"]).stat().st_size > 0)

        for shading in ("clay", "matcap", "cycles_default"):
            t = time.time()
            rv = s.call("render_views", out_dir=str(OUT / "renders"), shading=shading,
                        resolution=256, samples=16, timeout=300)
            ok &= check(f"render_views[{shading}] 4 views in {time.time()-t:.1f}s",
                        len(rv["paths"]) == 4 and all(Path(p).exists() for p in rv["paths"]))
        ok &= check("render leaves no rig objects", s.call("scene_summary")["n_objects"] == 2)

        before = s.call("scene_summary")
        rv = s.call("render_views", out_dir=str(OUT / "renders"), shading="clay", views="turntable4+ortho3",
                    overlays=["wireframe", "cage_wireframe"], resolution=256, layout="contact_sheet", timeout=300)
        ok &= check("turntable4+ortho3 + wireframe overlays -> 7 views + contact sheet",
                    len(rv["paths"]) == 7 and Path(rv["contact_sheet"]).exists())
        rv = s.call("render_views", out_dir=str(OUT / "renders"), shading="part_ids", views="ortho3",
                    resolution=256, timeout=300)
        import json
        legend = json.loads(Path(rv["legend"]).read_text())
        ok &= check(f"part_ids legend: 2 parts, floater flagged ({legend['summary']['floating_parts']} floating)",
                    legend["n_parts"] == 2 and legend["summary"]["floating_parts"] == 2)
        rv = s.call("render_views", out_dir=str(OUT / "renders"), shading="matcap", views="ortho3",
                    aovs=["normal", "depth", "silhouette"], resolution=256, timeout=300)
        ok &= check("aovs normal/depth/silhouette -> 3 views each",
                    all(len(rv["aov_paths"][k]) == 3 and all(Path(p).exists() for p in rv["aov_paths"][k])
                        for k in ("normal", "depth", "silhouette")))
        rv = s.call("render_views", out_dir=str(OUT / "renders"), shading="cycles_default", framing="upstream",
                    resolution=128, samples=8, timeout=300)
        ok &= check("framing=upstream renders", len(rv["paths"]) == 4)
        ok &= check("all render conditions leave the scene unchanged", s.call("scene_summary") == before)

        try:
            s.call("no_such_tool")
            ok &= check("unknown tool raises", False)
        except ToolError:
            ok &= check("unknown tool raises ToolError", True)

        try:
            s.call("exec_python", code="import time; time.sleep(30)", timeout=2)
            ok &= check("timeout restarts Blender", False)
        except SessionCrashed:
            ok &= check("timeout kills+restarts Blender", s.call("ping")["blender_version"] is not None)

    print(f"\n{'ALL PASSED' if ok else 'SOME CHECKS FAILED'}  ({time.time()-t0:.1f}s)  outputs in {OUT}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
