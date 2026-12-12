"""Headline report for a scored run_loop.py run: B0 (attempt0), B1 (iter0), L1 (final iter) side by side.

    python3 harness/report_loop_run.py runs/<id> [--final iter3] [--boot 10000]

Reads runs/<id>/scores/per_instance.csv (harness/score_run.py) and loop_results.json. Writes
runs/<id>/scores/report.{json,md}.

Per condition x group (all / organic / manufactured) x subset (reliable / all categories):
  exec rate; conditional means over executed outputs of cd_trueyaw, cd_yawmin, siglip2(_centered),
  dinov3(_centered), floating_parts, n_islands; cost per instance (cumulative to that stage) and per executed output.
Paired L1 vs iter0 on the instances the judge revised (iters_used > 0, both executed): mean delta with a
percentile-bootstrap 95% CI and an exact two-sided sign test (ties dropped).
"""

import argparse
import csv
import json
import math
import random
import statistics as st
from pathlib import Path

METRICS = ("cd_trueyaw", "cd_yawmin", "siglip2", "dinov3", "siglip2_centered", "dinov3_centered",
           "floating_parts", "n_islands")
LOWER_BETTER = {"cd_trueyaw", "cd_yawmin", "floating_parts", "n_islands"}


def f(x):
    return None if x in ("", None, "None") else float(x)


def boot_ci(d, B, rng):
    if len(d) < 2:
        return None
    ms = sorted(st.mean(rng.choices(d, k=len(d))) for _ in range(B))
    return [round(ms[int(0.025 * B)], 4), round(ms[int(0.975 * B) - 1], 4)]


def sign_test(d):
    pos, neg = sum(x > 0 for x in d), sum(x < 0 for x in d)
    n = pos + neg
    if n == 0:
        return pos, neg, None
    k = min(pos, neg)
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)
    return pos, neg, round(p, 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--final", default=None, help="final L1 stage (default: last iter stage)")
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.run_dir / "scores" / "per_instance.csv")))
    stages = list(dict.fromkeys(r["stage"] for r in rows))
    final = a.final or [s for s in stages if s.startswith("iter")][-1]
    conds = [(lab, s) for lab, s in (("B0 (attempt0)", "attempt0"), ("B1 (iter0)", "iter0"), (f"L1 ({final})", final))
             if s in stages]
    by = {(r["stage"], r["instance"]): r for r in rows}
    loop = json.loads((a.run_dir / "loop_results.json").read_text())

    def agg(stage, group, reliable_only):
        rs = [r for r in rows if r["stage"] == stage and (group == "all" or r["group"] == group)
              and (not reliable_only or r["reliable"] == "True")]
        ok = [r for r in rs if r["exec_ok"] == "True"]
        out = {"n": len(rs), "n_exec": len(ok), "exec_rate": round(len(ok) / len(rs), 4) if rs else None}
        for m in METRICS:
            v = [f(r[m]) for r in ok if f(r[m]) is not None]
            out[m] = round(st.mean(v), 4) if v else None
            out[m + "_n"] = len(v)
        spent = sum(f(r["cum_cost_usd"]) or 0 for r in rs)
        out["cost_total"] = round(spent, 4)
        out["cost_per_inst"] = round(spent / len(rs), 4) if rs else None
        out["cost_per_exec"] = round(spent / len(ok), 4) if ok else None
        return out

    rep = {"run": str(a.run_dir), "final_stage": final, "conditions": {}, "paired_L1_vs_iter0_revised": {}}
    for subset, rel in (("reliable", True), ("all", False)):
        for g in ("all", "organic", "manufactured"):
            for lab, s in conds:
                rep["conditions"].setdefault(subset, {}).setdefault(g, {})[lab] = agg(s, g, rel)

    rng = random.Random(0)
    revised = [n for n, x in loop.items() if (x.get("iters_used") or 0) > 0]
    for subset, rel in (("reliable", True), ("all", False)):
        out = {}
        for g in ("all", "organic", "manufactured"):
            ins = [n for n in revised if by.get(("iter0", n)) and (g == "all" or by[("iter0", n)]["group"] == g)
                   and (not rel or by[("iter0", n)]["reliable"] == "True")
                   and by[("iter0", n)]["exec_ok"] == "True" and by[(final, n)]["exec_ok"] == "True"]
            res = {"n_instances": len(ins)}
            for m in METRICS:
                d = [f(by[(final, n)][m]) - f(by[("iter0", n)][m]) for n in ins
                     if f(by[(final, n)][m]) is not None and f(by[("iter0", n)][m]) is not None]
                pos, neg, p = sign_test(d)
                better = neg if m in LOWER_BETTER else pos
                res[m] = {"n": len(d), "mean_delta": round(st.mean(d), 4) if d else None,
                          "median_delta": round(st.median(d), 4) if d else None, "ci95": boot_ci(d, a.boot, rng),
                          "n_better": better, "n_worse": (pos + neg) - better, "sign_p": p}
            out[g] = res
        rep["paired_L1_vs_iter0_revised"][subset] = out
    rep["n_revised"] = len(revised)
    rep["stop_reasons"] = {}
    for x in loop.values():
        k = x["stop_reason"].split(":")[0]
        rep["stop_reasons"][k] = rep["stop_reasons"].get(k, 0) + 1

    # markdown
    L = [f"# Report: {a.run_dir.name}", "", f"Final L1 stage: `{final}`. Revised by judge: {len(revised)}.",
         f"Stop reasons: {rep['stop_reasons']}", ""]
    cols = ["exec_rate", "cd_trueyaw", "cd_yawmin", "siglip2", "dinov3", "siglip2_centered", "dinov3_centered",
            "floating_parts", "n_islands", "cost_per_inst", "cost_per_exec"]
    for subset in ("reliable", "all"):
        for g in ("all", "organic", "manufactured"):
            L += [f"## {subset} categories, {g}", "", "| cond | n | exec | " + " | ".join(cols[1:]) + " |",
                  "|" + "---|" * (len(cols) + 2)]
            for lab, _ in conds:
                c = rep["conditions"][subset][g][lab]
                L.append(f"| {lab} | {c['n']} | {c['exec_rate']} ({c['n_exec']}) | "
                         + " | ".join(str(c[k]) for k in cols[1:]) + " |")
            L.append("")
    for subset in ("reliable", "all"):
        L += [f"## Paired {final} vs iter0 on judge-revised instances ({subset})", "",
              "| group | metric | n | mean Δ | 95% CI | median Δ | better/worse | sign p |", "|---|---|---|---|---|---|---|---|"]
        for g, res in rep["paired_L1_vs_iter0_revised"][subset].items():
            for m in METRICS:
                r = res[m]
                L.append(f"| {g} | {m} | {r['n']} | {r['mean_delta']} | {r['ci95']} | {r['median_delta']} | "
                         f"{r['n_better']}/{r['n_worse']} | {r['sign_p']} |")
        L.append("")
    (a.run_dir / "scores" / "report.json").write_text(json.dumps(rep, indent=1))
    (a.run_dir / "scores" / "report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
