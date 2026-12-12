"""Run a 3DCodeBench setting and capture *everything* into one self-contained run dir.

Every benchmark run MUST go through this wrapper (project rule: all outputs,
logs, token usage and cost are saved per run).

    python harness/run_benchmark.py --name b0_smoke \
        --config external/3dcodebench/configs/claude_sonnet_4_6.yaml \
        --model claude-sonnet-5-5 --instances ArmChair_seed0 Crab_seed0 \
        --stages single vf3

Stages (run in order over the same outputs/ dir):
    single   single-shot generation + renders + GLB       (3DCodeBench text_to_3d)
    mtN      multi-turn traceback feedback, N retries    (--max-render-retries N)
    vfN      visual self-critique, N iterations          (--max-critique-iterations N)  <- B0
Extra runner flags can be appended after `--`.

Run dir layout (runs/<UTC>_<name>/):
    manifest.json        command, resolved config (secrets redacted), versions, git state, timings
    config.yaml          redacted copy of the config actually used
    outputs/<inst>/      everything the runner writes (code, attempts, renders, glb, critiques, thinking)
    stages/<stage>/      stdout.log, stderr.log, runner_log.jsonl, instance_logs/<inst>.json (snapshot)
    usage.csv            one row per (stage, instance): status, tokens, latency, cost
    summary.json         per-stage and total tokens / cost / status counts; pricing warnings
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import yaml

PROJECT = Path(__file__).resolve().parents[1]
BENCH = PROJECT / "external" / "3dcodebench"
RUNS = PROJECT / "runs"
DEFAULT_BLENDER = PROJECT / "harness" / "bin" / "blender5"  # pinned 5.0.0 + .blender-venv on PYTHONPATH
TOKEN_FIELDS = ("input_tokens", "output_tokens", "thoughts_tokens", "total_tokens",
                "cache_read_tokens", "cache_creation_tokens")
SECRET_KEYS = re.compile(r"(api_key|token|secret|password)", re.I)


# ── helpers ────────────────────────────────────────────────────────────────
def utcnow():
    return dt.datetime.now(dt.timezone.utc)


def sh(cmd, cwd=None):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception as e:
        return f"<error: {e}>"


def redact(obj):
    if isinstance(obj, dict):
        return {k: ("<redacted>" if SECRET_KEYS.search(k) and v else redact(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    return obj


def tree_hash(root, patterns=("*.py",)):
    h = hashlib.sha256()
    for pat in patterns:
        for p in sorted(Path(root).rglob(pat)):
            if {".venv", "benchmark", "data", "results", "logs"} & set(p.relative_to(root).parts):
                continue  # hash code/prompts/configs only, not datasets or outputs
            h.update(str(p.relative_to(root)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def stage_args(stage):
    if stage == "single":
        return []
    m = re.fullmatch(r"(mt|vf)(\d+)", stage)
    if not m:
        raise SystemExit(f"bad stage {stage!r}; use single | mtN | vfN")
    kind, n = m.group(1), m.group(2)
    return ["--max-render-retries", n] if kind == "mt" else ["--max-critique-iterations", n]


def tee(stream, *sinks):
    for raw in iter(stream.readline, b""):
        for s in sinks:
            s.write(raw)
            s.flush()


def load_dotenv(path=PROJECT / ".env"):
    """Load KEY=VALUE lines into os.environ (existing env wins). Returns the
    key names loaded; values are never logged or written anywhere."""
    loaded = []
    if not path.exists():
        return loaded
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.removeprefix("export ").strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v
            loaded.append(k)
    return loaded


# ── pricing ────────────────────────────────────────────────────────────────
def load_pricing():
    sys.path.insert(0, str(BENCH))
    from core import model_api_price as mp  # noqa: E402
    overrides = json.loads((PROJECT / "harness" / "pricing.json").read_text())
    for k, v in overrides.items():
        if not k.startswith("_"):
            mp.PRICING[k] = v
    return mp


def price(mp, model, rec):
    """(cost_usd, warning|None). Never silently returns 0 for an unknown model."""
    p = mp.PRICING.get(model)
    if p is None:
        return None, f"no price for model {model!r} (add it to harness/pricing.json)"
    warn = None
    if p.get("cached_input") is None and (rec.get("cache_read_tokens") or 0) > 0:
        warn = f"{model}: cache-read rate unknown; billed at input rate"
    c = mp.cost_usd(model, **{k: rec.get(k) or 0 for k in
                              ("input_tokens", "output_tokens", "thoughts_tokens",
                               "cache_read_tokens", "cache_creation_tokens")})
    return c, warn


# ── main ───────────────────────────────────────────────────────────────────
def main():
    argv = sys.argv[1:]
    if argv[:1] == ["--resummarize"]:
        print(json.dumps(resummarize(argv[1]), indent=2, default=str))
        return
    extra =argv[argv.index("--") + 1:] if "--" in argv else []
    argv = argv[:argv.index("--")] if "--" in argv else argv

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--model", help="override the config's model id")
    ap.add_argument("--task", default="text_to_3d", choices=["text_to_3d", "image_to_3d"])
    ap.add_argument("--instances", nargs="*")
    ap.add_argument("--stages", nargs="+", default=["single"])
    ap.add_argument("--max-workers", type=int, default=4)
    ap.add_argument("--blender", type=Path, default=Path(os.environ.get("BLENDER", DEFAULT_BLENDER)))
    a = ap.parse_args(argv)

    dotenv_keys = load_dotenv()

    # 14 reference GLBs (mostly organic) are Draco-compressed; without DracoPy
    # trimesh silently zeros their vertices and shape metrics become garbage.
    if subprocess.run([str(BENCH / ".venv/bin/python"), "-c", "import DracoPy"]).returncode != 0:
        raise SystemExit("DracoPy missing in external/3dcodebench/.venv (uv pip install -p external/3dcodebench/.venv DracoPy)")
    if not a.blender.exists():
        raise SystemExit(f"Blender launcher not found: {a.blender}")

    started = utcnow()
    run_dir = RUNS / f"{started.strftime('%Y%m%dT%H%M%SZ')}_{a.name}"
    out_dir = run_dir / "outputs"
    out_dir.mkdir(parents=True)

    # Resolved config: copy, apply overrides, write redacted copy. The runner
    # gets a temp config with the real ${ENV} placeholders (never a literal key).
    cfg = yaml.safe_load(a.config.read_text()) or {}
    if a.model:
        cfg["model"] = a.model
    cfg["task"] = a.task
    (run_dir / "config.yaml").write_text(yaml.safe_dump(redact(cfg), sort_keys=False))
    runner_cfg = run_dir / ".runner_config.yaml"
    runner_cfg.write_text(yaml.safe_dump(cfg, sort_keys=False))
    model = cfg["model"]

    mp = load_pricing()
    _, price_warn = price(mp, model, {})

    manifest = {
        "name": a.name, "run_dir": str(run_dir), "started_utc": started.isoformat(timespec="seconds"),
        "argv": sys.argv, "model": model, "provider": cfg.get("provider"), "task": a.task,
        "stages": a.stages, "instances": a.instances, "extra_runner_args": extra,
        "dotenv_keys_loaded": dotenv_keys,  # names only
        "config_source": str(a.config), "config_resolved": redact(cfg),
        "pricing_used": mp.PRICING.get(model), "pricing_warning": price_warn,
        "versions": {
            "python": sys.version.split()[0], "platform": platform.platform(),
            "blender": sh([str(a.blender), "--version"]).splitlines()[0] if a.blender.exists() else "missing",
            "blender_path": str(a.blender),
            "blender_venv": sh(["uv", "pip", "freeze", "-p", str(PROJECT / ".blender-venv")]).splitlines(),
            "runner_venv": sh(["uv", "pip", "freeze", "-p", str(BENCH / ".venv")]).splitlines(),
            "anthropic_sdk": sh([str(BENCH / ".venv/bin/python"), "-c",
                                 "import importlib.metadata as m;print(m.version('anthropic'))"]),
        },
        "code": {
            "3dcodebench_commit": sh(["git", "rev-parse", "HEAD"], cwd=BENCH),
            "3dcodebench_branch": sh(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=BENCH),
            "3dcodebench_dirty_files": sh(["git", "status", "--porcelain"], cwd=BENCH).splitlines(),
            "3dcodebench_tree_hash": tree_hash(BENCH, ("*.py", "*.txt", "*.yaml")),
            "harness_tree_hash": tree_hash(PROJECT / "harness"),
        },
        "stage_results": [],
    }
    (run_dir / "3dcodebench.diff").write_text(sh(["git", "diff", "HEAD"], cwd=BENCH) + "\n")
    write_json(run_dir / "manifest.json", manifest)
    if price_warn:
        print(f"WARNING: {price_warn}")

    entry = BENCH / "tasks" / a.task / "run.py"
    env = {**os.environ, "BLENDER": str(a.blender), "PYTHONUNBUFFERED": "1"}
    rows = []
    for stage in a.stages:
        sdir = run_dir / "stages" / stage
        (sdir / "instance_logs").mkdir(parents=True)
        env["TDCB_LOG_ROOT"] = str(sdir / "runner_logs")
        cmd = [str(BENCH / ".venv/bin/python"), str(entry), "--config", str(runner_cfg),
               "--output-dir", str(out_dir), "--render-views", "--glb-export",
               "--max-workers", str(a.max_workers), "--task", a.task, *stage_args(stage), *extra]
        if a.instances:
            cmd += ["--instances", *a.instances]
        print(f"\n=== stage {stage}: {' '.join(cmd)}\n")
        t0 = utcnow()
        with open(sdir / "stdout.log", "wb") as fo, open(sdir / "stderr.log", "wb") as fe:
            proc = subprocess.Popen(cmd, cwd=BENCH, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            threads = [threading.Thread(target=tee, args=(proc.stdout, fo, sys.stdout.buffer)),
                       threading.Thread(target=tee, args=(proc.stderr, fe, sys.stderr.buffer))]
            for t in threads:
                t.start()
            rc = proc.wait()
            for t in threads:
                t.join()
        t1 = utcnow()

        # Snapshot per-instance logs NOW (later stages overwrite <inst>/log.json),
        # but only logs this stage actually wrote: instances a stage skips keep
        # the previous stage's log.json, and copying it would double-count cost.
        for log in sorted(out_dir.glob("*/log.json")):
            if log.stat().st_mtime >= t0.timestamp():
                shutil.copy2(log, sdir / "instance_logs" / f"{log.parent.name}.json")
        # Full copy of the outputs as they stand after this stage (later stages edit code,
        # GLBs and renders in place), so each stage can be scored on its own.
        snap = run_dir / "snapshots" / stage
        shutil.copytree(out_dir, snap, ignore=shutil.ignore_patterns("_metrics"))
        jsonls = sorted((sdir / "runner_logs").rglob("*.jsonl"))
        if jsonls:
            with open(sdir / "runner_log.jsonl", "w") as f:
                for j in jsonls:
                    f.write(j.read_text())

        stage_rows = collect_rows(mp, model, stage, sdir)
        rows += stage_rows
        manifest["stage_results"].append({
            "stage": stage, "returncode": rc, "cmd": cmd,
            "started_utc": t0.isoformat(timespec="seconds"), "ended_utc": t1.isoformat(timespec="seconds"),
            "wall_s": round((t1 - t0).total_seconds(), 1), "n_instance_logs": len(stage_rows),
        })
        write_json(run_dir / "manifest.json", manifest)
        write_usage(run_dir, rows)
        if rc != 0:
            print(f"stage {stage} exited {rc}; stopping")
            break

    manifest["ended_utc"] = utcnow().isoformat(timespec="seconds")
    write_json(run_dir / "manifest.json", manifest)
    summary = write_usage(run_dir, rows)
    print(f"\nRun saved to {run_dir}")
    print(json.dumps(summary["total"], indent=2))


def resummarize(run_dir):
    """Rebuild usage.csv / summary.json from a run's stage snapshots. Drops
    stale snapshots (byte-identical to an earlier stage's), which runs made
    before the mtime fix copied for instances a stage skipped."""
    run_dir = Path(run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text())
    mp = load_pricing()
    seen, rows, dropped = {}, [], []
    for st in manifest["stage_results"]:
        sdir = run_dir / "stages" / st["stage"]
        for f in sorted((sdir / "instance_logs").glob("*.json")):
            b = f.read_bytes()
            if seen.get(f.stem) == b:
                dropped.append(f"{st['stage']}/{f.name}")
                f.rename(f.with_suffix(".stale"))
            seen[f.stem] = b
        rows += collect_rows(mp, manifest["model"], st["stage"], sdir)
    summary = write_usage(run_dir, rows)
    summary["resummarized_utc"] = utcnow().isoformat(timespec="seconds")
    summary["dropped_stale_snapshots"] = dropped
    write_json(run_dir / "summary.json", summary)
    return summary


def collect_rows(mp, model, stage, sdir):
    rows = []
    for f in sorted((sdir / "instance_logs").glob("*.json")):
        rec = json.loads(f.read_text())
        if rec.get("task") is None and "status" not in rec:
            continue  # export/render sub-logs, not inference records
        recomputed, warn = price(mp, model, rec)
        rows.append({
            "stage": stage, "instance": f.stem, "status": rec.get("status"),
            **{k: rec.get(k) for k in TOKEN_FIELDS},
            "latency_s": rec.get("latency_s"), "parse_attempts": rec.get("parse_attempts"),
            "render_attempts": rec.get("render_attempts"),
            "critique_iters": len(rec.get("critique_history") or []) or None,
            "cost_usd_runner": rec.get("cost_usd"), "cost_usd": recomputed, "price_warning": warn,
        })
    return rows


def write_usage(run_dir, rows):
    cols = ["stage", "instance", "status", *TOKEN_FIELDS, "latency_s", "parse_attempts",
            "render_attempts", "critique_iters", "cost_usd_runner", "cost_usd", "price_warning"]
    with open(run_dir / "usage.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    def agg(rs):
        out = {k: sum(r[k] or 0 for r in rs) for k in TOKEN_FIELDS}
        costs = [r["cost_usd"] for r in rs]
        out["cost_usd"] = round(sum(c for c in costs if c is not None), 6)
        out["n_unpriced"] = sum(c is None for c in costs)
        out["latency_s"] = round(sum(r["latency_s"] or 0 for r in rs), 1)
        out["n_instances"] = len(rs)
        out["status_counts"] = {}
        for r in rs:
            out["status_counts"][str(r["status"])] = out["status_counts"].get(str(r["status"]), 0) + 1
        return out

    stages = sorted({r["stage"] for r in rows}, key=[r["stage"] for r in rows].index)
    summary = {"per_stage": {s: agg([r for r in rows if r["stage"] == s]) for s in stages},
               "total": agg(rows),
               "warnings": sorted({r["price_warning"] for r in rows if r["price_warning"]})}
    write_json(run_dir / "summary.json", summary)
    return summary


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, default=str) + "\n")


if __name__ == "__main__":
    main()
