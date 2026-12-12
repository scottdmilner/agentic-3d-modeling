"""Topology / modeling-style metrics for generated (or ground-truth) Blender scripts.

The GLB can't be used for this: glTF stores triangles only, so quad ratio would always be 0.
Instead each script runs in Blender exactly the way upstream's exporter runs it
(runpy, __main__, cameras and lights dropped), and the *evaluated* meshes (modifiers
and geometry nodes applied) are measured.

Per instance (summed over mesh objects unless stated otherwise):
  cage_* : the pre-modifier mesh (what the script modeled). Prefer these for quad ratio:
           Subdivision Surface makes the evaluated mesh ~100% quads regardless of the cage.
  faces, quad_ratio / tri_ratio / ngon_ratio (face-weighted)
  n_mesh_objects, loose_parts         -> many parts = "stacked primitives"
  non_manifold_frac, boundary_frac    -> fraction of edges (lower = closer to watertight)
  watertight_parts_frac               -> share of loose parts with no boundary edges
  part structure (harness/part_analysis.py): penetrating/buried/floating parts, islands,
           effective part count, part types -> the stacked-primitives signal
  static code features: primitive_*_add calls, bmesh usage, modifiers added, geometry nodes

    # generated outputs: dirs containing <inst>/<inst>.py
    python harness/topology_metrics.py --results runs/<replay>/text_to_3D
    # ground truth eval factories
    python harness/topology_metrics.py --ground-truth --out runs/<UTC>_topology_gt

Writes <results>/_metrics/topology.json + topology.csv.
"""

import sys

# ---------------------------------------------------------------- Blender side
if "--blender-topology" in sys.argv:
    import json
    import runpy
    import traceback

    import bmesh
    import bpy

    argv = sys.argv[sys.argv.index("--") + 1:]
    script, out = argv[argv.index("--script") + 1], argv[argv.index("--out") + 1]
    rec = {"status": None, "error": None, "objects": []}
    try:
        # same starting scene as upstream's _clear_scene (World + Collection survive)
        bpy.ops.wm.read_factory_settings(use_empty=False)
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete()
        for col in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras,
                    bpy.data.lights, bpy.data.materials, bpy.data.node_groups):
            for item in list(col):
                col.remove(item)
        runpy.run_path(script, run_name="__main__")
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        dg = bpy.context.evaluated_depsgraph_get()
        for o in meshes:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            bm = bmesh.new()
            bm.from_mesh(me)
            ev.to_mesh_clear()
            sides = [len(f.verts) for f in bm.faces]
            # connected components, tracking whether each has boundary edges
            bm.verts.index_update()
            seen, parts, closed = set(), 0, 0
            for v in bm.verts:
                if v.index in seen:
                    continue
                parts += 1
                has_boundary, stack = False, [v]
                seen.add(v.index)
                while stack:
                    cur = stack.pop()
                    for e in cur.link_edges:
                        if e.is_boundary or not e.is_manifold:
                            has_boundary = True
                        nb = e.other_vert(cur)
                        if nb.index not in seen:
                            seen.add(nb.index)
                            stack.append(nb)
                closed += not has_boundary
            rec["objects"].append({
                "name": o.name, "verts": len(bm.verts), "edges": len(bm.edges), "faces": len(sides),
                "tris": sum(s == 3 for s in sides), "quads": sum(s == 4 for s in sides),
                "ngons": sum(s > 4 for s in sides),
                "non_manifold_edges": sum(not e.is_manifold for e in bm.edges),
                "boundary_edges": sum(e.is_boundary for e in bm.edges),
                "loose_parts": parts, "closed_parts": closed,
                "modifiers": [m.type for m in o.modifiers],
                # pre-modifier cage = what the script actually modeled (subsurf makes the
                # evaluated mesh all-quad regardless of the cage)
                "cage_faces": len(o.data.polygons),
                "cage_tris": sum(len(f.vertices) == 3 for f in o.data.polygons),
                "cage_quads": sum(len(f.vertices) == 4 for f in o.data.polygons),
                "cage_ngons": sum(len(f.vertices) > 4 for f in o.data.polygons),
                "subsurf_levels": max([m.levels for m in o.modifiers if m.type == "SUBSURF"] or [0]),
            })
            bm.free()
        rec["status"] = "OK" if meshes else "ERR_NO_MESH"
        if meshes:
            try:
                import os
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                from part_analysis import analyze_parts
                rec["parts"] = analyze_parts(meshes)
            except Exception as e:  # noqa: BLE001  keep topology even if part analysis fails
                rec["parts_error"] = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}"
    except BaseException as e:  # noqa: BLE001  (SystemExit from user scripts too)
        rec["status"] = "ERR_EXEC"
        rec["error"] = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-2000:]}"
    with open(out, "w") as f:
        json.dump(rec, f)
    sys.exit(0)

# ---------------------------------------------------------------- orchestrator
import argparse  # noqa: E402
import csv  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import statistics as st  # noqa: E402
import subprocess  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402
from pathlib import Path  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]
BLENDER = str(PROJECT / "harness" / "bin" / "blender5")
GT_ROOT = PROJECT / "external" / "3dcodebench" / "benchmark" / "categories"

CODE_FEATURES = {
    "primitive_add_calls": r"primitive_\w+_add\s*\(",
    "bmesh_ops_calls": r"bmesh\.ops\.\w+",
    "modifier_new_calls": r"modifiers\.new\s*\(",
    "geometry_nodes": r"GeometryNodeTree|GeometryNode\w+",
    "from_pydata_calls": r"from_pydata\s*\(",
    "subsurf": r"SUBSURF|subdivision_set|subdivide",
    "extrude_calls": r"extrude",
}


PART_FIELDS = ["n_parts", "eff_parts", "largest_part_share", "n_part_types", "penetrating_part_frac",
               "penetrating_area_frac", "buried_area_frac", "intersecting_part_frac", "floating_parts",
               "floating_area_frac", "n_islands", "largest_island_share", "self_intersect_face_frac",
               "truncated", "analyzed_area_share"]


def code_features(code):
    return {k: len(re.findall(p, code)) for k, p in CODE_FEATURES.items()}


def measure(script, out_json, timeout):
    if out_json.exists():
        return json.loads(out_json.read_text())
    # Skip scripts upstream's renderer already recorded as not executed: they aren't scored, and
    # re-running them is how one pathological script (e.g. a scene Blender can't evaluate) stalls scoring.
    rl = script.parent / "renders" / "render_log.json"
    if rl.exists():
        st = json.loads(rl.read_text()).get("status")
        if st != "OK":
            out_json.parent.mkdir(parents=True, exist_ok=True)
            rec = {"status": st or "ERR_UNKNOWN", "error": "not executed upstream; topology skipped", "objects": []}
            out_json.write_text(json.dumps(rec))
            return rec
    script, out_json = script.resolve(), out_json.resolve()
    out_json.parent.mkdir(parents=True, exist_ok=True)
    cmd = [BLENDER, "--background", "--factory-startup", "--python", __file__, "--",
           "--blender-topology", "--script", str(script), "--out", str(out_json)]
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=script.parent)
    except subprocess.TimeoutExpired:
        out_json.write_text(json.dumps({"status": "ERR_TIMEOUT", "error": f">{timeout}s", "objects": []}))
    if not out_json.exists():
        out_json.write_text(json.dumps({"status": "ERR_CRASH", "error": "no output", "objects": []}))
    return json.loads(out_json.read_text())


def summarize(inst, rec, code):
    objs = rec["objects"]
    s = lambda k: sum(o[k] for o in objs)  # noqa: E731
    F, E, P = s("faces"), s("edges"), s("loose_parts")
    row = {"instance": inst, "status": rec["status"], "n_mesh_objects": len(objs), "faces": F,
           "quad_ratio": s("quads") / F if F else None, "tri_ratio": s("tris") / F if F else None,
           "ngon_ratio": s("ngons") / F if F else None, "loose_parts": P,
           "closed_parts_frac": s("closed_parts") / P if P else None,
           "non_manifold_frac": s("non_manifold_edges") / E if E else None,
           "boundary_frac": s("boundary_edges") / E if E else None,
           "uses_modifiers": int(any(o["modifiers"] for o in objs)),
           "cage_faces": s("cage_faces"),
           "cage_quad_ratio": s("cage_quads") / s("cage_faces") if s("cage_faces") else None,
           "cage_tri_ratio": s("cage_tris") / s("cage_faces") if s("cage_faces") else None,
           "cage_ngon_ratio": s("cage_ngons") / s("cage_faces") if s("cage_faces") else None,
           "subsurf_objects_frac": sum(o["subsurf_levels"] > 0 for o in objs) / len(objs) if objs else None}
    pa = rec.get("parts") or {}
    row.update({k: pa.get(k) for k in PART_FIELDS})
    row["parts_error"] = (rec.get("parts_error") or "").splitlines()[0][:200] if rec.get("parts_error") else ""
    row.update(code_features(code))
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, help="dir of <inst>/<inst>.py (generated outputs)")
    ap.add_argument("--ground-truth", action="store_true", help="measure benchmark eval factories")
    ap.add_argument("--out", type=Path, help="output dir (required with --ground-truth)")
    ap.add_argument("--instances", nargs="*")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()

    jobs = []  # (inst, script, out_json)
    if a.ground_truth:
        out_root = a.out
        for d in sorted(p for p in GT_ROOT.iterdir() if p.is_dir()):
            py = [p for p in d.glob("*.py")]
            if py:
                jobs.append((d.name, py[0], out_root / d.name / "topology_raw_v3.json"))
    else:
        out_root = a.results
        for d in sorted(p for p in a.results.iterdir() if p.is_dir() and not p.name.startswith("_")):
            if (d / f"{d.name}.py").exists():
                jobs.append((d.name, d / f"{d.name}.py", d / "topology" / "topology_raw_v3.json"))
    if a.instances:
        jobs = [j for j in jobs if j[0] in set(a.instances)]
    if not jobs:
        raise SystemExit("no matching instances")

    with ThreadPoolExecutor(a.workers) as ex:
        recs = list(ex.map(lambda j: measure(j[1], j[2], a.timeout), jobs))
    rows = [summarize(inst, rec, script.read_text()) for (inst, script, _), rec in zip(jobs, recs)]

    cats = {}
    with open(PROJECT / "harness" / "categories.csv") as f:
        cats = {r["instance"]: r for r in csv.DictReader(f)}
    for r in rows:
        c = cats.get(r["instance"], {})
        r["group"], r["reliable"] = c.get("group"), c.get("reliable") == "True"

    def agg(rs):
        ok = [r for r in rs if r["status"] == "OK" and r["faces"]]
        out = {"n": len(rs), "n_ok": len(ok)}
        for k in ("cage_quad_ratio", "cage_tri_ratio", "cage_ngon_ratio", "cage_faces",
                  "subsurf_objects_frac", "quad_ratio", "tri_ratio", "ngon_ratio", "closed_parts_frac", "non_manifold_frac",
                  "boundary_frac", "loose_parts", "n_mesh_objects", "faces", "primitive_add_calls",
                  "bmesh_ops_calls", "uses_modifiers", "geometry_nodes", *[f for f in PART_FIELDS if f != "truncated"]):
            v = [r[k] for r in ok if r[k] is not None]
            out[k] = {"mean": round(st.mean(v), 4), "median": round(st.median(v), 4)} if v else None
        return out

    summary = {"source": "ground_truth" if a.ground_truth else str(a.results),
               "all": agg(rows),
               "organic": agg([r for r in rows if r["group"] == "organic"]),
               "manufactured": agg([r for r in rows if r["group"] == "manufactured"])}
    m = out_root / "_metrics"
    m.mkdir(parents=True, exist_ok=True)
    (m / "topology.json").write_text(json.dumps({"summary": summary, "per_instance": rows}, indent=2))
    with open(m / "topology.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(summary, indent=2))
    print(f"wrote {m}")


if __name__ == "__main__":
    main()
