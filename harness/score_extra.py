"""Second metric suite for a scored run: quad-modeling (valence, edge-loop flow), Betti vs ground truth,
F-score / normal consistency, plus existing mesh-quality columns promoted from topology.csv. Local, no API.

    python3 harness/score_extra.py runs/<id> [--gt-flow runs/<UTC>_flow_gt] [--workers 6] [--stages iter0 iter3]

For each snapshot stage it runs harness/mesh_flow.py (Blender) and harness/shape_fscore.py (runner venv).
Both cache by content hash in runs/_metric_cache/, so identical scripts or GLBs across stages and runs are
measured once. Then it writes scores/per_instance_extra.csv (one row per stage x instance, joinable with
scores/per_instance.csv) and scores/extra_summary.json. Set BLENDER5_THREADS when running in parallel.

Optional step `clay` (not in the default --steps): material-independent image similarity. Renders each
executed script with harness/render_centered.py --shading clay into snapshots_clay/<stage>/ (Workbench,
uniform gray, cached in runs/_metric_cache/clay_v1/) and scores DINOv3 / SigLIP-2 against clay renders of
the ground-truth scripts (--clay-gt, default newest runs/*_clay_gt, made by
`render_centered.py --ground-truth --shading clay`). merge then adds dinov3_clay / siglip2_clay (view-paired
mean over 4 views, as score_run.py's *_centered) whenever snapshots_clay/<stage>/_metrics has them.

betti_norm_l1 = sum_i |b_i - b_i_gt| / sum_i b_i_gt over (b0, b1, b2), on welded meshes; 3DHarnessBench's
"Betti Norm. L1" (supp. S2.3, metrics/shape_betti.py; verified 2026-12-09). Ground-truth Betti numbers
come from `mesh_flow.py --ground-truth` (the --gt-flow run).
"""

import argparse
import csv
import json
import os
import statistics as st
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BENCH = PROJECT / "external" / "3dcodebench"
VPY = PROJECT / ".vision-venv" / "bin" / "python"
CLAY_COLS = ["siglip2_clay", "dinov3_clay"]
RUNNER_PY = PROJECT / "external" / "3dcodebench" / ".venv" / "bin" / "python"
FLOW_COLS = ["high_valence_frac", "irregular_vertex_frac", "loop_bad_term_per100", "loop_pole_term_per100",
             "closed_loop_edge_frac", "clean_loop_edge_frac", "loop_turn_deg", "betti0", "betti1", "betti2",
             "betti_nonmanifold_components", "loops_skipped_area_frac"]
FS_COLS = [f"{m}_{k}_{t}" for t in ("ty", "r24") for k in ("1", "2") for m in ("fscore", "precision", "recall")] + \
          ["normal_consistency_ty", "normal_consistency_r24"]
TOPO_COLS = ["non_manifold_frac", "boundary_frac", "closed_parts_frac", "cage_ngon_ratio", "self_intersect_face_frac"]
HEADLINE = ["high_valence_frac", "loop_bad_term_per100", "betti_norm_l1", "fscore_1_ty", "fscore_2_ty",
            "normal_consistency_ty", "non_manifold_frac", "closed_parts_frac", "self_intersect_face_frac"]


def run(cmd, log, env=None):
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w") as f:
        r = subprocess.run([str(c) for c in cmd], stdout=f, stderr=subprocess.STDOUT, cwd=PROJECT,
                           env=env or os.environ)
    if r.returncode:
        raise SystemExit(f"failed ({r.returncode}): {' '.join(map(str, cmd))}; see {log}")


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def csv_rows(p):
    return {r["instance"]: r for r in csv.DictReader(open(p))} if p.exists() else {}


def latest_gt_flow():
    c = sorted((PROJECT / "runs").glob("*_flow_gt"))
    return c[-1] if c else None


def latest_clay_gt():
    c = sorted(p for p in (PROJECT / "runs").glob("*_clay_gt") if p.is_dir())
    return c[-1] if c else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--gt-flow", type=Path, default=None)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stages", nargs="*")
    ap.add_argument("--clay-gt", type=Path, default=None, help="clay GT run (default newest runs/*_clay_gt)")
    ap.add_argument("--steps", nargs="+", choices=["flow", "fscore", "clay", "merge"], default=["flow", "fscore", "merge"],
                    help="flow = Blender pass (needs only the scripts; can run on the worker against a light copy), "
                         "fscore = GLB pass, clay = clay renders + DINOv3/SigLIP-2 vs --clay-gt (opt-in), "
                         "merge = write the CSV from the stage _metrics files")
    a = ap.parse_args()
    run_dir = a.run.resolve()
    clay_gt = None
    if "clay" in a.steps:
        clay_gt = (a.clay_gt or latest_clay_gt())
        if clay_gt is None or not clay_gt.is_dir():
            raise SystemExit("--steps clay needs a clay GT run (render_centered.py --ground-truth --shading clay)")
        clay_gt = clay_gt.resolve()
        print(f"clay GT: {clay_gt}", flush=True)
        from score_run import hf_env
    gt_dir = a.gt_flow or latest_gt_flow()
    gt = csv_rows(gt_dir / "_metrics" / "flow.csv") if gt_dir else {}
    if not gt:
        print("WARNING: no ground-truth flow run; betti_norm_l1 will be empty", file=sys.stderr)
    pi = run_dir / "scores" / "per_instance.csv"
    base = {(r["stage"], r["instance"]): r for r in csv.DictReader(open(pi))} if pi.exists() else {}
    if "merge" in a.steps and not base:
        raise SystemExit(f"{pi} missing (needed for --steps merge)")
    stages = a.stages or sorted(p.name for p in (run_dir / "snapshots").iterdir() if p.is_dir() and not p.name.startswith("_"))
    logs = run_dir / "scores" / "logs"
    rows = []
    for stage in stages:
        sd = run_dir / "snapshots" / stage
        print(f"== {stage}", flush=True)
        if "flow" in a.steps:
            run(["python3", PROJECT / "harness/mesh_flow.py", "--results", sd, "--workers", a.workers], logs / f"{stage}_mesh_flow.log")
        if "fscore" in a.steps:
            run([RUNNER_PY, "-W", "ignore", PROJECT / "harness/shape_fscore.py", "--results", sd], logs / f"{stage}_shape_fscore.log")
        if "clay" in a.steps:
            croot = run_dir / "snapshots_clay"
            run(["python3", PROJECT / "harness/render_centered.py", "--shading", "clay", "--results", sd,
                 "--out", croot / stage, "--workers", a.workers], logs / f"{stage}_render_clay.log")
            for enc in ("siglip2", "dinov3"):
                run([VPY, "-W", "ignore", BENCH / "metrics/image_similarity.py", "--results-root", croot,
                     "--model", stage, "--data-root", clay_gt, "--encoder", enc, "--device", "mps"],
                    logs / f"{stage}_{enc}_clay.log", env=hf_env())
            (croot / stage / "_metrics" / "clay_gt.txt").write_text(str(clay_gt) + "\n")
        if "merge" not in a.steps:
            continue
        flow = csv_rows(sd / "_metrics" / "flow.csv")
        fs = {r["instance"]: r for r in json.loads((sd / "_metrics" / "shape_fscore.json").read_text())["per_instance"]}
        tj = sd / "_metrics" / "topology.json"   # topology.json always exists; score_dedup.py doesn't write the csv
        topo = {r["instance"]: r for r in json.loads(tj.read_text())["per_instance"]} if tj.exists() else {}
        cm = run_dir / "snapshots_clay" / stage / "_metrics"
        clay = {c: {r["instance"]: r for r in json.loads((cm / f"image_similarity_{c[:-5]}.json").read_text())["per_instance"]}
                for c in CLAY_COLS if (cm / f"image_similarity_{c[:-5]}.json").exists()}
        for (s, inst), b in sorted(base.items()):
            if s != stage:
                continue
            row = {"stage": s, "instance": inst, "group": b["group"], "reliable": b["reliable"], "exec_ok": b["exec_ok"]}
            ok = b["exec_ok"] == "True"
            f = flow.get(inst, {})
            row["flow_status"] = f.get("status")
            for k in FLOW_COLS:
                row[k] = f.get(k) if ok and f.get("status") == "OK" else None
            g = gt.get(inst, {})
            if ok and f.get("status") == "OK" and g.get("status") == "OK":
                bg = [int(float(g[f"betti{i}"])) for i in range(3)]
                br = [int(float(f[f"betti{i}"])) for i in range(3)]
                row["betti_norm_l1"] = sum(abs(x - y) for x, y in zip(br, bg)) / sum(bg) if sum(bg) else None
            else:
                row["betti_norm_l1"] = None
            q = fs.get(inst, {})
            row["fscore_status"] = q.get("status")
            for k in FS_COLS:
                row[k] = q.get(k) if ok and q.get("status") == "OK" else None
            t = topo.get(inst, {})
            for k in TOPO_COLS:
                row[k] = t.get(k) if ok and t.get("status") == "OK" else None
            for c, d in clay.items():   # same statistic as score_run.py full4(): view-paired mean, all 4 views
                e = d.get(inst, {})
                row[c] = e.get("score_mean") if ok and e.get("n_paired_views") == 4 else None
            rows.append(row)
    if "merge" not in a.steps:
        return
    out = run_dir / "scores" / "per_instance_extra.csv"
    with open(out, "w", newline="") as fh:
        fields = list(rows[0]) + [c for c in CLAY_COLS if c not in rows[0] and any(c in r for r in rows)]
        w = csv.DictWriter(fh, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)

    def summ(rs):
        o = {"n": len(rs)}
        for k in HEADLINE + [c for c in CLAY_COLS if any(c in r for r in rows)]:
            v = [fnum(r.get(k)) for r in rs if fnum(r.get(k)) is not None]
            o[k] = {"n": len(v), "mean": round(st.mean(v), 4), "median": round(st.median(v), 4)} if v else None
        return o

    summary = {"gt_flow": str(gt_dir) if gt_dir else None, "stages": {}}
    cg = [run_dir / "snapshots_clay" / st_ / "_metrics" / "clay_gt.txt" for st_ in stages]
    summary["clay_gt"] = next((p.read_text().strip() for p in cg if p.exists()), None)
    for stage in stages:
        rs = [r for r in rows if r["stage"] == stage]
        summary["stages"][stage] = {g: summ([r for r in rs if g == "all" or r["group"] == g])
                                    for g in ("all", "organic", "manufactured")}
    (run_dir / "scores" / "extra_summary.json").write_text(json.dumps(summary, indent=1))
    print(f"wrote {out}")
    for stage in stages:
        s = summary["stages"][stage]["all"]
        print(stage, " ".join(f"{k}={s[k]['median']}" for k in HEADLINE + CLAY_COLS if s.get(k)))


if __name__ == "__main__":
    main()
