"""Quad-modeling metrics (valence, edge-loop flow) and Betti numbers for generated or ground-truth scripts.
No ground truth enters any of these except the explicit `betti_norm_l1` comparison done by score_extra.py.

All are computed in Blender on the *modeled mesh*: every object's evaluated mesh with Subdivision Surface
and Multires modifiers switched off, in world space. Other modifiers (mirror, array, solidify, boolean,
bevel, geometry nodes) count as modeling and stay on. Subdivision is switched off because it turns every
new vertex into valence 4 and smooths loops, which would hide the cage topology we want to measure. The raw
pre-modifier cage would miss mirror and array output.

Per connected component (vertex-connected, pooled over objects), then an area-weighted mean over
components, so 500 repeated leaves don't swamp one trunk:
  high_valence_frac      share of vertices with avoidable high valence: interior >= 6, boundary >= 5
                         (triangle fans, UV-sphere poles, cylinder caps). Headline valence metric.
  irregular_vertex_frac  share of vertices whose valence isn't regular (interior 4, boundary 2 or 3).
                         Context only: some poles are unavoidable (a cube has 8).
  loop_bad_term_per100   edge loops ending at a "bad" vertex (valence >= 6, next to a non-quad face, or
                         non-manifold) per 100 face edges. Headline flow metric. Loops that close, end on an
                         open boundary, or end at an all-quad valence-3/5 pole (normal redirections in
                         quad topology; every cube corner) don't count.
  loop_pole_term_per100  context: terminations at all-quad valence-3/5 poles
  closed_loop_edge_frac  share of face edges on loops that close on themselves
  clean_loop_edge_frac   share of face edges on loops with no bad termination
  loop_turn_deg          mean turning angle (degrees) between consecutive loop edges, measured in the
                         vertex tangent plane. Lower = smoother flow
Loop rule: entering a vertex along edge e, continue along the unique edge that shares no face with e, if
the vertex is interior, valence 4 and all-quad; along a boundary, a valence-3 all-quad boundary vertex
continues to the other boundary edge.

Betti numbers (Z2), on the welded mesh, as 3DHarnessBench describes
(supp. S2.3 and their metrics/shape_betti.py; verified 2026-12-09. They weld the exported GLB at trimesh's
default tolerance and drop failed instances from the median):
  b0 = connected components; b2 = closed face shells (faces joined across 2-face edges, with no boundary
  edge); b1 = b0 - chi + b2, chi = V - E + F. Exact for meshes where every edge has <= 2 faces.
  Non-manifold edges make b2 approximate, so those components are counted in `betti_nonmanifold_components`.

Usage (orchestrator, any Python 3):
    python3 harness/mesh_flow.py --results runs/<id>/snapshots/<stage> [--workers 6]
    python3 harness/mesh_flow.py --ground-truth --out runs/<UTC>_flow_gt
Results are cached by script hash in runs/_metric_cache/flow_v1/, so identical scripts across stages
and runs are measured once. Writes <results>/_metrics/flow.csv + flow.json.
Caveat: unseeded scripts are re-executed, so their geometry can differ slightly from the GLB that was scored.
"""

import sys

VERSION = "flow_v1"
HIGH_INT, HIGH_BND = 6, 5
EDGE_BUDGET = 1_500_000   # loop tracing in Python; components past this are skipped (flagged)


def _analyze(meshes):
    """Run inside Blender. meshes: list of mesh objects. Returns a dict of instance-level metrics."""
    import math

    import bmesh
    import bpy
    from mathutils import Vector

    toggled = []
    for o in meshes:
        for m in o.modifiers:
            if m.type in ("SUBSURF", "MULTIRES") and m.show_viewport:
                m.show_viewport = False
                toggled.append(m)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    bm = bmesh.new()
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()          # a temporary copy, safe to transform
        me.transform(o.matrix_world)
        bm.from_mesh(me)           # repeated from_mesh calls append (joins the objects)
        ev.to_mesh_clear()
    for m in toggled:
        m.show_viewport = True
    if not bm.verts:
        bm.free()
        return {"status": "NO_GEOMETRY"}

    out = {"modeled_verts": len(bm.verts), "modeled_edges": len(bm.edges), "modeled_faces": len(bm.faces)}
    lo = Vector([min(v.co[i] for v in bm.verts) for i in range(3)])
    hi = Vector([max(v.co[i] for v in bm.verts) for i in range(3)])
    diag = (hi - lo).length or 1.0

    # weld coincident vertices first: duplicated seam vertices (from_pydata, split faces) would otherwise read
    # as separate clean pieces. Open seams are measured separately by topology_metrics' boundary_frac.
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6 * diag)
    out["welded_verts"] = len(bm.verts)
    out.update(_betti(bm))

    # ---------------- valence + loops on the welded modeled mesh
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.verts.index_update()
    bm.edges.index_update()
    comps = _components(bm)

    def vinfo(v):
        deg = len(v.link_edges)
        nfs = [len(e.link_faces) for e in v.link_edges]
        nonman = any(n > 2 for n in nfs)
        bnd = any(n < 2 for n in nfs)
        allq = bool(v.link_faces) and all(len(f.verts) == 4 for f in v.link_faces)
        return deg, bnd, nonman, allq

    rows = []
    budget = EDGE_BUDGET
    skipped_area = 0.0
    total_area = 0.0
    for verts, edges, faces in comps:
        area = sum(f.calc_area() for f in faces)
        total_area += area
        fverts = [v for v in verts if v.link_faces]
        fedges = [e for e in edges if e.link_faces]
        if not fverts or not fedges or area <= 0:
            continue
        # valence
        hi_n = irr_n = 0
        info = {}
        for v in fverts:
            deg, bnd, nonman, allq = info.setdefault(v.index, vinfo(v))
            if bnd:
                hi_n += deg >= HIGH_BND
                irr_n += deg not in (2, 3) or nonman
            else:
                hi_n += deg >= HIGH_INT
                irr_n += deg != 4 or nonman
        row = {"area": area, "high_valence_frac": hi_n / len(fverts), "irregular_vertex_frac": irr_n / len(fverts)}
        # loops
        if len(fedges) <= budget:
            budget -= len(fedges)
            row.update(_loops(fedges, info, vinfo))
        else:
            skipped_area += area
        rows.append(row)
    bm.free()

    def wmean(k):
        rs = [r for r in rows if r.get(k) is not None]
        w = sum(r["area"] for r in rs)
        return sum(r[k] * r["area"] for r in rs) / w if w else None

    for k in ("high_valence_frac", "irregular_vertex_frac", "loop_bad_term_per100", "loop_pole_term_per100",
              "closed_loop_edge_frac", "clean_loop_edge_frac", "loop_turn_deg"):
        out[k] = wmean(k)
    out["n_components"] = len(comps)
    out["loops_skipped_area_frac"] = skipped_area / total_area if total_area else 0.0
    out["status"] = "OK"
    return out


def _components(bm):
    seen, comps = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        cv, ce, cf = [], set(), set()
        stack = [v]
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            cv.append(cur)
            for e in cur.link_edges:
                ce.add(e)
                nb = e.other_vert(cur)
                if nb.index not in seen:
                    seen.add(nb.index)
                    stack.append(nb)
            cf.update(cur.link_faces)
        comps.append((cv, ce, cf))
    return comps


def _betti(bm):
    bm.verts.index_update()
    bm.faces.index_update()
    b0 = b1 = b2 = nonman_comps = 0
    for verts, edges, faces in _components(bm):
        V, E, F = len(verts), len(edges), len(faces)
        chi = V - E + F
        nonman = any(len(e.link_faces) > 2 for e in edges)
        nonman_comps += nonman
        # closed shells: faces joined across 2-face edges; closed if no member edge has exactly 1 face
        shells, seen = 0, set()
        for f in faces:
            if f.index in seen:
                continue
            closed, stack = True, [f]
            seen.add(f.index)
            while stack:
                cur = stack.pop()
                for e in cur.edges:
                    lf = e.link_faces
                    if len(lf) == 1:
                        closed = False
                    elif len(lf) == 2:
                        for g in lf:
                            if g.index not in seen:
                                seen.add(g.index)
                                stack.append(g)
            shells += closed
        b0 += 1
        b2 += shells
        b1 += max(0, 1 - chi + shells)
    return {"betti0": b0, "betti1": b1, "betti2": b2, "betti_nonmanifold_components": nonman_comps}


def _loops(fedges, info, vinfo):
    import math

    def vi(v):
        r = info.get(v.index)
        if r is None:
            r = info[v.index] = vinfo(v)
        return r

    def step(e, v):
        """Continue the loop through v (an endpoint of e). Returns (next_edge, termination)."""
        deg, bnd, nonman, allq = vi(v)
        if nonman or not allq:
            return None, "bad"
        if bnd:
            if deg == 3 and len(e.link_faces) == 1:
                nxt = [x for x in v.link_edges if x is not e and len(x.link_faces) == 1]
                return (nxt[0], None) if len(nxt) == 1 else (None, "boundary")
            if deg in (2, 3):
                return None, "boundary"
            return None, ("bad" if deg >= HIGH_BND else "pole")
        if deg != 4:
            return None, ("pole" if deg in (3, 5) else "bad")
        fe = set(e.link_faces)
        nxt = [x for x in v.link_edges if x is not e and not (set(x.link_faces) & fe)]
        return (nxt[0], None) if len(nxt) == 1 else (None, "bad")

    def turn(a, v, b):
        n = v.normal
        d1, d2 = v.co - a.co, b.co - v.co
        p1, p2 = d1 - n * d1.dot(n), d2 - n * d2.dot(n)
        l1, l2 = p1.length, p2.length
        if l1 < 1e-12 or l2 < 1e-12:
            return None
        c = max(-1.0, min(1.0, p1.dot(p2) / (l1 * l2)))
        return math.degrees(math.acos(c))

    visited = set()
    bad = pole = closed_e = clean_e = 0
    angles = []
    for e0 in fedges:
        if e0.index in visited:
            continue
        loop = {e0.index}
        ends, closed = [], False
        for start_v in (e0.verts[1], e0.verts[0]):
            cur, v = e0, start_v
            while True:
                nxt, term = step(cur, v)
                if nxt is None:
                    ends.append(term)
                    break
                t = turn(cur.other_vert(v), v, nxt.other_vert(v))
                if t is not None:
                    angles.append(t)
                if nxt.index in loop:
                    closed = nxt is e0
                    break
                loop.add(nxt.index)
                v, cur = nxt.other_vert(v), nxt
            if closed:
                break
        visited |= loop
        n = len(loop)
        bad += ends.count("bad")
        pole += ends.count("pole")
        closed_e += n if closed else 0
        clean_e += n if "bad" not in ends else 0
    N = len(fedges)
    return {"loop_bad_term_per100": 100 * bad / N, "loop_pole_term_per100": 100 * pole / N,
            "closed_loop_edge_frac": closed_e / N, "clean_loop_edge_frac": clean_e / N,
            "loop_turn_deg": sum(angles) / len(angles) if angles else None}


# ---------------------------------------------------------------- Blender entry point
if "--blender-flow" in sys.argv:
    import json
    import runpy
    import traceback

    import bpy

    argv = sys.argv[sys.argv.index("--") + 1:]
    script, out = argv[argv.index("--script") + 1], argv[argv.index("--out") + 1]
    rec = {"version": VERSION}
    try:
        if "--fixture" not in argv:
            # same starting scene as upstream's _clear_scene / topology_metrics.py
            bpy.ops.wm.read_factory_settings(use_empty=False)
            bpy.ops.object.select_all(action="SELECT")
            bpy.ops.object.delete()
            for col in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras,
                        bpy.data.lights, bpy.data.materials, bpy.data.node_groups):
                for item in list(col):
                    col.remove(item)
        runpy.run_path(script, run_name="__main__")
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        rec.update(_analyze(meshes) if meshes else {"status": "ERR_NO_MESH"})
    except BaseException as e:  # noqa: BLE001
        rec["status"] = "ERR_EXEC"
        rec["error"] = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}"
    with open(out, "w") as f:
        json.dump(rec, f)
    sys.exit(0)

# ---------------------------------------------------------------- orchestrator
import argparse  # noqa: E402
import csv  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402
from pathlib import Path  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]
BLENDER = str(PROJECT / "harness" / "bin" / "blender5")
GT_ROOT = PROJECT / "external" / "3dcodebench" / "benchmark" / "categories"
CACHE = PROJECT / "runs" / "_metric_cache" / VERSION
FIELDS = ["instance", "status", "high_valence_frac", "irregular_vertex_frac", "loop_bad_term_per100",
          "loop_pole_term_per100", "closed_loop_edge_frac", "clean_loop_edge_frac", "loop_turn_deg",
          "betti0", "betti1", "betti2", "betti_nonmanifold_components", "n_components",
          "loops_skipped_area_frac", "modeled_verts", "modeled_edges", "modeled_faces", "script_sha"]


def measure(script, timeout, skip_status=None):
    code = script.read_bytes()
    sha = hashlib.sha256(code).hexdigest()
    cached = CACHE / f"{sha}.json"
    if cached.exists():
        return {**json.loads(cached.read_text()), "script_sha": sha}
    if skip_status:   # upstream renderer says it didn't run: don't re-execute (matches topology_metrics)
        return {"status": skip_status, "script_sha": sha}
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = CACHE / f"{sha}.tmp.json"
    cmd = [BLENDER, "--background", "--factory-startup", "--python", __file__, "--",
           "--blender-flow", "--script", str(script.resolve()), "--out", str(tmp)]
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=script.parent)
    except subprocess.TimeoutExpired:
        tmp.write_text(json.dumps({"version": VERSION, "status": "ERR_TIMEOUT"}))
    if not tmp.exists():
        tmp.write_text(json.dumps({"version": VERSION, "status": "ERR_CRASH"}))
    tmp.rename(cached)
    return {**json.loads(cached.read_text()), "script_sha": sha}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, help="dir of <inst>/<inst>.py")
    ap.add_argument("--ground-truth", action="store_true")
    ap.add_argument("--out", type=Path, help="output dir (with --ground-truth)")
    ap.add_argument("--instances", nargs="*")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()
    jobs = []
    if a.ground_truth:
        root = a.out
        for d in sorted(p for p in GT_ROOT.iterdir() if p.is_dir()):
            py = sorted(d.glob("*.py"))
            if py:
                jobs.append((f"{d.name}_seed0" if not d.name.endswith("_seed0") else d.name, py[0], None))
    else:
        root = a.results
        for d in sorted(p for p in a.results.iterdir() if p.is_dir() and not p.name.startswith("_")):
            s = d / f"{d.name}.py"
            if not s.exists():
                continue
            rl = d / "renders" / "render_log.json"
            st = json.loads(rl.read_text()).get("status") if rl.exists() else None
            jobs.append((d.name, s, st if st and st != "OK" else None))
    if a.instances:
        jobs = [j for j in jobs if j[0] in set(a.instances)]
    if not jobs:
        raise SystemExit("no matching instances")
    with ThreadPoolExecutor(a.workers) as ex:
        recs = list(ex.map(lambda j: measure(j[1], a.timeout, j[2]), jobs))
    rows = [{"instance": inst, **{k: rec.get(k) for k in FIELDS if k != "instance"}} for (inst, _, _), rec in zip(jobs, recs)]
    m = root / "_metrics"
    m.mkdir(parents=True, exist_ok=True)
    (m / "flow.json").write_text(json.dumps({"version": VERSION, "per_instance": rows}, indent=1))
    with open(m / "flow.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    ok = sum(r["status"] == "OK" for r in rows)
    print(f"{VERSION}: {ok}/{len(rows)} OK; wrote {m / 'flow.csv'}")


if __name__ == "__main__":
    main()
