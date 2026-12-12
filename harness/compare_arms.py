"""Paired comparison of two scored runs of the same instances (e.g. L1 vs an --init-from ablation).
Local only, no API calls.

    python3 harness/compare_arms.py runs/<A> runs/<B> [--stage-a iter3] [--stage-b iter3] [--out path.json]

For every instance that executed at the chosen stage in BOTH runs, takes B - A for each metric and reports
mean/median delta, B-better/B-worse counts and a two-sided sign test (ties dropped), overall, by
organic/manufactured, on the reliable subset, and on instances revised in at least one arm (script at the
final stage differs from iter0). Also reports defect means per arm and whether the arms share iter0
(byte-identical scripts), which `--init-from` guarantees.
"""

import argparse
import csv
import hashlib
import json
import statistics as st
from math import comb
from pathlib import Path

METRICS = ["cd_trueyaw", "cd_rot24", "cd_yawmin", "siglip2", "dinov3", "siglip2_centered", "dinov3_centered",
           "floating_parts", "n_islands", "penetrating_part_frac", "buried_area_frac", "n_parts"]
LOWER_BETTER = {"cd_trueyaw", "cd_rot24", "cd_yawmin", "floating_parts", "n_islands", "penetrating_part_frac",
                "buried_area_frac"}


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def sign_p(b, w):
    n = b + w
    if not n:
        return None
    k = min(b, w)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def load(run, stage):
    return {r["instance"]: r for r in csv.DictReader(open(run / "scores" / "per_instance.csv"))
            if r["stage"] == stage}


def h(run, stage, inst):
    p = run / "snapshots" / stage / inst / f"{inst}.py"
    return hashlib.sha1(p.read_bytes()).hexdigest() if p.exists() else None


def compare(A, B, insts):
    res = {"n_instances": len(insts)}
    for m in METRICS:
        d = [(f(B[i][m]) - f(A[i][m])) for i in insts if f(A[i][m]) is not None and f(B[i][m]) is not None]
        if not d:
            continue
        lb = m in LOWER_BETTER
        better = sum((x < 0) if lb else (x > 0) for x in d)
        worse = sum((x > 0) if lb else (x < 0) for x in d)
        a_vals = [f(A[i][m]) for i in insts if f(A[i][m]) is not None]
        b_vals = [f(B[i][m]) for i in insts if f(B[i][m]) is not None]
        res[m] = {"n": len(d), "mean_A": round(st.mean(a_vals), 5), "mean_B": round(st.mean(b_vals), 5),
                  "mean_delta": round(st.mean(d), 5), "median_delta": round(st.median(d), 5),
                  "B_better": better, "B_worse": worse, "ties": len(d) - better - worse,
                  "sign_p": sign_p(better, worse)}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_a", type=Path)
    ap.add_argument("run_b", type=Path)
    ap.add_argument("--stage-a", default="iter3")
    ap.add_argument("--stage-b", default="iter3")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    ra, rb = a.run_a.resolve(), a.run_b.resolve()
    A, B = load(ra, a.stage_a), load(rb, a.stage_b)
    both = sorted(i for i in A if i in B and A[i]["exec_ok"] == "True" and B[i]["exec_ok"] == "True")
    shared0 = sum(h(ra, "iter0", i) == h(rb, "iter0", i) for i in both)
    rev = lambda run, st_, i: h(run, "iter0", i) != h(run, st_, i)  # noqa: E731
    revised = [i for i in both if rev(ra, a.stage_a, i) or rev(rb, a.stage_b, i)]
    out = {"A": f"{ra.name}:{a.stage_a}", "B": f"{rb.name}:{a.stage_b}", "delta": "B - A",
           "n_executed_both": len(both), "n_iter0_identical": shared0,
           "n_revised_A": sum(rev(ra, a.stage_a, i) for i in both),
           "n_revised_B": sum(rev(rb, a.stage_b, i) for i in both),
           "all": compare(A, B, both),
           "revised_in_either": compare(A, B, revised),
           "reliable": compare(A, B, [i for i in both if A[i]["reliable"] == "True"])}
    for g in ("organic", "manufactured"):
        out[g] = compare(A, B, [i for i in both if A[i]["group"] == g])
    dst = a.out or (rb / "scores" / f"compare_vs_{ra.name}.json")
    dst.write_text(json.dumps(out, indent=1))

    print(f"A = {out['A']}\nB = {out['B']}  (deltas are B - A)")
    print(f"executed in both: {len(both)}; iter0 identical: {shared0}; revised: A {out['n_revised_A']}, "
          f"B {out['n_revised_B']}, either {len(revised)}")
    for sub in ("all", "revised_in_either", "organic", "manufactured"):
        print(f"-- {sub} (n={out[sub]['n_instances']})")
        for m in METRICS:
            v = out[sub].get(m)
            if v:
                print(f"   {m:20s} A {v['mean_A']:8.4f}  B {v['mean_B']:8.4f}  mean d {v['mean_delta']:+.4f}  "
                      f"med d {v['median_delta']:+.4f}  B better/worse/tie {v['B_better']}/{v['B_worse']}/{v['ties']}"
                      f"  p={v['sign_p']:.3g}" if v['sign_p'] is not None else f"   {m}: all ties")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
