"""Held-out evaluation of harness/validate_script.py (2026-12-11). Local, no API calls, no Blender.

    python3 harness/eval_validate_script_heldout.py   ->  runs/_analysis/validate_script_heldout.json

validate_script.py was written and tuned while looking at the failures in eval_validate_script.py's two datasets
(L1_212 attempt0, 3.5 Flash replay), so those recall numbers are optimistic. These datasets were NOT looked at
while building it: the first attempts of B1+apiref and B1+T3 (same model, same 212 prompts, different creator
prompts). The checker is used frozen: its sha256 (and the inventory's) is recorded, and it was not edited after
this evaluation was set up. Scripts byte-identical to any script in the tuning sets are dropped.
Same definitions as eval_validate_script.py: only unguarded findings count; "flagged_failing_line" = a finding on
the traceback's failing line. Flag rate on the held-out runs' scripts that ran (attempt0, plus iter0 scripts not
already in attempt0) is the held-out false-positive rate.
Caveat: B1+T3 snapshots start with the one-line helper preamble; line numbers in tracebacks and findings both
refer to the snapshot file, so they stay consistent.
"""
import hashlib
import json
from pathlib import Path

from eval_validate_script import L1, PROJECT, REPLAY, eval_failures, eval_ran, load_dir, ran, summarize
from validate_script import inventory

HELDOUT = {"apiref_attempt0": PROJECT / "runs" / "20261209T140746Z_B1apiref_g36flash_212",
           "t3_attempt0": PROJECT / "runs" / "20261209T163105Z_B1T3_g36flash_212"}


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def h(code):
    return hashlib.sha1(code.encode()).hexdigest()


def main():
    inv = inventory()
    tuning = set()
    for root in (L1 / "snapshots" / "attempt0", L1 / "snapshots" / "iter0", REPLAY):
        tuning |= {h(p.read_text()) for p, _ in load_dir(root).values()}
    report = {"note": __doc__.strip().splitlines()[0] + " Held-out: not seen while building the checker.",
              "frozen": {"validate_script.py_sha256": sha_file(PROJECT / "harness" / "validate_script.py"),
                         "inventory_sha256": sha_file(PROJECT / "harness" / "blender_api_inventory_5.0.0.json")},
              "recall": {}, "flag_rate_on_scripts_that_ran": {}, "dropped_as_duplicates_of_tuning": {}, "per_failure": {}}
    pooled = []
    for name, run in HELDOUT.items():
        a0 = run / "snapshots" / "attempt0"
        scripts = load_dir(a0)
        dup = {i for i, (p, _) in scripts.items() if h(p.read_text()) in tuning}
        rows = [r for r in eval_failures(a0, a0 / "_metrics" / "failure_breakdown.json", inv) if r["instance"] not in dup]
        report["dropped_as_duplicates_of_tuning"][name] = sorted(dup)
        report["recall"][name] = summarize(rows)
        report["per_failure"][name] = rows
        pooled += rows
        ok = {i: p.read_text() for i, (p, log) in scripts.items() if ran(log) and i not in dup}
        seen = {h(c) for c in ok.values()}
        for i, (p, log) in load_dir(run / "snapshots" / "iter0").items():
            c = p.read_text()
            if ran(log) and h(c) not in seen and h(c) not in tuning:
                ok[f"{i}@iter0"] = c
        report["flag_rate_on_scripts_that_ran"][name] = eval_ran(ok, inv)
    report["recall"]["pooled_heldout"] = summarize(pooled)
    dst = PROJECT / "runs" / "_analysis" / "validate_script_heldout.json"
    dst.write_text(json.dumps(report, indent=1))
    for name, s in report["recall"].items():
        st_ = s["strict"]
        o = st_["overall"]
        print(f"\n== {name}: n={o['flagged']['n']}  flagged {o['flagged']['k']} ({o['flagged']['frac']})  "
              f"failing line {o['flagged_failing_line']['k']} ({o['flagged_failing_line']['frac']})  "
              f"+attrs line {s['attrs']['overall']['flagged_failing_line']['frac']}")
        for k, v in st_["by_kind"].items():
            print(f"   {k:13s} line {v['flagged_failing_line']['k']}/{v['flagged_failing_line']['n']}")
        for k, v in st_["by_group"].items():
            print(f"   {k:13s} line {v['flagged_failing_line']['k']}/{v['flagged_failing_line']['n']}")
        print("   missed top:", s["missed_fingerprints_top"][:5])
    for name, s in report["flag_rate_on_scripts_that_ran"].items():
        print(f"\n== flag rate on scripts that ran, {name}: strict {s['strict']['overall']}  +attrs {s['attrs']['overall']}")
        if s["strict"]["examples"]:
            print("   examples:", s["strict"]["examples"][:5])
    print(f"\ndropped as duplicates of tuning scripts: { {k: len(v) for k, v in report['dropped_as_duplicates_of_tuning'].items()} }")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
