"""Sensitivity (post-hoc power) of the pre-registered two-arm ablations. Local only, stdlib only.

    python3 harness/power_analysis.py runs/_analysis/facts_ablation_s1s2.json runs/_analysis/renders_r1_ablation.json \
        [--out runs/_analysis/power.json]

For each primary/secondary metric (samples averaged, all instances) it reports:
- mde_win_frac: the smallest share of non-tied instances on which B must beat A for the two-sided exact sign
  test to reject with 80% power, at the family's first Holm step (alpha / family size, the most lenient one).
  This is what "the test could have detected" means for a sign test, given the observed number of non-ties.
- the 95% bootstrap CI on the mean B - A delta (from the analysis JSON): differences outside it are ruled
  out at roughly the 95% level.
- ref_effect: each arm's own iter0 -> final mean delta (within-arm), so the CI bound can be read as a fraction of
  the effect the judge loop itself produces ("a between-arm difference larger than X% of the loop's own
  effect is ruled out").
This is a sensitivity analysis computed after the fact and labelled as such; it doesn't change any
pre-registered result.
"""

import argparse
import json
from math import comb
from pathlib import Path

POWER = 0.80


def reject_region(n, alpha):
    """Two-sided exact sign test: smallest k such that P(X >= k) + P(X <= n - k) <= alpha under p = 0.5."""
    tail = 0.0
    pmf = [comb(n, i) / 2 ** n for i in range(n + 1)]
    for k in range(n, n // 2, -1):
        tail += pmf[k]
        if 2 * tail > alpha:
            return k + 1
    return None


def power(n, k, q):
    """P(X >= k or X <= n - k) for X ~ Bin(n, q)."""
    if k is None or k > n:
        return 0.0
    pm = lambda i: comb(n, i) * q ** i * (1 - q) ** (n - i)  # noqa: E731
    return sum(pm(i) for i in range(k, n + 1)) + sum(pm(i) for i in range(0, n - k + 1))


def mde(n, alpha):
    k = reject_region(n, alpha)
    if k is None:
        return None
    q = 0.5
    while q < 1.0 and power(n, k, q) < POWER:
        q += 0.0025
    return round(q, 4)


def analyse(path):
    rep = json.loads(Path(path).read_text())
    res, within = rep["samples_averaged"]["all"], rep.get("within_arm_iter0_to_final", {})
    out = {"analysis": str(path), "plan": rep["plan"].get("name", Path(path).stem), "A": rep["A"], "B": rep["B"], "metrics": {}}
    for fam in ("primary", "secondary"):
        k_fam = len(res[fam])
        for m, r in res[fam].items():
            n_nt = r["B_better"] + r["B_worse"]
            ci = r["mean_delta_ci95"]
            ref = {arm: within[arm][fam][m]["mean_delta"] for arm in within if m in within[arm].get(fam, {})}
            bound = max(abs(ci[0]), abs(ci[1])) if ci else None
            out["metrics"][m] = {
                "family": fam, "n": r["n"], "n_nontied": n_nt, "observed_B_win_frac": round(r["B_better"] / n_nt, 3) if n_nt else None,
                "mde_win_frac_80pct": mde(n_nt, 0.05 / k_fam), "alpha_used": round(0.05 / k_fam, 4),
                "mean_delta": r["mean_delta"], "mean_delta_ci95": ci, "ci_abs_bound": bound,
                "ref_within_arm_mean_delta": ref,
                "ci_bound_as_frac_of_ref": {arm: round(bound / abs(v), 2) for arm, v in ref.items() if v and bound is not None},
            }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("analyses", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "runs" / "_analysis" / "power.json")
    a = ap.parse_args()
    outs = [analyse(p) for p in a.analyses]
    a.out.write_text(json.dumps({"power": POWER, "note": "post-hoc sensitivity, not pre-registered", "results": outs}, indent=1))
    for o in outs:
        print(f"\n== {o['plan']}  (B - A)")
        for m, r in o["metrics"].items():
            frac = ", ".join(f"{k} {v:.0%}" for k, v in r["ci_bound_as_frac_of_ref"].items())
            print(f"  {r['family']:9s} {m:22s} non-tied {r['n_nontied']:3d}  observed B wins {r['observed_B_win_frac']}  "
                  f"detectable at 80%: >= {r['mde_win_frac_80pct']} (alpha {r['alpha_used']})  "
                  f"mean d {r['mean_delta']:+.4g} CI {r['mean_delta_ci95']}  "
                  f"CI bound vs loop's own effect: {frac or 'n/a'}")
    print(f"\nwrote {a.out}")


if __name__ == "__main__":
    main()
