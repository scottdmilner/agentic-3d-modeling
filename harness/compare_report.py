"""Per-instance reference-vs-generated comparison images + one static HTML report per run.

    external/3dcodebench/.venv/bin/python harness/compare_report.py runs/<id> [--instances A B] [--stages single vf2]
    external/3dcodebench/.venv/bin/python harness/compare_report.py runs/<id> --check-chamfer   # no Blender, no writes
    external/3dcodebench/.venv/bin/python harness/compare_report.py runs/<id> --html-only        # rebuild report from existing images

Needs trimesh/scipy/PIL (the 3DCodeBench runner venv). Blender is only ever launched through
harness/session.py -> harness/bin/blender5. No API calls. Writes only into runs/<id>/compare/.

Per instance (compare/<inst>/...):
  ref/sheet_clay.png, <stage>/sheet_clay.png   reference and stage GLB, imported into a reset scene and rendered
                                               by the server's render_views (clay, turntable4+ortho3, centered)
  <stage>/overlay.png                          both meshes in Chamfer's frame (unit sphere, best-of-4 yaw):
                                               reference = orange, generated = blue, x-ray
  <stage>/heat.png                             generated mesh coloured by per-vertex distance to the reference surface
  <stage>/meta.json                            our Chamfer vs scores/per_instance.csv, yaw, heatmap scale, errors

Chamfer reproduction uses external/3dcodebench/metrics/shape_chamfer.py's own functions (loader, sampler,
normalisation, 4-yaw CD). Its CD uses one shared RNG stream across the whole run, so the exact sample set
cannot be replayed; we draw 3 seeds and require the CSV value to sit near them (see --tol). The overlay
and heatmap are only rendered when that check passes, because otherwise the picture is not the thing that was scored.

Note on frames: GLBs are Y-up and upstream's "yaw" rotates about the file's Z axis, i.e. a roll about the
horizontal depth axis of the Y-up model, not a turntable yaw. We replicate that for the metric and for the overlay
(the display is rotated Y-up -> Z-up only for viewing, which does not change distances).
"""

import argparse
import csv
import html
import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(PROJECT / "external" / "3dcodebench" / "metrics"))

import trimesh  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402
import shape_chamfer as sc  # noqa: E402  (upstream metric, imported read-only)

REF_ROOT = PROJECT / "external" / "3dcodebench" / "data"
N_POINTS = 8192
SEEDS = (0, 1, 2)
DENSE_REF_PTS = 100_000
RES = 384
VIEWS = "turntable4+ortho3"
SHADING = "clay"
REF_RGB = (0.95, 0.55, 0.12)
GEN_RGB = (0.15, 0.40, 0.95)
HEAT_STOPS = [(0.0, (0.05, 0.10, 0.45)), (0.25, (0.0, 0.55, 0.75)), (0.5, (0.2, 0.75, 0.3)),
              (0.75, (0.98, 0.85, 0.1)), (1.0, (0.85, 0.1, 0.1))]
METRIC_COLS = ["cd_yawmin", "siglip2", "siglip2_centered", "dinov3", "dinov3_centered", "n_parts",
               "penetrating_part_frac", "buried_area_frac", "floating_parts", "n_islands", "eff_parts",
               "cage_quad_ratio"]


# ------------------------------------------------------------------ geometry / chamfer (orchestrator side)

def load_vf(path):
    m = trimesh.load(str(path), force="mesh")
    if m is None or m.is_empty or m.faces is None or len(m.faces) == 0:
        return None
    return np.asarray(m.vertices, dtype=np.float64), np.asarray(m.faces, dtype=np.int64), m


def frame_of(pts):
    """(centre, radius) exactly as shape_chamfer.normalize_unit_sphere."""
    c = pts.mean(0, keepdims=True)
    r = np.linalg.norm(pts - c, axis=1).max()
    return c, (r if r >= 1e-9 else 1.0)


def chamfer_geometry(ref_glb, gen_glb):
    """Chamfer reproduction + the aligned meshes. Returns dict or {'error': ...}."""
    ref, gen = load_vf(ref_glb), load_vf(gen_glb)
    if ref is None or gen is None:
        return {"error": "reference mesh unreadable" if ref is None else "generated mesh unreadable/empty"}
    cds, first = [], None
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        rp = sc.load_mesh_points(ref_glb, N_POINTS, rng)
        gp = sc.load_mesh_points(gen_glb, N_POINTS, rng)
        if rp is None or gp is None:
            return {"error": "point sampling failed"}
        rc, rr = frame_of(rp)
        gc, gr = frame_of(gp)
        _, cd_min, yaw, per_yaw = sc.chamfer_with_yaw(sc.normalize_unit_sphere(rp), sc.normalize_unit_sphere(gp))
        cds.append(cd_min)
        if first is None:
            first = (rc, rr, gc, gr, yaw, per_yaw)
    rc, rr, gc, gr, yaw, per_yaw = first
    Vr = (ref[0] - rc) / rr
    Vg = sc.yaw_rotated((gen[0] - gc) / gr, yaw)
    dense, _ = trimesh.sample.sample_surface(ref[2], DENSE_REF_PTS, seed=0)
    dense = (np.asarray(dense) - rc) / rr
    d, _ = cKDTree(dense).query(Vg, k=1)
    return {"cds": cds, "cd_ours": float(np.mean(cds)), "yaw": yaw, "per_yaw": per_yaw,
            "Vr": Vr, "Fr": ref[1], "Vg": Vg, "Fg": gen[1], "vdist": d}


def heat_rgba(d, vmax):
    t = np.clip(d / vmax, 0, 1)
    xs = [s[0] for s in HEAT_STOPS]
    rgb = np.stack([np.interp(t, xs, [s[1][k] for s in HEAT_STOPS]) for k in range(3)], axis=1)
    return np.concatenate([rgb, np.ones((len(d), 1))], axis=1)


def yup_to_zup(V):
    """Display only: glTF Y-up -> Blender Z-up (x, y, z) -> (x, -z, y). Rigid, distances unchanged."""
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], axis=1)


# ------------------------------------------------------------------ Blender side (code run via exec_python)

OVERLAY_CODE = r'''
import bpy, json, os, numpy as np
from tools import render as R
A = json.loads(ARGS_JSON)
D = np.load(A["npz"])
bpy.ops.wm.read_factory_settings(use_empty=True)

def build(name, V, F, rgb, vcol=None):
    me = bpy.data.meshes.new(name)
    V = np.ascontiguousarray(V, dtype=np.float32); F = np.ascontiguousarray(F, dtype=np.int32)
    try:
        me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel())
        me.loops.add(len(F) * 3); me.polygons.add(len(F))
        me.loops.foreach_set("vertex_index", F.ravel())
        me.polygons.foreach_set("loop_start", np.arange(0, len(F) * 3, 3, dtype=np.int32))
        me.update(calc_edges=True)
        assert len(me.polygons) == len(F) and me.polygons[0].loop_total == 3
    except Exception:
        me = bpy.data.meshes.new(name + "_fb")
        me.from_pydata(V.tolist(), [], F.tolist()); me.update()
    if vcol is not None:
        ca = me.color_attributes.new("heat", "FLOAT_COLOR", "POINT")
        ca.data.foreach_set("color", np.ascontiguousarray(vcol, dtype=np.float32).ravel())
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = list(me.color_attributes).index(ca)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.color = (*rgb, 1.0)
    return o

kind = A["kind"]
objs = []
if kind == "overlay":
    objs.append(build("ref", D["Vr"], D["Fr"], A["ref_rgb"]))
    objs.append(build("gen", D["Vg"], D["Fg"], A["gen_rgb"]))
else:
    objs.append(build("gen", D["Vg"], D["Fg"], (0.8, 0.8, 0.8), vcol=D["heat"]))

sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.film_transparent = False
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.resolution_x = sc.render.resolution_y = A["res"]
sc.render.resolution_percentage = 100
sh = sc.display.shading
sh.show_cavity = False
sh.show_object_outline = False
if kind == "overlay":
    sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_xray = True; sh.xray_alpha = 0.55
else:
    sh.light = "FLAT"; sh.color_type = "VERTEX"; sh.show_xray = False

lo, hi = R._bounds(objs)
cams, extent = R._camera_views(A["views"], lo, hi)
cam = R._add_obj("fb_cam", R._tag(bpy.data.cameras.new("fb_cam")))
cam.data.lens = 50
sc.camera = cam
os.makedirs(A["out_dir"], exist_ok=True)
paths, labels = [], []
for name, loc, target, oscale in cams:
    R._aim(cam, loc, target, oscale, extent)
    sc.render.filepath = os.path.join(A["out_dir"], f"{kind}_{name}.png")
    bpy.ops.render.render(write_still=True)
    paths.append(sc.render.filepath); labels.append(f"{kind} {name}")
R._contact_sheet(paths, labels, A["sheet"], cols=4)
print("OVERLAY_DONE " + A["sheet"])
bpy.ops.wm.read_factory_settings(use_empty=True)
'''

IMPORT_CODE = r'''
import bpy, json
A = json.loads(ARGS_JSON)
bpy.ops.import_scene.gltf(filepath=A["glb"])
print("IMPORTED", sum(1 for o in bpy.context.scene.objects if o.type == "MESH"))
'''


class Renderer:
    """Lazy BlenderSession wrapper; every failure is recorded, never raised, so one bad GLB can't stop the run."""

    def __init__(self, log_path):
        from session import BlenderSession
        self.s = BlenderSession(log_path=str(log_path), default_timeout=300.0)
        self.started = False

    def _ensure(self):
        if not self.started:
            self.s.start()
            self.started = True

    def _exec(self, code, **args):
        r = self.s.call("exec_python", code=f"ARGS_JSON = {json.dumps(json.dumps(args))}\n" + code)
        if not r["ok"]:
            raise RuntimeError((r["traceback"] or "exec failed").strip().splitlines()[-1])
        return r

    def render_glb(self, glb, out_dir):
        """Import GLB into a reset scene, render_views(clay, turntable4+ortho3, centered). Returns sheet path or raises."""
        self._ensure()
        self.s.call("reset")
        r = self._exec(IMPORT_CODE, glb=str(glb))
        if "IMPORTED 0" in r["stdout"]:
            raise RuntimeError("GLB imported no mesh objects")
        res = self.s.call("render_views", out_dir=str(out_dir), shading=SHADING, views=VIEWS, framing="centered",
                          layout="contact_sheet", resolution=RES, samples=1)
        return res["contact_sheet"]

    def overlay(self, kind, npz, out_dir, sheet):
        self._ensure()
        self._exec(OVERLAY_CODE, kind=kind, npz=str(npz), out_dir=str(out_dir), sheet=str(sheet), res=RES,
                   views=VIEWS, ref_rgb=REF_RGB, gen_rgb=GEN_RGB)

    def close(self):
        if self.started:
            self.s.close()


# ------------------------------------------------------------------ run scanning

def fnum(x):
    try:
        return float(x) if x not in ("", None) else None
    except ValueError:
        return None


def read_rows(run):
    with open(run / "scores" / "per_instance.csv") as fh:
        return list(csv.DictReader(fh))


def error_tail(run, stage, inst, n=700):
    snap = run / "snapshots" / stage / inst
    parts = []
    for rel in ("renders/render_log.json", "glb/export_log.json"):
        p = snap / rel
        if p.exists():
            try:
                j = json.loads(p.read_text())
            except json.JSONDecodeError:
                continue
            if j.get("error"):
                parts.append(f"[{rel} status={j.get('status')}]\n{str(j['error'])[-n:]}")
    return "\n\n".join(parts) or "(no error recorded in renders/render_log.json)"


def find_legend(run, stage, inst):
    hits = sorted((run / "snapshots" / stage / inst).rglob("part_legend.json"))
    return hits[0] if hits else None


# ------------------------------------------------------------------ pipeline

def process(run, rows, instances, stages, args):
    out = run / "compare"
    if not args.check_chamfer:
        out.mkdir(exist_ok=True)
    by = {(r["stage"], r["instance"]): r for r in rows}
    rend = None if args.check_chamfer else Renderer(out / "_blender.log")
    tmp = Path(tempfile.mkdtemp(prefix="cmp_"))
    summary = []
    try:
        for inst in instances:
            ref_glb = REF_ROOT / inst / "glb" / f"{inst}.glb"
            idir = out / inst
            t0 = time.time()
            if rend and ref_glb.exists() and (args.force or not (idir / "ref" / "sheet_clay.png").exists()):
                try:
                    rend.render_glb(ref_glb, idir / "ref")
                except Exception as e:
                    (idir / "ref").mkdir(parents=True, exist_ok=True)
                    (idir / "ref" / "error.txt").write_text(str(e))
                    print(f"  ! ref render failed {inst}: {e}")
            for stage in stages:
                row = by.get((stage, inst))
                gen_glb = run / "snapshots" / stage / inst / "glb" / f"{inst}.glb"
                if row is None or not gen_glb.exists():
                    continue
                sdir = idir / stage
                meta = {"instance": inst, "stage": stage}
                g = chamfer_geometry(ref_glb, gen_glb)
                csv_cd = fnum(row.get("cd_yawmin"))
                meta["cd_csv"] = csv_cd
                if "error" in g:
                    meta["error"] = g["error"]
                else:
                    meta.update(cd_ours=g["cd_ours"], cd_seeds=g["cds"], yaw=g["yaw"], per_yaw=g["per_yaw"])
                    rel = abs(g["cd_ours"] - csv_cd) / csv_cd if csv_cd else None
                    lo, hi = min(g["cds"]), max(g["cds"])
                    meta["rel_diff"] = rel
                    meta["chamfer_match"] = bool(csv_cd is not None and (lo * (1 - args.tol) <= csv_cd <= hi * (1 + args.tol)))
                    print(f"{stage:7s} {inst:26s} csv={csv_cd:.5f} ours={g['cd_ours']:.5f} "
                          f"[{lo:.5f},{hi:.5f}] yaw={g['yaw']:3d} {'MATCH' if meta['chamfer_match'] else 'MISMATCH'}")
                if rend:
                    sdir.mkdir(parents=True, exist_ok=True)
                    if args.force or not (sdir / "sheet_clay.png").exists():
                        try:
                            rend.render_glb(gen_glb, sdir)
                        except Exception as e:
                            meta["render_error"] = str(e)
                            print(f"  ! render failed {stage}/{inst}: {e}")
                    if "error" not in g and (meta["chamfer_match"] or args.force_overlay):
                        vmax = float(max(np.percentile(g["vdist"], 95), 1e-6))
                        meta["heat_vmax"] = vmax
                        meta["heat_max"] = float(g["vdist"].max())
                        npz = tmp / f"{stage}_{inst}.npz"
                        np.savez(npz, Vr=yup_to_zup(g["Vr"]), Fr=g["Fr"], Vg=yup_to_zup(g["Vg"]), Fg=g["Fg"],
                                 heat=heat_rgba(g["vdist"], vmax))
                        for kind, name in (("overlay", "overlay.png"), ("heat", "heat.png")):
                            if args.force or not (sdir / name).exists():
                                try:
                                    rend.overlay(kind, npz, sdir / "_views", sdir / name)
                                except Exception as e:
                                    meta[f"{kind}_error"] = str(e)
                                    print(f"  ! {kind} failed {stage}/{inst}: {e}")
                        npz.unlink(missing_ok=True)
                    (sdir / "meta.json").write_text(json.dumps(meta, indent=1))
                summary.append(meta)
            if rend:
                print(f"[{inst}] {time.time() - t0:.1f}s")
    finally:
        if rend:
            rend.close()
        shutil.rmtree(tmp, ignore_errors=True)
    return summary


# ------------------------------------------------------------------ HTML

CSS = """
body{font:13px/1.35 -apple-system,Helvetica,Arial,sans-serif;margin:16px;background:#fafafa;color:#222}
h1{font-size:20px} h2{font-size:16px;margin:0 0 6px} table{border-collapse:collapse}
td,th{border:1px solid #ccc;padding:2px 6px;text-align:right;font-variant-numeric:tabular-nums} th{background:#eee}
td.l,th.l{text-align:left}
.inst{background:#fff;border:1px solid #bbb;margin:18px 0;padding:10px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:8px}
.cell img{width:100%;border:1px solid #ccc;display:block}
.cap{font-size:11px;color:#555;margin:2px 0 4px}
.err{background:#fff0f0;border:1px solid #d99;padding:6px;white-space:pre-wrap;font:11px monospace;overflow:auto;max-height:200px}
.bad{color:#b00;font-weight:600} .ok{color:#070} .na{color:#999}
.bar{display:inline-block;width:160px;height:10px;vertical-align:middle;border:1px solid #888}
"""


def f4(x):
    return "<span class=na>-</span>" if x is None else f"{x:.4g}"


def img(rel, cap):
    return (f"<div class=cell><div class=cap>{html.escape(cap)}</div>"
            f"<a href='{rel}'><img loading=lazy src='{rel}'></a></div>")


def build_html(run, rows, instances, stages):
    out = run / "compare"
    by = {(r["stage"], r["instance"]): r for r in rows}
    gradient = ",".join(f"rgb({int(c[0]*255)},{int(c[1]*255)},{int(c[2]*255)}) {int(t*100)}%" for t, c in HEAT_STOPS)
    h = [f"<!doctype html><meta charset=utf-8><title>{html.escape(run.name)} comparison</title><style>{CSS}</style>",
         f"<h1>{html.escape(run.name)}: reference vs generated</h1>",
         f"<p>Clay renders: render_views({SHADING}, {VIEWS}, centered), {RES}px, identical rig for reference and every stage. "
         f"Overlay: reference <b style='color:rgb({','.join(str(int(c*255)) for c in REF_RGB)})'>orange</b>, generated "
         f"<b style='color:rgb({','.join(str(int(c*255)) for c in GEN_RGB)})'>blue</b>, in Chamfer's frame "
         f"(unit-sphere normalisation, best of 4 yaws). Heatmap: per-<i>vertex</i> distance from the generated mesh to the reference "
         f"surface (unit-sphere units), so very coarse meshes interpolate across large faces. "
         f"Overlay/heatmap are rendered only when our Chamfer agrees with scores/per_instance.csv.</p>"]
    # overview
    h.append("<table><tr><th class=l>stage<th>instances<th>executed<th>mean CD (executed, csv)")
    for st in stages:
        rs = [by[(st, i)] for i in instances if (st, i) in by]
        ex = [r for r in rs if r["exec_ok"] == "True"]
        cds = [fnum(r["cd_yawmin"]) for r in ex if fnum(r["cd_yawmin"]) is not None]
        h.append(f"<tr><td class=l>{st}<td>{len(rs)}<td>{len(ex)}<td>{f4(sum(cds)/len(cds) if cds else None)}")
    h.append("</table>")
    for inst in instances:
        idir = out / inst
        h.append(f"<div class=inst id='{inst}'><h2>{html.escape(inst)}</h2>")
        # metrics
        h.append("<table><tr><th class=l>stage<th>exec<th>CD (csv)<th>CD (ours, 3 seeds)<th>yaw")
        h.extend(f"<th>{c}" for c in METRIC_COLS[1:])
        h.append("<th class=l>part_legend")
        for st in stages:
            r = by.get((st, inst))
            if r is None:
                h.append(f"<tr><td class=l>{st}<td colspan={5 + len(METRIC_COLS)} class='l na'>not run for this instance")
                continue
            mp = idir / st / "meta.json"
            m = json.loads(mp.read_text()) if mp.exists() else {}
            ex = r["exec_ok"] == "True"
            chk = ""
            if "cd_ours" in m:
                chk = (f"<span class={'ok' if m.get('chamfer_match') else 'bad'}>{m['cd_ours']:.4g}"
                       f" ({min(m['cd_seeds']):.4g}..{max(m['cd_seeds']):.4g})</span>")
            leg = find_legend(run, st, inst)
            link = f"<a href='../{leg.relative_to(run).as_posix()}'>part_legend.json</a>" if leg else "<span class=na>-</span>"
            h.append(f"<tr><td class=l>{st}<td class={'ok' if ex else 'bad'}>{'ok' if ex else 'FAIL'}"
                     f"<td>{f4(fnum(r['cd_yawmin']))}<td>{chk or '<span class=na>-</span>'}<td>{m.get('yaw', '-')}"
                     + "".join(f"<td>{f4(fnum(r.get(c)))}" for c in METRIC_COLS[1:]) + f"<td class=l>{link}")
        h.append("</table>")
        # images: reference | stage | stage
        cells = []
        refsheet = idir / "ref" / "sheet_clay.png"
        cells.append(img(f"{inst}/ref/sheet_clay.png", "reference") if refsheet.exists()
                     else "<div class='cell err'>reference render missing</div>")
        for st in stages:
            r = by.get((st, inst))
            sheet = idir / st / "sheet_clay.png"
            if r is None:
                cells.append(f"<div class='cell na'>{st}: not run</div>")
            elif sheet.exists():
                cells.append(img(f"{inst}/{st}/sheet_clay.png", st))
            else:
                cells.append(f"<div class=cell><div class=cap>{st}: FAILED EXECUTION</div>"
                             f"<div class=err>{html.escape(error_tail(run, st, inst))}</div></div>")
        h.append(f"<div class=grid>{''.join(cells)}</div>")
        # overlay / heat row
        ocells = []
        for st in stages:
            mp = idir / st / "meta.json"
            m = json.loads(mp.read_text()) if mp.exists() else {}
            if (idir / st / "overlay.png").exists():
                ocells.append(img(f"{inst}/{st}/overlay.png", f"{st}: overlay (yaw {m.get('yaw')})"))
                cap = (f"{st}: distance heatmap, 0 = dark blue .. {m.get('heat_vmax', 0):.3g} (p95) = red; max {m.get('heat_max', 0):.3g} "
                       f"<span class=bar style='background:linear-gradient(90deg,{gradient})'></span>")
                ocells.append(img(f"{inst}/{st}/heat.png", "").replace("<div class=cap></div>", f"<div class=cap>{cap}</div>"))
            elif m.get("chamfer_match") is False:
                ocells.append(f"<div class='cell bad'>{st}: our Chamfer {m['cd_ours']:.4g} does not match csv "
                              f"{m['cd_csv']:.4g}; overlay withheld</div>")
        if ocells:
            h.append(f"<div class=grid style='grid-template-columns:repeat({min(len(ocells), 4)},1fr)'>{''.join(ocells)}</div>")
        h.append("</div>")
    (out / "report.html").write_text("\n".join(h))
    return out / "report.html"


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", type=Path)
    ap.add_argument("--instances", nargs="*")
    ap.add_argument("--stages", nargs="*")
    ap.add_argument("--tol", type=float, default=0.15, help="slack beyond the 3-seed CD range before MISMATCH")
    ap.add_argument("--force", action="store_true", help="re-render existing images")
    ap.add_argument("--force-overlay", action="store_true", help="render overlay/heat even if Chamfer mismatches")
    ap.add_argument("--check-chamfer", action="store_true", help="only compare our Chamfer to the CSV; no Blender, no writes")
    ap.add_argument("--html-only", action="store_true")
    args = ap.parse_args()
    run = args.run.resolve()
    rows = read_rows(run)
    instances = list(dict.fromkeys(r["instance"] for r in rows))
    stages = list(dict.fromkeys(r["stage"] for r in rows))
    if args.instances:
        instances = [i for i in instances if i in args.instances]
    if args.stages:
        stages = [s for s in stages if s in args.stages]
    if not args.html_only:
        process(run, rows, instances, stages, args)
    if not args.check_chamfer:
        print("wrote", build_html(run, rows, instances, stages))


if __name__ == "__main__":
    main()
