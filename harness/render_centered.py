"""Secondary evaluation renders with correct centering (local, no API calls).

Upstream core/render.py recenters by moving only root meshes, so meshes parented to an Empty
render off-center, and SigLIP-2 / DINOv3 then penalize parenting rather than geometry. This
re-renders each *executed* output with the identical Cycles rig (lights, material, camera math,
512 px, 64 spp), centered on the true bbox. Output files use the same names, so upstream's
metrics/image_similarity.py scores them unchanged:

    <out_root>/<inst>/renders/Image_{005,015,025,035}.png + render_log.json

For scripts that don't parent, this is pixel-identical to upstream (checked: Fish).

    python harness/render_centered.py --results runs/<x>/snapshots/single --out runs/<x>/snapshots_centered/single

Material-independent variant (--shading clay): Workbench studio light + cavity, every mesh one uniform
gray, so image similarity measures shape rather than whether the creator wrote materials. Scored against
clay renders of the ground-truth scripts, which --ground-truth writes in image_similarity.py's
--data-root layout (<out>/<inst>/images/Image_*.png):

    python harness/render_centered.py --ground-truth --shading clay --out runs/<UTC>_clay_gt
    python harness/render_centered.py --shading clay --results runs/<x>/snapshots/iter0 --out runs/<x>/snapshots_clay/iter0

Non-default shadings are cached by content hash (script + shading + resolution + samples + CACHE_VERSION)
in runs/_metric_cache/<CACHE_VERSION>/<key>/, so an identical script renders once across stages and runs.
The default (cycles_default) path is unchanged and uncached.
"""

import argparse
import hashlib
import json
import os
import queue
import shutil
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from session import BlenderSession, SessionCrashed, ToolError  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]
GT_ROOT = PROJECT / "external" / "3dcodebench" / "benchmark" / "categories"
CACHE_VERSION = "clay_v1"   # bump if the clay rig (render.py _setup_workbench / camera) changes
CACHE_ROOT = Path(os.environ.get("RENDER_CACHE_ROOT", PROJECT / "runs" / "_metric_cache"))  # env: tests
VIEW_NAMES = {"az045": "Image_005.png", "az135": "Image_015.png", "az225": "Image_025.png", "az315": "Image_035.png"}
DROP_CAMS_LIGHTS = ("import bpy\nfor o in list(bpy.context.scene.objects):\n"
                    "    if o.type in ('CAMERA', 'LIGHT'): bpy.data.objects.remove(o, do_unlink=True)")

# Clay only: undo scene state a script can set that changes Workbench pixels independently of geometry.
# Scripts that call read_factory_settings(use_empty=True) have no World (black background instead of the
# factory gray), and some set color management / compositor / Freestyle. Values = Blender 5.0 factory.
NORMALIZE_CLAY = """import bpy
sc = bpy.context.scene
w = bpy.data.worlds.new("_clay_world")
w.color = (0.05087608844041824,) * 3
sc.world = w
v = sc.view_settings
sc.display_settings.display_device = "sRGB"
v.view_transform, v.look, v.exposure, v.gamma, v.use_curve_mapping = "AgX", "None", 0.0, 1.0, False
sc.render.use_compositing = sc.render.use_sequencer = sc.render.use_freestyle = False
sc.render.dither_intensity = 1.0
sc.display.render_aa = "8"
for o in sc.objects:
    if o.type == "MESH":
        o.display_type = "TEXTURED"
"""


def executed(inst_dir):
    rl = inst_dir / "renders" / "render_log.json"
    if not rl.exists():
        return False
    r = json.loads(rl.read_text())
    return r.get("status") == "OK" and (r.get("n_meshes") or 0) > 0


def render_one(s, inst_dir, out_dir, resolution, samples, timeout):
    inst = inst_dir.name
    rdir = out_dir / inst / "renders"
    log = rdir / "render_log.json"
    if log.exists():
        return json.loads(log.read_text())["status"]
    rdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    rec = {"script": str(inst_dir / f"{inst}.py"), "framing": "centered", "resolution": resolution,
           "samples": samples, "status": None, "n_meshes": 0, "error": None}
    try:
        s.call("reset")
        r = s.call("exec_python", code=(inst_dir / f"{inst}.py").read_text(), filename=f"{inst}.py",
                   timeout=timeout)
        if not r["ok"]:
            rec["status"], rec["error"] = "ERR_EXEC", (r["traceback"] or "")[-2000:]
        else:
            s.call("exec_python", code=DROP_CAMS_LIGHTS)
            rec["n_meshes"] = s.call("scene_summary")["n_meshes"]
            if not rec["n_meshes"]:
                rec["status"] = "ERR_NO_MESH"
            else:
                tmp = rdir / "_tmp"
                res = s.call("render_views", out_dir=str(tmp), shading="cycles_default", views="turntable4",
                             framing="centered", resolution=resolution, samples=samples, timeout=timeout)
                for p in res["paths"]:
                    view = Path(p).stem.split("_")[-1]
                    shutil.move(p, rdir / VIEW_NAMES[view])
                shutil.rmtree(tmp, ignore_errors=True)
                rec["status"] = "OK"
    except (ToolError, SessionCrashed) as e:
        rec["status"], rec["error"] = "ERR_RENDER", str(e)[-2000:]
    rec["latency_s"] = round(time.time() - t0, 2)
    log.write_text(json.dumps(rec, indent=2))
    return rec["status"]


def cache_key(code, shading, resolution, samples):
    return hashlib.sha256(f"{CACHE_VERSION}|{shading}|{resolution}|{samples}|".encode() + code.encode()).hexdigest()


def _render_into(s, code, filename, dest, shading, resolution, samples, timeout):
    """Execute `code` in a fresh scene and render turntable4 into dest/Image_*.png. Returns a record."""
    rec = {"status": None, "n_meshes": 0, "error": None}
    try:
        s.call("reset")
        r = s.call("exec_python", code=code, filename=filename, timeout=timeout)
        if not r["ok"]:
            rec["status"], rec["error"] = "ERR_EXEC", (r["traceback"] or "")[-2000:]
            return rec
        s.call("exec_python", code=DROP_CAMS_LIGHTS)
        rec["n_meshes"] = s.call("scene_summary")["n_meshes"]
        if not rec["n_meshes"]:
            rec["status"] = "ERR_NO_MESH"
            return rec
        nr = s.call("exec_python", code=NORMALIZE_CLAY)
        if not nr["ok"]:
            raise ToolError("normalize", {"type": "NormalizeError", "message": (nr["traceback"] or "")[-500:]})
        tmp = dest / "_tmp"
        res = s.call("render_views", out_dir=str(tmp), shading=shading, views="turntable4",
                     framing="centered", resolution=resolution, samples=samples, timeout=timeout)
        for p in res["paths"]:
            shutil.move(p, dest / VIEW_NAMES[Path(p).stem.split("_")[-1]])
        shutil.rmtree(tmp, ignore_errors=True)
        rec["status"] = "OK"
    except (ToolError, SessionCrashed) as e:
        rec["status"], rec["error"] = "ERR_RENDER", str(e)[-2000:]
    return rec


def render_one_cached(s, script, inst, dest, shading, resolution, samples, timeout):
    """Non-default shading: render via the content-hash cache, then copy Image_*.png into dest.
    Exec/no-mesh failures are cached too (deterministic); render/crash errors are not."""
    log = dest / "render_log.json"
    if log.exists():
        return json.loads(log.read_text())["status"]
    dest.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    code = script.read_text()
    key = cache_key(code, shading, resolution, samples)
    cdir = CACHE_ROOT / CACHE_VERSION / key
    meta = cdir / "meta.json"
    hit = meta.exists()
    src = cdir
    if hit:
        crec = json.loads(meta.read_text())
    else:
        work = CACHE_ROOT / CACHE_VERSION / f"_tmp_{key}_{os.getpid()}_{threading.get_ident()}"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        crec = _render_into(s, code, script.name, work, shading, resolution, samples, timeout)
        if crec["status"] in ("OK", "ERR_EXEC", "ERR_NO_MESH"):
            (work / "meta.json").write_text(json.dumps(crec, indent=2))
            try:
                work.rename(cdir)
            except OSError:   # another worker finished the same key first
                shutil.rmtree(work, ignore_errors=True)
        else:
            src = work
    if crec["status"] == "OK":
        for v in VIEW_NAMES.values():
            shutil.copy2(src / v, dest / v)
    if not hit and src != cdir:
        shutil.rmtree(src, ignore_errors=True)
    rec = {"script": str(script), "framing": "centered", "shading": shading, "resolution": resolution,
           "samples": samples, **crec, "cache_key": key, "cache_version": CACHE_VERSION, "cache_hit": hit,
           "latency_s": round(time.time() - t0, 2)}
    log.write_text(json.dumps(rec, indent=2))
    return rec["status"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, help="dir of <inst>/<inst>.py + renders/render_log.json (outputs)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--shading", default="cycles_default", choices=["cycles_default", "clay"],
                    help="cycles_default = upstream rig (unchanged, uncached); clay = Workbench uniform gray, cached")
    ap.add_argument("--ground-truth", action="store_true",
                    help="render the benchmark GT scripts into <out>/<inst>/images/ (image_similarity --data-root)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--resolution", type=int, default=512)
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--instances", nargs="*")
    ap.add_argument("--cache-root", type=Path, default=None, help=f"default {CACHE_ROOT} (non-default shadings only)")
    a = ap.parse_args()
    if a.cache_root:
        globals()["CACHE_ROOT"] = a.cache_root.resolve()
    if a.ground_truth and a.shading == "cycles_default":
        ap.error("--ground-truth needs a non-default --shading (full-material GT images are external/3dcodebench/data)")
    if not a.ground_truth and a.results is None:
        ap.error("--results is required unless --ground-truth")
    a.out.mkdir(parents=True, exist_ok=True)
    if a.ground_truth:
        (a.out / "_render_args.json").write_text(json.dumps(
            {"argv": sys.argv, "shading": a.shading, "resolution": a.resolution, "samples": a.samples,
             "cache_version": CACHE_VERSION, "gt_root": str(GT_ROOT), "time_utc": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())},
            indent=2))
        todo = [d for d in sorted(GT_ROOT.iterdir()) if d.is_dir() and (d / f"{d.name}.py").exists()
                and (not a.instances or d.name in a.instances)]
    else:
        todo = [d for d in sorted(a.results.iterdir()) if d.is_dir() and not d.name.startswith("_") and executed(d)
                and (not a.instances or d.name in a.instances)]

    def do(s, d):
        if a.shading == "cycles_default":
            return render_one(s, d, a.out, a.resolution, a.samples, a.timeout)
        dest = a.out / d.name / ("images" if a.ground_truth else "renders")
        return render_one_cached(s, d / f"{d.name}.py", d.name, dest, a.shading, a.resolution, a.samples, a.timeout)
    q = queue.Queue()
    for d in todo:
        q.put(d)
    results = {}

    def worker(k):
        s = BlenderSession(log_path=str(a.out / f"_blender_{k}.log")).start()
        try:
            while True:
                try:
                    d = q.get_nowait()
                except queue.Empty:
                    return
                try:
                    results[d.name] = do(s, d)
                except Exception as e:  # noqa: BLE001  keep the pool alive
                    results[d.name] = f"ERR_HARNESS: {e}"
                    s.restart()
        finally:
            s.close()

    threads = [threading.Thread(target=worker, args=(k,)) for k in range(min(a.workers, len(todo)) or 1)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    bad = {k: v for k, v in results.items() if v != "OK"}
    print(f"centered renders ({a.shading}{', ground truth' if a.ground_truth else ''}): "
          f"{len(results) - len(bad)}/{len(todo)} OK -> {a.out}")
    for k, v in bad.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
