#!/usr/bin/env python3
"""Wireframe tiles for the gallery's topology panels (make_gallery.py writes the job list).

    python3 report/final/render_wire.py [--workers 3] [--jobs <jobs.json>]

Reads report/final/gallery/_wire/jobs.json ([{"script": <run>/snapshots/<stage>/<inst>/<inst>.py, "out": <png>}]),
executes each script in our Blender server (harness/blender_server, same scene reset as the eval renders), and
renders the clay shading with the `cage_wireframe` overlay: the pre-modifier mesh the script modeled, which is what
the quad-flow metric is about (mesh_flow.py measures the modeled mesh with Subdivision off). One view, azimuth 315
(= eval view Image_035), centered framing, 512 px. Writes only under report/final/gallery/_wire/ (never under runs/).
Existing outputs are kept, so reruns only render new jobs. Set BLENDER5_THREADS when running in parallel.
"""
import argparse
import json
import queue
import shutil
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
from render_centered import DROP_CAMS_LIGHTS, NORMALIZE_CLAY  # noqa: E402
from session import BlenderSession, SessionCrashed, ToolError  # noqa: E402

WIRE = ROOT / "report" / "final" / "gallery" / "_wire"


def render(s, script, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    s.call("reset")
    r = s.call("exec_python", code=script.read_text(), filename=script.name, timeout=600)
    if not r["ok"]:
        return "ERR_EXEC"
    s.call("exec_python", code=DROP_CAMS_LIGHTS)
    if not s.call("scene_summary")["n_meshes"]:
        return "ERR_NO_MESH"
    s.call("exec_python", code=NORMALIZE_CLAY)
    tmp = out.parent / f"_tmp_{out.stem}"
    res = s.call("render_views", out_dir=str(tmp), shading="clay", views="turntable4", overlays=["cage_wireframe"],
                 framing="centered", resolution=512, samples=16, timeout=600)
    src = [p for p in res["paths"] if p.endswith("az315.png")]
    if not src:
        return "ERR_NO_VIEW"
    shutil.move(src[0], out)
    shutil.rmtree(tmp, ignore_errors=True)
    return "OK"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--jobs", default=str(WIRE / "jobs.json"), help="job list (default: the one make_gallery.py writes)")
    a = ap.parse_args()
    jobs = [j for j in json.loads(Path(a.jobs).read_text()) if not Path(j["out"]).exists()]
    print(f"{len(jobs)} wireframe tiles to render")
    q = queue.Queue()
    for j in jobs:
        q.put(j)
    log = {}

    def worker(k):
        s = BlenderSession(log_path=str(WIRE / f"_blender_{k}.log")).start()
        try:
            while True:
                try:
                    j = q.get_nowait()
                except queue.Empty:
                    return
                try:
                    st = render(s, ROOT / j["script"], Path(j["out"]))
                except (ToolError, SessionCrashed) as e:
                    st = f"ERR_RENDER {str(e)[:200]}"
                    if isinstance(e, SessionCrashed):
                        s.restart()
                log[j["out"]] = st
                print(st, j["script"], flush=True)
        finally:
            s.close()

    ts = [threading.Thread(target=worker, args=(k,)) for k in range(min(a.workers, max(1, len(jobs))))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    prev = json.loads((WIRE / "render_log.json").read_text()) if (WIRE / "render_log.json").exists() else {}
    (WIRE / "render_log.json").write_text(json.dumps({**prev, **log}, indent=1))


if __name__ == "__main__":
    main()
