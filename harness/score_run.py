"""Score every stage snapshot of a run_benchmark.py run with the full metric suite. Local only, no API calls.

    python harness/score_run.py runs/<UTC>_<name> [--gt runs/<topology_gt>] [--skip-vision]

Per stage (runs/<id>/snapshots/<stage>/):
  executability   renders/render_log.json OK with >= 1 mesh
  Chamfer         upstream metrics/shape_chamfer.py (yaw-min, 8192 pts)
  cd_trueyaw      harness/chamfer_trueyaw.py: same, but best of 4 turntable yaws (upstream rolls about the
                  wrong axis), fixed per-instance seeds, mean of 3 draws
  SigLIP-2/DINOv3 upstream metrics/image_similarity.py on MPS (.vision-venv; HF_TOKEN from .env HF_API_KEY)
  *_centered      same metrics on harness/render_centered.py renders (snapshots_centered/): identical rig,
                  correct centering; secondary column (upstream renders parented meshes off-center)
  topology+parts  harness/topology_metrics.py (cage quads, penetration, floating, islands, ...)
  cost            usage.csv; cumulative per instance (vf2 = single + vf2 spend)
Writes runs/<id>/scores/{per_instance.csv, summary.json, logs/*.log, topology_report.json}.
"""

import argparse
import csv
import json
import os
import statistics as st
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BENCH = PROJECT / "external" / "3dcodebench"
VPY = PROJECT / ".vision-venv" / "bin" / "python"
DEFAULT_GT = PROJECT / "runs" / "20261106T193740Z_topology_gt"


def hf_env():
    env = {**os.environ, "PYTORCH_ENABLE_MPS_FALLBACK": "1"}
    dotenv = PROJECT / ".env"
    if "HF_TOKEN" not in env and dotenv.exists():
        for line in dotenv.read_text().splitlines():
            if line.startswith("HF_API_KEY="):
                env["HF_TOKEN"] = line.split("=", 1)[1].strip().strip("'\"")
    return env


def run(cmd, log, cwd=BENCH, env=None):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, cwd=cwd, env=env)
    log.write_text(r.stdout + "\n--- stderr ---\n" + r.stderr)
    if r.returncode != 0:
        print(f"  ! {next((Path(str(c)).name for c in cmd if str(c).endswith('.py')), cmd[0])} exited {r.returncode}; see {log}")
    return r.returncode


def per_inst(path, key="per_instance"):
    return {r["instance"]: r for r in json.loads(path.read_text())[key]} if path.exists() else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--gt", type=Path, default=DEFAULT_GT)
    ap.add_argument("--skip-vision", action="store_true")
    ap.add_argument("--reuse-metrics", action="store_true",
                    help="skip computing a stage whose metric files all exist (e.g. computed on the worker in a split "
                         "scoring); only aggregate. Stages with any file missing are computed in full")
    a = ap.parse_args()
    a.run_dir, a.gt = a.run_dir.resolve(), a.gt.resolve()  # metric scripts run with cwd=3dcodebench
    snaps = a.run_dir / "snapshots"
    stages = [s["stage"] for s in json.loads((a.run_dir / "manifest.json").read_text())["stage_results"]
              if (snaps / s["stage"]).is_dir()]
    out = a.run_dir / "scores"
    (out / "logs").mkdir(parents=True, exist_ok=True)
    cats = {r["instance"]: r for r in csv.DictReader(open(PROJECT / "harness" / "categories.csv"))}

    cost = {}  # (stage, inst) -> row
    with open(a.run_dir / "usage.csv") as f:
        for r in csv.DictReader(f):
            cost[(r["stage"], r["instance"])] = r

    rows = []
    for si, stage in enumerate(stages):
        sd = snaps / stage
        print(f"== {stage}")
        need = [sd / "_metrics" / n for n in ("shape_chamfer.json", "shape_chamfer_trueyaw.json", "topology.json")]
        if not a.skip_vision:
            need += [d / "_metrics" / f"image_similarity_{e}.json" for d in (sd, a.run_dir / "snapshots_centered" / stage)
                     for e in ("siglip2", "dinov3")]
        reuse = a.reuse_metrics and all(n.exists() for n in need)
        if reuse:
            print(f"   reusing existing metric files for {stage}")
        if not reuse:
            run([BENCH / ".venv/bin/python", "-W", "ignore", BENCH / "metrics/shape_chamfer.py", "--model", stage,
                 "--results-root", snaps, "--data-root", BENCH / "data"], out / "logs" / f"{stage}_chamfer.log")
            # secondary column: true turntable yaw (upstream's "yaw" rolls about the wrong axis), fixed seeds
            run([BENCH / ".venv/bin/python", "-W", "ignore", PROJECT / "harness/chamfer_trueyaw.py", "--results", sd,
                 "--seeds", "3"], out / "logs" / f"{stage}_chamfer_trueyaw.log", cwd=PROJECT)
            if not a.skip_vision:
                for enc in ("siglip2", "dinov3"):
                    run([VPY, "-W", "ignore", BENCH / "metrics/image_similarity.py", "--results-root", snaps,
                         "--model", stage, "--encoder", enc, "--device", "mps"],
                        out / "logs" / f"{stage}_{enc}.log", env=hf_env())
                # secondary column: same rig, correct centering (upstream renders parented meshes off-center)
                csnaps = a.run_dir / "snapshots_centered"
                run(["python3", PROJECT / "harness/render_centered.py", "--results", sd, "--out", csnaps / stage],
                    out / "logs" / f"{stage}_render_centered.log", cwd=PROJECT)
                for enc in ("siglip2", "dinov3"):
                    run([VPY, "-W", "ignore", BENCH / "metrics/image_similarity.py", "--results-root", csnaps,
                         "--model", stage, "--encoder", enc, "--device", "mps"],
                        out / "logs" / f"{stage}_{enc}_centered.log", env=hf_env())
            run(["python3", PROJECT / "harness/topology_metrics.py", "--results", sd],
                out / "logs" / f"{stage}_topology.log", cwd=PROJECT)

        m = sd / "_metrics"
        cd, sig, dino = per_inst(m / "shape_chamfer.json"), per_inst(m / "image_similarity_siglip2.json"), \
            per_inst(m / "image_similarity_dinov3.json")
        topo = per_inst(m / "topology.json")
        cdty = per_inst(m / "shape_chamfer_trueyaw.json")
        cm = a.run_dir / "snapshots_centered" / stage / "_metrics"
        sig_c, dino_c = per_inst(cm / "image_similarity_siglip2.json"), per_inst(cm / "image_similarity_dinov3.json")
        full4 = lambda d, i: d.get(i, {}).get("score_mean") if d.get(i, {}).get("n_paired_views") == 4 else None  # noqa: E731
        for d in sorted(p for p in sd.iterdir() if p.is_dir() and not p.name.startswith("_")):
            i = d.name
            rl = d / "renders" / "render_log.json"
            rlj = json.loads(rl.read_text()) if rl.exists() else {}
            t = topo.get(i, {})
            spent = sum(float(cost[(s, i)]["cost_usd"] or 0) for s in stages[:si + 1] if (s, i) in cost)
            tokens = sum(int(cost[(s, i)]["total_tokens"] or 0) for s in stages[:si + 1] if (s, i) in cost)
            rows.append({
                "stage": stage, "instance": i, "group": cats.get(i, {}).get("group"),
                "reliable": cats.get(i, {}).get("reliable") == "True",
                "exec_ok": rlj.get("status") == "OK" and (rlj.get("n_meshes") or 0) > 0,
                "cd_yawmin": cd.get(i, {}).get("cd_yawmin"),
                "cd_trueyaw": cdty.get(i, {}).get("cd_trueyaw"),
                "cd_rot24": cdty.get(i, {}).get("cd_rot24"),
                "siglip2": sig.get(i, {}).get("score_mean") if sig.get(i, {}).get("n_paired_views") == 4 else None,
                "dinov3": dino.get(i, {}).get("score_mean") if dino.get(i, {}).get("n_paired_views") == 4 else None,
                "siglip2_centered": full4(sig_c, i), "dinov3_centered": full4(dino_c, i),
                **{k: t.get(k) for k in ("n_parts", "penetrating_part_frac", "buried_area_frac", "floating_parts",
                                         "n_islands", "eff_parts", "cage_quad_ratio")},
                "cum_cost_usd": round(spent, 6), "cum_tokens": tokens,
                "critique_iters": (cost.get((stage, i)) or {}).get("critique_iters"),
            })

    with open(out / "per_instance.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def agg(rs):
        okr = [r for r in rs if r["exec_ok"]]
        res = {"n": len(rs), "exec_rate": round(len(okr) / len(rs), 4) if rs else None}
        for k in ("cd_yawmin", "cd_trueyaw", "cd_rot24", "siglip2", "dinov3", "siglip2_centered", "dinov3_centered",
                  "penetrating_part_frac", "buried_area_frac", "floating_parts",
                  "n_islands", "n_parts", "cage_quad_ratio"):
            v = [r[k] for r in okr if r[k] is not None]
            res[k] = {"mean": round(st.mean(v), 4), "median": round(st.median(v), 4), "n": len(v)} if v else None
        res["cost_usd_total"] = round(sum(r["cum_cost_usd"] for r in rs), 4)
        return res

    summary = {"run": str(a.run_dir), "stages": {}}
    for stage in stages:
        sr = [r for r in rows if r["stage"] == stage]
        summary["stages"][stage] = {g: agg([r for r in sr if g == "all" or r["group"] == g])
                                    for g in ("all", "organic", "manufactured")}
    # paired deltas between consecutive stages (same instance executed in both)
    for s0, s1 in zip(stages, stages[1:]):
        A = {r["instance"]: r for r in rows if r["stage"] == s0}
        B = {r["instance"]: r for r in rows if r["stage"] == s1}
        pd_ = {}
        for k in ("cd_yawmin", "cd_trueyaw", "cd_rot24", "siglip2", "dinov3", "siglip2_centered", "dinov3_centered",
                  "penetrating_part_frac", "floating_parts", "n_islands"):
            d = [B[i][k] - A[i][k] for i in A if i in B and A[i][k] is not None and B[i][k] is not None]
            pd_[k] = {"n": len(d), "mean": round(st.mean(d), 4), "median": round(st.median(d), 4)} if d else None
        summary[f"delta_{s1}_vs_{s0}"] = pd_
    (out / "summary.json").write_text(json.dumps(summary, indent=2))

    if a.gt.exists():
        run(["python3", PROJECT / "harness/topology_report.py", "--gt", a.gt,
             *[x for s in stages for x in ("--run", f"{s}={snaps / s}")]], out / "logs" / "topology_report.log",
            cwd=PROJECT)
        rep = snaps / stages[0] / "_metrics" / "topology_report.json"
        if rep.exists():
            (out / "topology_report.json").write_text(rep.read_text())
    print(json.dumps(summary, indent=2))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
