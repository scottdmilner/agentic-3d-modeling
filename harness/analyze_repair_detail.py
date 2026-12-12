"""Free analysis #2 (2026-12-11, post hoc, exploratory): does the topology repair (ladder rung 4,
runs/20261209T192057Z_B1topofacts_or_ladder60_init) lose detail? Local only, no API calls.

    python3 harness/analyze_repair_detail.py   ->  runs/_analysis/repair_detail.json

Rung 4 keeps a revision only if its own bad loop terminations drop, so it can "win" by simplifying (PAPER_NOTES §3:
FruitPineapple's scales, Fish). Aggregate cd/F@2%/dinov3_clay were flat. Here, on the instances whose final script
differs from iter0, we look at metrics that should react to lost detail:
  recall_1_ty / fscore_1_ty   GT surface covered within 1% of the bbox diagonal (fine detail);
  dinov3_clay                 material-independent image similarity;
  normal_consistency_ty       surface orientation agreement;
  face ratio                  modeled faces final / iter0 (loop's own topology facts, Subdivision off).
Reports paired sign tests iter0 -> iter2 and the share of instances crossing fixed "detail loss" thresholds
(chosen before looking at this run's per-instance values: F@1% drop >= 0.05, dinov3_clay drop >= 0.05,
face ratio < 0.5), plus the worst cases for the gallery.
"""
import csv
import json
from math import comb
from pathlib import Path
import statistics as st

PROJECT = Path(__file__).resolve().parents[1]
RUN = PROJECT / "runs" / "20261209T192057Z_B1topofacts_or_ladder60_init"
SRC = PROJECT / "runs" / "20261209T020459Z_L1_g36flash_212"   # its --init-from source
METRICS = {"loop_bad_term_per100": -1, "cd_trueyaw": -1, "fscore_2_ty": 1, "fscore_1_ty": 1, "recall_1_ty": 1,
           "precision_1_ty": 1, "normal_consistency_ty": 1, "dinov3_clay": 1, "dinov3_centered": 1}
THRESH = {"fscore_1_drop": 0.05, "dinov3_clay_drop": 0.05, "face_ratio_below": 0.5}


def sign_p(b, w):
    n = b + w
    return None if not n else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, w) + 1)) / 2 ** n)


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load(stage):
    rows = {r["instance"]: dict(r) for r in csv.DictReader(open(RUN / "scores" / "per_instance.csv"))
            if r["stage"] == stage}
    for r in csv.DictReader(open(RUN / "scores" / "per_instance_extra.csv")):
        if r["stage"] == stage and r["instance"] in rows:
            rows[r["instance"]].update({k: v for k, v in r.items() if k not in rows[r["instance"]]})
    if stage == "iter0":   # iter0 is inherited (--init-from): fill metrics this run didn't compute (dinov3_clay)
        for r in csv.DictReader(open(SRC / "scores" / "per_instance_extra.csv")):
            i = r["instance"]
            if r["stage"] == "iter0" and i in rows and _same_script(i):
                for k, v in r.items():
                    if not rows[i].get(k) and v:
                        rows[i][k] = v
    return rows


def _same_script(i):
    p = lambda run: run / "snapshots" / "iter0" / i / f"{i}.py"  # noqa: E731
    return p(RUN).exists() and p(SRC).exists() and p(RUN).read_bytes() == p(SRC).read_bytes()


def faces(inst):
    """modeled faces at iter0 (first measurement) and of the last kept revision."""
    d = RUN / "loop" / inst
    first = d / "iter1.topology_facts.json"
    if not first.exists():
        return None, None
    f0 = (json.loads(first.read_text()).get("instance") or {}).get("modeled_faces")
    last = f0
    for k in (1, 2):
        p = d / f"iter{k}.revision_topology.json"
        if p.exists():
            r = json.loads(p.read_text())
            if r.get("kept"):
                last = ((r.get("facts") or {}).get("instance") or {}).get("modeled_faces")
    return f0, last


def main():
    a, b = load("iter0"), load("iter2")
    script = lambda st_, i: (RUN / "snapshots" / st_ / i / f"{i}.py").read_text()  # noqa: E731
    revised = sorted(i for i in a if a[i]["exec_ok"] == "True" and i in b and script("iter0", i) != script("iter2", i))
    tests = {}
    for m, sgn in METRICS.items():
        d = [(fnum(b[i].get(m)) - fnum(a[i].get(m))) for i in revised
             if fnum(a[i].get(m)) is not None and fnum(b[i].get(m)) is not None]
        better = sum(x * sgn > 0 for x in d)
        worse = sum(x * sgn < 0 for x in d)
        tests[m] = {"n": len(d), "better": better, "worse": worse, "p_sign": sign_p(better, worse),
                    "mean_delta": round(st.mean(d), 5) if d else None, "median_delta": round(st.median(d), 5) if d else None}
    per = []
    for i in revised:
        f0, f1 = faces(i)
        g = lambda m, r: fnum(r[i].get(m))  # noqa: E731
        per.append({"instance": i, "group": a[i]["group"], "faces_iter0": f0, "faces_final": f1,
                    "face_ratio": round(f1 / f0, 3) if f0 and f1 else None,
                    **{f"d_{m}": (round(g(m, b) - g(m, a), 4) if g(m, a) is not None and g(m, b) is not None else None)
                       for m in METRICS}})
    flags = {
        "fscore_1_drop": [p["instance"] for p in per if (p["d_fscore_1_ty"] or 0) <= -THRESH["fscore_1_drop"]],
        "dinov3_clay_drop": [p["instance"] for p in per if (p["d_dinov3_clay"] or 0) <= -THRESH["dinov3_clay_drop"]],
        "face_ratio_below": [p["instance"] for p in per if p["face_ratio"] is not None and p["face_ratio"] < THRESH["face_ratio_below"]],
    }
    any_flag = sorted(set().union(*flags.values()))
    gains = {"fscore_1_gain": [p["instance"] for p in per if (p["d_fscore_1_ty"] or 0) >= THRESH["fscore_1_drop"]],
             "dinov3_clay_gain": [p["instance"] for p in per if (p["d_dinov3_clay"] or 0) >= THRESH["dinov3_clay_drop"]]}
    ratios = [p["face_ratio"] for p in per if p["face_ratio"] is not None]
    report = {"run": RUN.name, "stage_compare": "iter0 -> iter2", "n_revised": len(revised), "thresholds": THRESH,
              "paired_tests": tests, "flags": flags, "n_any_detail_loss_flag": len(any_flag),
              "symmetric_gain_counts": {k: len(v) for k, v in gains.items()},
              "face_ratio": {"median": st.median(ratios) if ratios else None, "min": min(ratios) if ratios else None,
                             "max": max(ratios) if ratios else None, "n": len(ratios)},
              "worst_by_dinov3_clay": sorted(per, key=lambda p: p["d_dinov3_clay"] if p["d_dinov3_clay"] is not None else 0)[:8],
              "worst_by_fscore_1": sorted(per, key=lambda p: p["d_fscore_1_ty"] if p["d_fscore_1_ty"] is not None else 0)[:8],
              "per_instance": per}
    dst = PROJECT / "runs" / "_analysis" / "repair_detail.json"
    dst.write_text(json.dumps(report, indent=1))
    print(f"{RUN.name}: {len(revised)} instances with a kept revision (iter0 -> iter2)")
    for m, t in tests.items():
        print(f"  {m:24s} better/worse {t['better']:2d}/{t['worse']:2d}  p {t['p_sign'] if t['p_sign'] is None else round(t['p_sign'], 4)}"
              f"  mean d {t['mean_delta']}  median d {t['median_delta']}")
    print(f"  face ratio final/iter0: {report['face_ratio']}")
    for k, v in flags.items():
        print(f"  flag {k}: {len(v)}  {v}")
    print(f"  any flag: {len(any_flag)}/{len(revised)}; symmetric gains {report['symmetric_gain_counts']}")
    print("  worst dinov3_clay:", [(p["instance"], p["d_dinov3_clay"], p["face_ratio"]) for p in report["worst_by_dinov3_clay"][:5]])
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
