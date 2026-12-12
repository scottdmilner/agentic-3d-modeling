"""Paired topology/part-structure comparison: generated outputs vs ground truth (and optionally vs a second run).

Only categories where both sides executed and that are oracle-reliable are paired.

    python harness/topology_report.py --gt runs/<topology_gt> \
        --run single=runs/<replay>/text_to_3D --run vf=runs/<replay>/text_to_3D_visual_feedback_v0

Writes <first run>/_metrics/topology_report.json and prints tables.
"""

import argparse
import json
import statistics as st
from pathlib import Path

HEADLINE = ["penetrating_part_frac", "buried_area_frac", "floating_parts", "floating_area_frac", "n_islands"]
CONTEXT = ["n_parts", "eff_parts", "largest_part_share", "n_part_types", "intersecting_part_frac",
           "self_intersect_face_frac", "cage_quad_ratio", "cage_tri_ratio"]
EPS = {"penetrating_part_frac": 0.05, "buried_area_frac": 0.01, "floating_parts": 0.5, "floating_area_frac": 0.005,
       "n_islands": 0.5}


def load(path):
    return {r["instance"]: r for r in json.loads((Path(path) / "_metrics" / "topology.json").read_text())["per_instance"]}


def ok(r):
    # n_parts=0 records (no mesh, or collapsed zero-area geometry) carry no part-structure fields
    return r and r["status"] == "OK" and r.get("n_parts") is not None and r.get("penetrating_part_frac") is not None


def stats(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return {"n": len(vals), "median": round(st.median(vals), 4), "mean": round(st.mean(vals), 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt", required=True)
    ap.add_argument("--run", action="append", required=True, help="label=path")
    a = ap.parse_args()
    gt = load(a.gt)
    runs = {lab: load(p) for lab, p in (r.split("=", 1) for r in a.run)}
    report = {"gt": a.gt, "runs": dict(r.split("=", 1) for r in a.run), "vs_gt": {}, "vs_first": {}}

    for lab, run in runs.items():
        report["vs_gt"][lab] = {}
        for grp in ("all", "organic", "manufactured"):
            keys = [i for i, r in run.items() if ok(r) and ok(gt.get(i)) and r["reliable"]
                    and (grp == "all" or r["group"] == grp)]
            out = {"n_paired": len(keys)}
            for k in HEADLINE + CONTEXT:
                g, m = [gt[i][k] for i in keys], [run[i][k] for i in keys]
                pairs = [(x, y) for x, y in zip(g, m) if x is not None and y is not None]
                e = EPS.get(k, 0)
                out[k] = {"gt": stats(g), "gen": stats(m),
                          "gen_higher": sum(y > x + e for x, y in pairs),
                          "gen_lower": sum(y < x - e for x, y in pairs)}
            report["vs_gt"][lab][grp] = out
            print(f"\n== {lab} vs GT [{grp}]  n={len(keys)}   (median [mean]; #categories gen higher / lower than GT)")
            for k in HEADLINE + CONTEXT:
                o = out[k]
                if o["gt"] and o["gen"]:
                    print(f"  {k:26s} GT {o['gt']['median']:9.3f} [{o['gt']['mean']:9.3f}]   "
                          f"gen {o['gen']['median']:9.3f} [{o['gen']['mean']:9.3f}]   "
                          f"{o['gen_higher']:3d} / {o['gen_lower']:3d}")
        # examples: worst over-stacking relative to GT
        keys = [i for i, r in run.items() if ok(r) and ok(gt.get(i)) and r["reliable"]]
        worst = sorted(keys, key=lambda i: -(run[i]["penetrating_part_frac"] - gt[i]["penetrating_part_frac"]))[:10]
        report["vs_gt"][lab]["most_overstacked"] = [
            {"instance": i, "gen_pen": run[i]["penetrating_part_frac"], "gt_pen": gt[i]["penetrating_part_frac"],
             "gen_parts": run[i]["n_parts"], "gt_parts": gt[i]["n_parts"]} for i in worst]

    labs = list(runs)
    if len(labs) > 1:
        base = runs[labs[0]]
        for lab in labs[1:]:
            keys = [i for i, r in runs[lab].items() if ok(r) and ok(base.get(i)) and r["reliable"]]
            out = {"n_paired": len(keys)}
            print(f"\n== {lab} vs {labs[0]}  n={len(keys)}")
            for k in HEADLINE:
                pairs = [(base[i][k], runs[lab][i][k]) for i in keys
                         if base[i][k] is not None and runs[lab][i][k] is not None]
                d = [y - x for x, y in pairs]
                e = EPS.get(k, 0)
                out[k] = {"delta": stats(d), "better": sum(x < -e for x in d), "worse": sum(x > e for x in d)}
                if d:
                    print(f"  {k:26s} median Δ {st.median(d):+.4f} mean Δ {st.mean(d):+.4f}  "
                          f"lower(better) {out[k]['better']}  higher(worse) {out[k]['worse']}")
            report["vs_first"][lab] = out

    first = Path(report["runs"][labs[0]])
    (first / "_metrics" / "topology_report.json").write_text(json.dumps(report, indent=2))
    print(f"\nwrote {first / '_metrics' / 'topology_report.json'}")


if __name__ == "__main__":
    main()
