"""Replay 3DCodeBench's *published* model outputs through our pipeline (no API calls).

Takes generated code from the authors' ModelLogs parquet, runs it with our pinned
Blender 5.0 (+ .blender-venv) through upstream's export/render, then scores
executability and Chamfer. If our numbers match the paper's, our setup reproduces
theirs, and differences in new runs come from the model, not the harness.

    python harness/replay_published.py --model gemini-3.5-flash \
        --setting text_to_3D --setting text_to_3D_visual_feedback_v0

Outputs: runs/<UTC>_replay_<model>/<setting>/<inst>/... plus summary.json
"""

import argparse
import csv
import datetime as dt
import json
import statistics as st
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parents[1]
BENCH = PROJECT / "external" / "3dcodebench"
LOGS = PROJECT / "external" / "3dcodebench_logs" / "3DCodeBench_ModelLogs" / "data"
BLENDER = str(PROJECT / "harness" / "bin" / "blender5")
sys.path.insert(0, str(BENCH))
from core import runner  # noqa: E402


def load_categories():
    with open(PROJECT / "harness" / "categories.csv") as f:
        return {r["instance"]: r for r in csv.DictReader(f)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--setting", action="append", required=True, help="parquet stem, e.g. text_to_3D")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--instances", nargs="*")
    a = ap.parse_args()

    run_dir = PROJECT / "runs" / f"{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}_replay_{a.model}"
    cats = load_categories()
    summary = {"model": a.model, "settings": {}, "blender": BLENDER,
               "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}

    for setting in a.setting:
        df = pd.read_parquet(LOGS / f"{setting}.parquet")
        df = df[df.model == a.model]
        if a.instances:
            df = df[df.instance.isin(a.instances)]
        root = run_dir / setting
        for _, r in df.iterrows():
            d = root / r.instance
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{r.instance}.py").write_text(r.code or "")
            pd_txt = BENCH / "data" / r.instance / "prompt_description.txt"  # text-image metric input
            if pd_txt.exists():
                (d / "prompt.txt").write_text(pd_txt.read_text())
            meta = {k: (None if pd.isna(v) else v) for k, v in r.items()
                    if k not in ("code", "attempt_codes", "prompt") and not isinstance(v, (list, dict))}
            (d / "published_record.json").write_text(json.dumps(meta, indent=2, default=str))
        print(f"{setting}: {len(df)} published outputs -> {root}")

        def work(inst):
            d = root / inst
            runner._export_glb_for_instance(d, inst, BLENDER, 600)
            runner._render_views_for_instance(d, inst, BLENDER, 64, 512, "CYCLES", 600)
            rl = json.loads((d / "renders" / "render_log.json").read_text())
            return inst, rl.get("status"), rl.get("n_meshes") or 0

        with ThreadPoolExecutor(a.workers) as ex:
            exec_res = {i: (s, n) for i, s, n in ex.map(work, list(df.instance))}

        cmd = [str(BENCH / ".venv/bin/python"), "-W", "ignore", str(BENCH / "metrics/shape_chamfer.py"),
               "--model", setting, "--results-root", str(run_dir), "--data-root", str(BENCH / "data")]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=BENCH)
        (root / "chamfer_stdout.log").write_text(r.stdout + "\n" + r.stderr)
        cd = {x["instance"]: x for x in json.loads((root / "_metrics" / "shape_chamfer.json").read_text())["per_instance"]}

        rows = []
        for inst, (status, n_meshes) in exec_res.items():
            c = cats.get(inst, {})
            rows.append({"instance": inst, "group": c.get("group"), "reliable": c.get("reliable") == "True",
                         "exec_ok": status == "OK" and n_meshes > 0, "render_status": status,
                         "cd_yawmin": cd.get(inst, {}).get("cd_yawmin"), "cd": cd.get(inst, {}).get("cd")})
        with open(root / "per_instance.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

        def agg(rs):
            ok = [x for x in rs if x["exec_ok"] and x["cd_yawmin"] is not None]
            return {"n": len(rs), "exec_rate": round(sum(x["exec_ok"] for x in rs) / len(rs), 4) if rs else None,
                    "cd_yawmin_mean_cond": round(st.mean(x["cd_yawmin"] for x in ok), 4) if ok else None,
                    "cd_yawmin_median_cond": round(st.median(x["cd_yawmin"] for x in ok), 4) if ok else None,
                    "cd_mean_cond": round(st.mean(x["cd"] for x in ok), 4) if ok else None}
        summary["settings"][setting] = {
            "all": agg(rows),
            "reliable": agg([x for x in rows if x["reliable"]]),
            "organic_reliable": agg([x for x in rows if x["reliable"] and x["group"] == "organic"]),
            "manufactured_reliable": agg([x for x in rows if x["reliable"] and x["group"] == "manufactured"]),
            "chamfer_tool_summary": r.stdout.strip().splitlines()[-6:],
        }
        (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary["settings"][setting], indent=2))

    print(f"saved to {run_dir}")


if __name__ == "__main__":
    main()
