"""Judge calibration: do the loop judge's scores and its done/revise decision track the ground-truth metrics
the judge never sees? Local only, no API calls, standard library only.

    python3 harness/judge_calibration.py runs/<loop run> [more runs...] [--out runs/_analysis/judge_calibration.json]

For every judge verdict (loop/<inst>/iter<k>.verdict.json), the judged script is the one at stage iter<k-1>
(the loop renders the current good script, then the judge reviews it). Its GT metrics come from
scores/per_instance.csv at that stage. Per run, and pooled over runs:
  1. Round-1 score validity: Spearman rho between each judge score (prompt_match, completeness, proportion,
     connectivity, detail, and their mean) and cd_trueyaw / dinov3_centered / siglip2_centered /
     floating_parts across instances, at round 1 (every executed instance gets exactly one round-1 verdict).
  2. Decision validity: at round 1, do accepted (done=true) instances have better GT metrics than the ones
     sent back? Medians per group, the difference, and a Mann-Whitney U test (normal approximation,
     tie-corrected, two-sided).
  3. Change validity: for revisions the judge reviewed again (round k -> k+1, k >= 1), Spearman rho between
     the change in the judge's mean score and the change in each GT metric.
Signs: cd_trueyaw and floating_parts are lower-is-better, so a well-calibrated judge has NEGATIVE rho with
them and POSITIVE rho with the image metrics.
"""

import argparse
import csv
import json
import math
import statistics as st
from pathlib import Path

DIMS = ["prompt_match", "completeness", "proportion", "connectivity", "detail"]
GT = ["cd_trueyaw", "dinov3_centered", "siglip2_centered", "floating_parts"]
LOWER_BETTER = {"cd_trueyaw", "floating_parts"}


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y):
    pairs = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    if len(pairs) < 5:
        return None
    rx, ry = ranks([p[0] for p in pairs]), ranks([p[1] for p in pairs])
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    if not den:
        return None
    rho = num / den
    n = len(pairs)
    # two-sided p via t approximation
    t = rho * math.sqrt((n - 2) / max(1e-12, 1 - rho ** 2))
    p = 2 * (1 - _t_cdf(abs(t), n - 2))
    return {"rho": round(rho, 3), "n": n, "p": round(p, 4)}


def _t_cdf(t, df):
    # regularized incomplete beta via continued fraction (Numerical Recipes betacf); adequate for p-values
    x = df / (df + t * t)
    return 1 - 0.5 * _betainc(df / 2, 0.5, x)


def _betainc(a, b, x):
    if x <= 0 or x >= 1:
        return 0.0 if x <= 0 else 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def _betacf(a, b, x, iters=200, eps=3e-14):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-30 else 1e-30)
    h = d
    for m in range(1, iters + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > 1e-30 else 1e-30)
        c = 1 + aa / c if abs(1 + aa / c) > 1e-30 else 1e-30
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > 1e-30 else 1e-30)
        c = 1 + aa / c if abs(1 + aa / c) > 1e-30 else 1e-30
        de = d * c
        h *= de
        if abs(de - 1) < eps:
            break
    return h


def mann_whitney(x, y):
    x, y = [v for v in x if v is not None], [v for v in y if v is not None]
    n1, n2 = len(x), len(y)
    if n1 < 3 or n2 < 3:
        return None
    allv = x + y
    r = ranks(allv)
    r1 = sum(r[:n1])
    u1 = r1 - n1 * (n1 + 1) / 2
    n = n1 + n2
    counts = {}
    for v in allv:
        counts[v] = counts.get(v, 0) + 1
    tie = sum(c ** 3 - c for c in counts.values())
    var = n1 * n2 / 12 * ((n + 1) - tie / (n * (n - 1)))
    if var <= 0:
        return None
    z = (u1 - n1 * n2 / 2) / math.sqrt(var)
    p = math.erfc(abs(z) / math.sqrt(2))
    return {"U": u1, "z": round(z, 3), "p": round(p, 4), "n_accept": n1, "n_revise": n2}


def collect(run):
    rows = {(r["stage"], r["instance"]): r for r in csv.DictReader(open(run / "scores" / "per_instance.csv"))}
    recs = []
    for vf in sorted((run / "loop").glob("*/iter*.verdict.json")):
        inst, k = vf.parent.name, int(vf.name.split(".")[0][4:])
        v = json.loads(vf.read_text())
        sc = v.get("scores") or {}
        row = rows.get((f"iter{k - 1}", inst))
        if not row or row.get("exec_ok") != "True" or v.get("parse_error"):
            continue
        dims = {d: fnum(sc.get(d)) for d in DIMS}
        vals = [x for x in dims.values() if x is not None]
        recs.append({"run": run.name, "inst": inst, "round": k, "done": bool(v.get("done")), **dims,
                     "mean_score": st.mean(vals) if vals else None,
                     **{g: fnum(row.get(g)) for g in GT}, "group": row.get("group")})
    return recs


def analyze(recs):
    r1 = [r for r in recs if r["round"] == 1]
    out = {"n_round1": len(r1), "accept_rate_round1": round(sum(r["done"] for r in r1) / len(r1), 4) if r1 else None}
    out["score_validity_round1"] = {d: {g: spearman([r[d] for r in r1], [r[g] for r in r1]) for g in GT}
                                    for d in DIMS + ["mean_score"]}
    acc, rev = [r for r in r1 if r["done"]], [r for r in r1 if not r["done"]]
    dec = {}
    for g in GT:
        a, b = [r[g] for r in acc if r[g] is not None], [r[g] for r in rev if r[g] is not None]
        dec[g] = {"median_accepted": round(st.median(a), 5) if a else None,
                  "median_sent_back": round(st.median(b), 5) if b else None,
                  "accepted_better": (None if not (a and b) else
                                      (st.median(a) < st.median(b)) if g in LOWER_BETTER else (st.median(a) > st.median(b))),
                  "mann_whitney": mann_whitney(a, b)}
    out["decision_validity_round1"] = dec
    by = {}
    for r in recs:
        by.setdefault((r["run"], r["inst"]), {})[r["round"]] = r
    chg = {g: ([], []) for g in GT}
    for rounds in by.values():
        for k in sorted(rounds):
            if k + 1 in rounds and rounds[k]["mean_score"] is not None and rounds[k + 1]["mean_score"] is not None:
                for g in GT:
                    if rounds[k][g] is not None and rounds[k + 1][g] is not None:
                        chg[g][0].append(rounds[k + 1]["mean_score"] - rounds[k]["mean_score"])
                        chg[g][1].append(rounds[k + 1][g] - rounds[k][g])
    out["change_validity"] = {g: spearman(*chg[g]) for g in GT}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=Path, nargs="+")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "runs" / "_analysis" / "judge_calibration.json")
    a = ap.parse_args()
    allrecs, report = [], {"runs": {}}
    for run in a.runs:
        recs = collect(run.resolve())
        allrecs += recs
        report["runs"][run.name] = analyze(recs)
    report["pooled"] = analyze(allrecs)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=1))
    P = report["pooled"]
    print(f"pooled over {len(a.runs)} runs: {P['n_round1']} round-1 verdicts, accept rate {P['accept_rate_round1']}")
    print("round-1 Spearman rho (judge score vs GT; good = negative for cd/floating, positive for images):")
    for d in DIMS + ["mean_score"]:
        print(f"  {d:13s} " + "  ".join(f"{g}={v['rho']:+.2f}(p={v['p']:.2g})" if v else f"{g}=n/a"
                                        for g, v in P["score_validity_round1"][d].items()))
    print("round-1 decision: GT medians accepted vs sent back:")
    for g, v in P["decision_validity_round1"].items():
        mw = v["mann_whitney"] or {}
        print(f"  {g:17s} accepted {v['median_accepted']}  sent back {v['median_sent_back']}  "
              f"accepted better: {v['accepted_better']}  MW p={mw.get('p')}  (n {mw.get('n_accept')}/{mw.get('n_revise')})")
    print("round k -> k+1: rho(change in judge mean score, change in GT):",
          {g: (v["rho"], v["n"], v["p"]) if v else None for g, v in P["change_validity"].items()})
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
