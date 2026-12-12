"""Offline evaluation of harness/validate_script.py: recall on known execution failures, flag rate on scripts that ran.
Local, no API calls, no Blender. Post hoc / exploratory (written 2026-12-11, after the failures were known).

    python3 harness/eval_validate_script.py [--out runs/_analysis/validate_script.json]

Datasets (failure kinds from harness/failure_breakdown.py's per-instance records, ERR_EXEC only):
  g36_attempt0  runs/20261209T020459Z_L1_g36flash_212/snapshots/attempt0   (first attempts, 90 ERR_EXEC)
  g35_replay    runs/20261106T135631Z_replay_gemini-3.5-flash/text_to_3D   (published 3.5 Flash outputs, 114 ERR_EXEC)
Only unguarded findings count (not inside try/except, not a membership-tested socket key; see check_code).
For each failure: flagged (any finding), flagged_line (a finding on the traceback's failing line in the script).
Flag rate on scripts that ran (status OK, >= 1 mesh): g36 attempt0, g36 iter0 (unique scripts not already in
attempt0), g35 replay. A flag on a script that ran is a false positive or an error in a branch that never ran.
Both tiers are reported: strict (default checks) and +attrs (adds the loose attribute-name check).
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "harness"))
from validate_script import check_code, inventory  # noqa: E402

FRAME = re.compile(r'File "([^"]+)", line (\d+)')
L1 = PROJECT / "runs" / "20261209T020459Z_L1_g36flash_212"
REPLAY = PROJECT / "runs" / "20261106T135631Z_replay_gemini-3.5-flash" / "text_to_3D"
GROUP = {r["instance"]: r["group"] for r in csv.DictReader(open(PROJECT / "harness" / "categories.csv"))}


def failing_lineno(err, script_name):
    line = None
    for f, ln in FRAME.findall(err or ""):
        if Path(f).name == script_name or f.endswith(script_name) or f in ("<string>", "<agent>"):
            line = int(ln)
    return line


def load_dir(root):
    """inst -> (script path, render_log dict) for every instance dir with a script."""
    out = {}
    for d in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_")):
        s = d / f"{d.name}.py"
        log = d / "renders" / "render_log.json"
        if s.exists():
            out[d.name] = (s, json.loads(log.read_text()) if log.exists() else {})
    return out


def ran(rec):
    return rec.get("status") == "OK" and (rec.get("n_meshes") or 0) > 0


def rate(k, n):
    return {"k": k, "n": n, "frac": round(k / n, 4) if n else None}


def eval_failures(root, breakdown, inv):
    scripts = load_dir(root)
    kinds = {r["instance"]: r for r in json.loads(breakdown.read_text())["per_instance"]}
    rows = []
    for inst, rec in kinds.items():
        if inst not in scripts:
            continue
        path, log = scripts[inst]
        code = path.read_text()
        fl = failing_lineno(log.get("error"), path.name)
        row = {"instance": inst, "kind": rec["kind"], "domain": rec["domain"], "group": GROUP.get(inst),
               "fingerprint": rec["fingerprint"][:160], "failing_line": fl}
        for tier, attrs in (("strict", False), ("attrs", True)):
            f, perr = check_code(code, attrs, inv)
            row[f"{tier}_n_guarded"] = sum(x["guarded"] for x in f)
            f = [x for x in f if not x["guarded"]]
            row[f"{tier}_flagged"] = bool(f)
            row[f"{tier}_flagged_line"] = fl is not None and any(x["line"] == fl for x in f)
            row[f"{tier}_checks_on_line"] = sorted({x["check"] for x in f if x["line"] == fl})
            row[f"{tier}_n_findings"] = len(f)
            if tier == "strict":
                row["strict_first"] = f[0]["msg"] if f else None
        rows.append(row)
    return rows


def summarize(rows):
    out = {}
    for tier in ("strict", "attrs"):
        t = {"overall": {"flagged": rate(sum(r[f"{tier}_flagged"] for r in rows), len(rows)),
                         "flagged_failing_line": rate(sum(r[f"{tier}_flagged_line"] for r in rows), len(rows))}}
        for key in ("kind", "group", "domain"):
            d = defaultdict(list)
            for r in rows:
                d[r[key]].append(r)
            t[f"by_{key}"] = {k: {"flagged": rate(sum(x[f"{tier}_flagged"] for x in v), len(v)),
                                  "flagged_failing_line": rate(sum(x[f"{tier}_flagged_line"] for x in v), len(v))}
                              for k, v in sorted(d.items(), key=lambda kv: str(kv[0]))}
        t["checks_that_hit_failing_line"] = dict(Counter(c for r in rows for c in r[f"{tier}_checks_on_line"]))
        out[tier] = t
    missed = [r for r in rows if not r["strict_flagged_line"]]
    out["missed_fingerprints_top"] = Counter(re.sub(r"\d+", "N", r["fingerprint"])[:110] for r in missed).most_common(15)
    out["missed_by_kind"] = dict(Counter(r["kind"] for r in missed))
    return out


def eval_ran(scripts_by_name, inv):
    rows = []
    for inst, code in scripts_by_name.items():
        r = {"instance": inst, "group": GROUP.get(inst)}
        for tier, attrs in (("strict", False), ("attrs", True)):
            f, _ = check_code(code, attrs, inv)
            f = [x for x in f if not x["guarded"]]
            r[f"{tier}_flagged"] = bool(f)
            r[f"{tier}_checks"] = sorted({x["check"] for x in f})
            r[f"{tier}_examples"] = [x["msg"] for x in f[:3]]
        rows.append(r)
    res = {}
    for tier in ("strict", "attrs"):
        res[tier] = {"overall": rate(sum(r[f"{tier}_flagged"] for r in rows), len(rows)),
                     "by_group": {g: rate(sum(r[f"{tier}_flagged"] for r in rows if r["group"] == g),
                                          sum(r["group"] == g for r in rows)) for g in ("organic", "manufactured")},
                     "checks": dict(Counter(c for r in rows for c in r[f"{tier}_checks"]))}
    res["strict"]["examples"] = [(r["instance"], r["strict_examples"]) for r in rows if r["strict_flagged"]][:25]
    res["attrs"]["examples"] = [(r["instance"], r["attrs_examples"]) for r in rows
                                if r["attrs_flagged"] and not r["strict_flagged"]][:25]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=PROJECT / "runs" / "_analysis" / "validate_script.json")
    a = ap.parse_args()
    inv = inventory()
    report = {"note": "post hoc / exploratory; checker written after these failures were seen (2026-12-11)",
              "inventory": {"blender_version": inv["blender_version"], "file": "harness/blender_api_inventory_5.0.0.json"},
              "recall": {}, "flag_rate_on_scripts_that_ran": {}, "per_failure": {}}
    a0 = L1 / "snapshots" / "attempt0"
    for name, root, bd in (("g36_attempt0", a0, a0 / "_metrics" / "failure_breakdown.json"),
                           ("g35_replay", REPLAY, REPLAY / "_metrics" / "failure_breakdown.json")):
        rows = eval_failures(root, bd, inv)
        report["recall"][name] = summarize(rows)
        report["per_failure"][name] = rows
    # scripts that ran
    a0_scripts = load_dir(a0)
    ok_a0 = {i: p.read_text() for i, (p, log) in a0_scripts.items() if ran(log)}
    seen = {hashlib.sha1(c.encode()).hexdigest() for c in ok_a0.values()}
    ok_i0 = {}
    for i, (p, log) in load_dir(L1 / "snapshots" / "iter0").items():
        c = p.read_text()
        if ran(log) and hashlib.sha1(c.encode()).hexdigest() not in seen:
            ok_i0[i] = c
    ok_rep = {i: p.read_text() for i, (p, log) in load_dir(REPLAY).items() if ran(log)}
    for name, d in (("g36_attempt0_ran", ok_a0), ("g36_iter0_ran_new_scripts", ok_i0), ("g35_replay_ran", ok_rep)):
        report["flag_rate_on_scripts_that_ran"][name] = eval_ran(d, inv)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=1))
    for name, s in report["recall"].items():
        st, at = s["strict"], s["attrs"]
        print(f"\n== {name}: n={st['overall']['flagged']['n']}  strict flagged {st['overall']['flagged']['frac']}"
              f" (failing line {st['overall']['flagged_failing_line']['frac']})  +attrs {at['overall']['flagged']['frac']}"
              f" (line {at['overall']['flagged_failing_line']['frac']})")
        for k, v in st["by_kind"].items():
            print(f"   {k:13s} n={v['flagged']['n']:3d} strict line {v['flagged_failing_line']['frac']}  "
                  f"+attrs line {at['by_kind'][k]['flagged_failing_line']['frac']}")
        for k, v in st["by_group"].items():
            print(f"   {k:13s} n={v['flagged']['n']:3d} strict line {v['flagged_failing_line']['frac']}  "
                  f"+attrs line {at['by_group'][k]['flagged_failing_line']['frac']}")
    for name, s in report["flag_rate_on_scripts_that_ran"].items():
        print(f"\n== flag rate {name}: strict {s['strict']['overall']}  +attrs {s['attrs']['overall']}")
    print(f"\nwrote {a.out}")


if __name__ == "__main__":
    main()
