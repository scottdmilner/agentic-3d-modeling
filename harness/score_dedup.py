"""Score a run, computing metrics only for scripts not already scored. Local only, no API calls.

    python3 harness/score_dedup.py runs/<id> [--from runs/<other scored run> ...] [--skip-vision] [--dry-run]

Most stage snapshots repeat an earlier script: the loop carries the last good script forward after the judge
says done, and `--init-from` runs share attempt0/iter0 with their source. Scoring an identical script again
gives the same numbers, so this driver, per stage and in stage order:
  1. hashes each instance's script and looks for the same (instance, script) already scored, first in this
     run's earlier stages, then in the --from runs (any stage). A source counts only if it has a
     per-instance record in every metric file below;
  2. copies those per-instance records, plus the instance's topology/ dir and centered renders;
  3. runs the metric scripts with --instances on the remaining ("todo") instances only, exactly as
     score_run.py would (same commands, same arguments);
  4. merges copied and fresh records into the stage's _metrics files.
Then it runs `score_run.py --reuse-metrics`, which only aggregates, so per_instance.csv/summary.json/
topology_report.json have the usual format. scores/dedup_log.json records what was copied from where.

Numbers are unchanged except upstream cd_yawmin: shape_chamfer.py draws points from ONE RNG shared across
the instances it scores, so an instance's cd_yawmin depends on which instances were scored in the same
call. cd_trueyaw/cd_rot24 use fixed per-instance seeds and are exactly reproducible; image metrics and
topology are deterministic given the renders/GLB. cd_yawmin is a secondary column; this is disclosed.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_run import BENCH, PROJECT, VPY, hf_env, run  # noqa: E402

STAGE_FILES = ["shape_chamfer.json", "shape_chamfer_trueyaw.json", "topology.json"]
VISION_FILES = ["image_similarity_siglip2.json", "image_similarity_dinov3.json"]


def stages_of(run_dir):
    snaps = run_dir / "snapshots"
    return [s["stage"] for s in json.loads((run_dir / "manifest.json").read_text())["stage_results"]
            if (snaps / s["stage"]).is_dir()]


def inst_dirs(stage_dir):
    return sorted(p for p in stage_dir.iterdir() if p.is_dir() and not p.name.startswith("_"))


def script_hash(d):
    p = d / f"{d.name}.py"
    return hashlib.sha1(p.read_bytes()).hexdigest() if p.exists() else None


def load_records(path):
    if not path.exists():
        return None, {}
    d = json.loads(path.read_text())
    return d, {r["instance"]: r for r in d.get("per_instance", [])}


class Source:
    """One scored (run, stage): which instances have complete records, and the records themselves."""

    def __init__(self, run_dir, stage, vision):
        self.run_dir, self.stage = run_dir, stage
        self.sd = run_dir / "snapshots" / stage
        self.cd = run_dir / "snapshots_centered" / stage
        self.recs = {f: load_records(self.sd / "_metrics" / f)[1] for f in STAGE_FILES + (VISION_FILES if vision else [])}
        self.crecs = {f: load_records(self.cd / "_metrics" / f)[1] for f in (VISION_FILES if vision else [])}
        self.hash = {d.name: script_hash(d) for d in inst_dirs(self.sd)} if self.sd.is_dir() else {}

    def complete(self, inst):
        return all(inst in r for r in self.recs.values()) and (self.sd / inst / "topology").is_dir()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--from", dest="sources", type=Path, nargs="*", default=[],
                    help="other already-scored runs whose identical scripts can be reused")
    ap.add_argument("--skip-vision", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="only report what would be copied vs computed")
    a = ap.parse_args()
    run_dir = a.run_dir.resolve()
    vision = not a.skip_vision
    snaps, csnaps = run_dir / "snapshots", run_dir / "snapshots_centered"
    out = run_dir / "scores"
    (out / "logs").mkdir(parents=True, exist_ok=True)

    ext = [Source(r.resolve(), s, vision) for r in a.sources for s in stages_of(r.resolve())]
    done_here = []           # Sources for this run's already-merged stages
    log = {"run": run_dir.name, "sources": [str(r) for r in a.sources], "stages": {}}

    for stage in stages_of(run_dir):
        sd = snaps / stage
        copied, todo = {}, []
        for d in inst_dirs(sd):
            h = script_hash(d)
            src = next((S for S in done_here + ext
                        if h is not None and S.hash.get(d.name) == h and S.complete(d.name)), None)
            if src:
                copied[d.name] = src
            else:
                todo.append(d.name)
        log["stages"][stage] = {"n": len(copied) + len(todo), "computed": len(todo), "copied": len(copied),
                                "copied_from": {i: f"{S.run_dir.name}/{S.stage}" for i, S in copied.items()}}
        print(f"== {stage}: {len(todo)} to compute, {len(copied)} copied", flush=True)
        if a.dry_run:   # pretend this stage is scored so later stages can reuse it in the estimate
            v = Source.__new__(Source)
            v.run_dir, v.stage, v.sd = run_dir, stage, sd
            v.hash = {d.name: script_hash(d) for d in inst_dirs(sd)}
            v.complete = lambda inst: True
            done_here.append(v)
            continue

        if todo:   # the same commands as score_run.py, restricted to the todo instances
            run([BENCH / ".venv/bin/python", "-W", "ignore", BENCH / "metrics/shape_chamfer.py", "--model", stage,
                 "--results-root", snaps, "--data-root", BENCH / "data", "--instances", *todo],
                out / "logs" / f"{stage}_chamfer.log")
            run([BENCH / ".venv/bin/python", "-W", "ignore", PROJECT / "harness/chamfer_trueyaw.py", "--results", sd,
                 "--seeds", "3", "--instances", *todo], out / "logs" / f"{stage}_chamfer_trueyaw.log", cwd=PROJECT)
            if vision:
                for enc in ("siglip2", "dinov3"):
                    run([VPY, "-W", "ignore", BENCH / "metrics/image_similarity.py", "--results-root", snaps,
                         "--model", stage, "--encoder", enc, "--device", "mps", "--instances", *todo],
                        out / "logs" / f"{stage}_{enc}.log", env=hf_env())
                run(["python3", PROJECT / "harness/render_centered.py", "--results", sd, "--out", csnaps / stage,
                     "--instances", *todo], out / "logs" / f"{stage}_render_centered.log", cwd=PROJECT)
                # centered image metrics only for todo instances that actually got centered renders
                ctodo = [i for i in todo if (csnaps / stage / i).is_dir()]
                for enc in ("siglip2", "dinov3"):
                    if ctodo:
                        run([VPY, "-W", "ignore", BENCH / "metrics/image_similarity.py", "--results-root", csnaps,
                             "--model", stage, "--encoder", enc, "--device", "mps", "--instances", *ctodo],
                            out / "logs" / f"{stage}_{enc}_centered.log", env=hf_env())
            run(["python3", PROJECT / "harness/topology_metrics.py", "--results", sd, "--instances", *todo],
                out / "logs" / f"{stage}_topology.log", cwd=PROJECT)

        # copy per-instance side artifacts for reused instances
        for i, S in copied.items():
            if not (sd / i / "topology").exists():
                shutil.copytree(S.sd / i / "topology", sd / i / "topology")
            if vision and (S.cd / i).is_dir() and not (csnaps / stage / i).exists():
                shutil.copytree(S.cd / i, csnaps / stage / i)

        # merge copied records into the freshly written (todo-only) metric files
        def merge(mdir, fname, src_recs_of):
            mdir.mkdir(parents=True, exist_ok=True)
            base, fresh = load_records(mdir / fname) if todo else (None, {})
            recs = dict(fresh)
            for i, S in copied.items():
                r = src_recs_of(S).get(fname, {}).get(i)
                if r is not None:
                    recs[i] = r
            doc = dict(base or {})
            doc["per_instance"] = [recs[i] for i in sorted(recs)]
            doc["dedup"] = {"computed": sorted(fresh), "copied": {i: f"{S.run_dir.name}/{S.stage}"
                                                                   for i, S in copied.items()},
                            "note": "top-level aggregates (if any) cover only the computed instances; "
                                    "score_run.py aggregates from per_instance"}
            (mdir / fname).write_text(json.dumps(doc, indent=1))

        for f in STAGE_FILES + (VISION_FILES if vision else []):
            merge(sd / "_metrics", f, lambda S: S.recs)
        if vision:
            for f in VISION_FILES:
                merge(csnaps / stage / "_metrics", f, lambda S: S.crecs)
        done_here.append(Source(run_dir, stage, vision))

    (out / "dedup_log.json").write_text(json.dumps(log, indent=1))
    tot_c = sum(v["computed"] for v in log["stages"].values())
    tot_n = sum(v["n"] for v in log["stages"].values())
    print(f"computed {tot_c} of {tot_n} (stage, instance) scorings; log in {out / 'dedup_log.json'}")
    if a.dry_run:
        return
    cmd = ["python3", str(PROJECT / "harness/score_run.py"), str(run_dir), "--reuse-metrics"]
    if a.skip_vision:
        cmd.append("--skip-vision")
    with open(run_dir / "scores_stdout.log", "w") as fh:
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=PROJECT).returncode
    print(f"score_run --reuse-metrics exited {rc}; see {run_dir / 'scores_stdout.log'}")


if __name__ == "__main__":
    main()
