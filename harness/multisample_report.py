"""Repeated-sample comparison of B0 / B1 / L1 on a fixed instance set (several scored run_loop.py runs).

    python3 harness/multisample_report.py --out runs/<id>/scores/multisample.json runs/<s1> runs/<s2> ...

B0 = first attempt (attempt0 stage if present; else exec status of the loop's first attempt from
loop_results.json, shape metrics unavailable), B1 = iter0, L1 = last iter stage.
Per sample: exec rate and conditional means. Across samples: per-instance mean over samples, then paired
L1 - B1 over instances executed at both stages (bootstrap CI over instances, sign test).
"""

import argparse
import csv
import json
import random
import statistics as st
from pathlib import Path

from report_loop_run import METRICS, LOWER_BETTER, boot_ci, f, sign_test


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    per_sample, paired = {}, {}
    for run in a.runs:
        rows = list(csv.DictReader(open(run / "scores" / "per_instance.csv")))
        stages = list(dict.fromkeys(r["stage"] for r in rows))
        final = [s for s in stages if s.startswith("iter")][-1]
        by = {(r["stage"], r["instance"]): r for r in rows}
        insts = sorted({r["instance"] for r in rows})
        loop = json.loads((run / "loop_results.json").read_text())
        res = {}
        for lab, s in (("B0", "attempt0"), ("B1", "iter0"), ("L1", final)):
            if s in stages:
                ok = [i for i in insts if by[(s, i)]["exec_ok"] == "True"]
                d = {"exec": round(len(ok) / len(insts), 3)}
                for m in METRICS:
                    v = [f(by[(s, i)][m]) for i in ok if f(by[(s, i)][m]) is not None]
                    d[m] = round(st.mean(v), 4) if v else None
                    d[m + "_median"] = round(st.median(v), 4) if v else None
            else:  # first-attempt exec from the loop's own record (oracle agreement checked on the 212 run)
                d = {"exec": round(sum((loop[i].get("iter0_attempts") or [{}])[0].get("status") == "OK"
                                       for i in insts) / len(insts), 3), "note": "loop oracle; no shape metrics"}
            res[lab] = d
        res["n_revised"] = sum((loop[i].get("iters_used") or 0) > 0 for i in insts)
        per_sample[run.name] = res
        for i in insts:
            if by[("iter0", i)]["exec_ok"] == "True" and by[(final, i)]["exec_ok"] == "True":
                for m in METRICS:
                    x, y = f(by[("iter0", i)][m]), f(by[(final, i)][m])
                    if x is not None and y is not None:
                        paired.setdefault(m, {}).setdefault(i, []).append(y - x)
    rng = random.Random(0)
    pooled = {}
    for m, d in paired.items():
        v = [st.mean(x) for x in d.values()]  # per-instance mean delta over samples
        pos, neg, p = sign_test(v)
        better = neg if m in LOWER_BETTER else pos
        pooled[m] = {"n_instances": len(v), "mean_delta": round(st.mean(v), 4), "ci95": boot_ci(v, 10000, rng),
                     "n_better": better, "n_worse": pos + neg - better, "sign_p": p}
    out = {"runs": [str(r) for r in a.runs], "per_sample": per_sample,
           "paired_L1_minus_B1_per_instance_mean": pooled}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
