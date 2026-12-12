"""Free analysis #3 (2026-12-11, post hoc, exploratory): is the OpenRouter route interchangeable with the direct
Gemini API? Local only, no API calls.

    python3 harness/analyze_route_check.py   ->  runs/_analysis/route_check.json

A = direct API: runs/20261209T020459Z_L1_g36flash_212 (attempt0 / iter0), restricted to harness/topology_ladder_60.txt
B = OpenRouter: runs/20261209T192057Z_B1plain_or_ladder60 (same B1 protocol, same prompt, fresh generation)
Both are independent generations, so this tests route + sampling noise together: a null here means the route
effect is not distinguishable from one-sample noise, not that it is zero. Same test as the ablations: exact
McNemar for exec, exact sign test for paired metrics, on instances executed in both.
"""
import csv
import json
from math import comb
from pathlib import Path
import statistics as st

PROJECT = Path(__file__).resolve().parents[1]
RUNS = PROJECT / "runs"
A_RUN, B_RUN = "20261209T020459Z_L1_g36flash_212", "20261209T192057Z_B1plain_or_ladder60"
LIST = PROJECT / "harness" / "topology_ladder_60.txt"
LOWER = {"cd_trueyaw": True, "cd_rot24": True, "dinov3_centered": False, "siglip2_centered": False, "fscore_2_ty": False,
         "floating_parts": True, "n_islands": True, "loop_bad_term_per100": True, "high_valence_frac": True,
         "dinov3_clay": False}


def sign_p(b, w):
    n = b + w
    return None if not n else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, w) + 1)) / 2 ** n)


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load(run, stage):
    rows = {r["instance"]: dict(r) for r in csv.DictReader(open(RUNS / run / "scores" / "per_instance.csv"))
            if r["stage"] == stage}
    ex = RUNS / run / "scores" / "per_instance_extra.csv"
    if ex.exists():
        for r in csv.DictReader(open(ex)):
            if r["stage"] == stage and r["instance"] in rows:
                rows[r["instance"]].update({k: v for k, v in r.items() if not rows[r["instance"]].get(k)})
    return rows


def cost(run, stage):
    """cumulative $ per instance up to and including `stage` (attempt0 -> iter0)."""
    out = {}
    for r in csv.DictReader(open(RUNS / run / "usage.csv")):
        if r["stage"] in (("attempt0",) if stage == "attempt0" else ("attempt0", "iter0")):
            out[r["instance"]] = out.get(r["instance"], 0) + float(r["cost_usd"])
    return out


def main():
    insts = [l.strip() for l in LIST.read_text().splitlines() if l.strip() and not l.startswith("#")]
    rep = {"A": A_RUN + " (direct, restricted to the 60)", "B": B_RUN + " (OpenRouter)", "n": len(insts), "exec": {},
           "paired_iter0": {}, "cost_usd_per_instance": {}}
    for stage in ("attempt0", "iter0"):
        A, B = load(A_RUN, stage), load(B_RUN, stage)
        a = {i: A[i]["exec_ok"] == "True" for i in insts}
        b = {i: B[i]["exec_ok"] == "True" for i in insts}
        g, l_ = sum(b[i] and not a[i] for i in insts), sum(a[i] and not b[i] for i in insts)
        rep["exec"][stage] = {"A": round(sum(a.values()) / len(insts), 4), "B": round(sum(b.values()) / len(insts), 4),
                              "B_gained": g, "B_lost": l_, "p_mcnemar": sign_p(g, l_), "agree": sum(a[i] == b[i] for i in insts)}
        ca, cb = cost(A_RUN, stage), cost(B_RUN, stage)
        rep["cost_usd_per_instance"][stage] = {"A": round(st.mean(ca[i] for i in insts), 4),
                                               "B": round(st.mean(cb[i] for i in insts), 4)}
    A, B = load(A_RUN, "iter0"), load(B_RUN, "iter0")
    both = [i for i in insts if A[i]["exec_ok"] == "True" and B[i]["exec_ok"] == "True"]
    for m, lower in LOWER.items():
        d = [fnum(B[i].get(m)) - fnum(A[i].get(m)) for i in both if fnum(A[i].get(m)) is not None and fnum(B[i].get(m)) is not None]
        better = sum((x < 0) if lower else (x > 0) for x in d)
        worse = sum((x > 0) if lower else (x < 0) for x in d)
        rep["paired_iter0"][m] = {"n": len(d), "B_better": better, "B_worse": worse, "p_sign": sign_p(better, worse),
                                  "median_A": round(st.median(fnum(A[i][m]) for i in both if fnum(A[i].get(m)) is not None), 5) if d else None,
                                  "median_B": round(st.median(fnum(B[i][m]) for i in both if fnum(B[i].get(m)) is not None), 5) if d else None}
    dst = RUNS / "_analysis" / "route_check.json"
    dst.write_text(json.dumps(rep, indent=1))
    for s, e in rep["exec"].items():
        print(f"exec {s:8s} direct {e['A']:.3f}  OpenRouter {e['B']:.3f}  OR gained/lost {e['B_gained']}/{e['B_lost']}  "
              f"p {e['p_mcnemar']:.3g}  agree {e['agree']}/{len(insts)}")
    print("cost $/inst:", rep["cost_usd_per_instance"])
    print(f"paired at iter0, executed in both (n={len(both)}), OpenRouter better/worse:")
    for m, r in rep["paired_iter0"].items():
        if r["n"]:
            print(f"  {m:22s} {r['B_better']:2d}/{r['B_worse']:2d}  p {r['p_sign']:.3g}  median direct {r['median_A']}  OR {r['median_B']}  (n={r['n']})")
        else:
            print(f"  {m:22s} not available in both runs")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
