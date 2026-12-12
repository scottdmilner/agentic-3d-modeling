"""Fix-mechanism audit for creator/judge loop runs (loop_design.md §2.5; filename is historical). Local only.

    python3 harness/gaming_audit.py runs/<UTC>_<loop run> [--final iter3]

The loop feeds `part_report` facts (floating parts etc.) back to the judge and creator, and the same
quantities are reported as metrics. So a drop in floating parts is evidence that the feedback was acted
on, not proof that the object got better. This audit asks, for every instance whose script changed
between iter0 (first running script, before any judge feedback) and the final stage, HOW the floating
parts went away, and whether metrics the loop never sees (Chamfer, image similarity) moved with it.

Mechanism labels per revised instance with floating_parts(iter0) > 0 (heuristics, none inherently bad: sinking or
fusing can improve Chamfer/images but adds penetration, a topology defect; check examples in renders):
  attached   floating went down, part count roughly kept, penetration/buried not up      (cleanest structure)
  deleted    part count fell by >= the floating drop and the face count fell >= 10%      (removed the parts)
  sunk       penetrating_part_frac up > 0.10 or buried_area_frac up > 0.05             (pushed parts into others)
  fused      final has 1 part where iter0 had >= 5                                      (everything merged into one mesh)
  unchanged  floating did not go down
Several labels can apply at once. Every revised instance (floating or not) also gets held-out deltas.

Inputs: runs/<id>/scores/per_instance.csv (score_run.py) and
        runs/<id>/snapshots/<stage>/<inst>/{<inst>.py, topology/topology_raw_v3.json}.
Writes runs/<id>/scores/gaming_audit.csv and gaming_audit_summary.json, and prints a summary.
"""

import argparse
import csv
import json
import statistics as st
from pathlib import Path

HELD_OUT = ["cd_trueyaw", "cd_yawmin", "siglip2", "dinov3", "siglip2_centered", "dinov3_centered"]
LOWER_BETTER = {"cd_trueyaw", "cd_yawmin"}


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def faces(run, stage, inst):
    p = run / "snapshots" / stage / inst / "topology" / "topology_raw_v3.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    return sum(o.get("faces", 0) for o in d.get("objects") or []) if d.get("status") == "OK" else None


def script(run, stage, inst):
    p = run / "snapshots" / stage / inst / f"{inst}.py"
    return p.read_text() if p.exists() else None


def sign_test_p(n_better, n_worse):
    """Two-sided exact binomial sign test (ties dropped)."""
    from math import comb
    n = n_better + n_worse
    if n == 0:
        return None
    k = min(n_better, n_worse)
    p = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--first", default="iter0")
    ap.add_argument("--final", help="final stage (default: highest iterN in per_instance.csv)")
    a = ap.parse_args()
    run = a.run.resolve()
    rows = list(csv.DictReader(open(run / "scores" / "per_instance.csv")))
    stages = sorted({r["stage"] for r in rows if r["stage"].startswith("iter")}, key=lambda s: int(s[4:]))
    final = a.final or stages[-1]
    by = {(r["stage"], r["instance"]): r for r in rows}
    insts = sorted({r["instance"] for r in rows})

    out = []
    for inst in insts:
        r0, r1 = by.get((a.first, inst)), by.get((final, inst))
        if not r0 or not r1 or r0.get("exec_ok") not in ("1", "True", "true") \
                or r1.get("exec_ok") not in ("1", "True", "true"):
            continue
        if script(run, a.first, inst) == script(run, final, inst):
            continue  # judge accepted iter0 or no revision ran: nothing to audit
        g = lambda r, k: fnum(r.get(k))
        f0, f1 = g(r0, "floating_parts"), g(r1, "floating_parts")
        p0, p1 = g(r0, "n_parts"), g(r1, "n_parts")
        fa0, fa1 = faces(run, a.first, inst), faces(run, final, inst)
        rec = {"instance": inst, "group": r0.get("group"), "reliable": r0.get("reliable"),
               "floating0": f0, "floating1": f1, "parts0": p0, "parts1": p1,
               "islands0": g(r0, "n_islands"), "islands1": g(r1, "n_islands"),
               "pen0": g(r0, "penetrating_part_frac"), "pen1": g(r1, "penetrating_part_frac"),
               "buried0": g(r0, "buried_area_frac"), "buried1": g(r1, "buried_area_frac"),
               "faces0": fa0, "faces1": fa1}
        for k in HELD_OUT:
            v0, v1 = g(r0, k), g(r1, k)
            rec[f"d_{k}"] = None if v0 is None or v1 is None else round(v1 - v0, 6)
        labels = []
        if f0 and f1 is not None:
            if f1 >= f0:
                labels.append("unchanged")
            else:
                drop = f0 - f1
                if p0 and p1 is not None and p0 - p1 >= drop and fa0 and fa1 is not None and fa1 <= 0.9 * fa0:
                    labels.append("deleted")
                if (rec["pen1"] or 0) - (rec["pen0"] or 0) > 0.10 or (rec["buried1"] or 0) - (rec["buried0"] or 0) > 0.05:
                    labels.append("sunk")
                if p1 == 1 and (p0 or 0) >= 5:
                    labels.append("fused")
                if not labels:
                    labels.append("attached")
        rec["mechanism"] = "+".join(labels) if labels else "no_floating_at_iter0"
        # flag: defect metric improved but the held-out shape metric got worse
        dcd = rec["d_cd_trueyaw"]
        rec["flag_defect_up_shape_down"] = bool(f0 and f1 is not None and f1 < f0 and dcd is not None and dcd > 0)
        out.append(rec)

    def summarize(sub):
        s = {"n_revised": len(sub)}
        mech = {}
        for r in sub:
            for m in r["mechanism"].split("+"):
                mech[m] = mech.get(m, 0) + 1
        s["mechanisms"] = mech
        s["n_flag_defect_up_shape_down"] = sum(r["flag_defect_up_shape_down"] for r in sub)
        for k in HELD_OUT:
            ds = [r[f"d_{k}"] for r in sub if r[f"d_{k}"] is not None]
            if not ds:
                continue
            better = sum((d < 0) if k in LOWER_BETTER else (d > 0) for d in ds)
            worse = sum((d > 0) if k in LOWER_BETTER else (d < 0) for d in ds)
            s[k] = {"n": len(ds), "mean_delta": round(st.mean(ds), 5), "median_delta": round(st.median(ds), 5),
                    "better": better, "worse": worse, "sign_test_p": sign_test_p(better, worse)}
        return s

    fl = [r for r in out if r["floating0"]]
    summary = {"run": run.name, "first": a.first, "final": final,
               "all_revised": summarize(out),
               "revised_with_floating_at_iter0": summarize(fl),
               "by_mechanism": {m: summarize([r for r in fl if m in r["mechanism"].split("+")])
                                for m in ("attached", "deleted", "sunk", "fused", "unchanged")},
               "by_group": {gname: summarize([r for r in out if r["group"] == gname])
                            for gname in sorted({r["group"] for r in out if r["group"]})}}
    dst = run / "scores"
    if out:
        with open(dst / "gaming_audit.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    (dst / "gaming_audit_summary.json").write_text(json.dumps(summary, indent=1))

    s = summary["all_revised"]
    print(f"{run.name}: {a.first} -> {final}; {s['n_revised']} revised instances, "
          f"{len(fl)} with floating parts at {a.first}")
    print("mechanisms (floating at iter0):", summary["revised_with_floating_at_iter0"]["mechanisms"])
    print("floating fixed but cd_trueyaw worse:", s["n_flag_defect_up_shape_down"])
    for k in HELD_OUT:
        if k in s:
            v = s[k]
            print(f"  {k:18s} n={v['n']:3d} mean d={v['mean_delta']:+.4f} median d={v['median_delta']:+.4f} "
                  f"better/worse={v['better']}/{v['worse']} p={v['sign_test_p']}")
    for m, ms in summary["by_mechanism"].items():
        if ms["n_revised"] and "cd_trueyaw" in ms:
            c = ms["cd_trueyaw"]
            print(f"  [{m:9s}] n={ms['n_revised']:3d} cd_trueyaw mean d={c['mean_delta']:+.4f} "
                  f"better/worse={c['better']}/{c['worse']}")
    print(f"wrote {dst / 'gaming_audit.csv'} and gaming_audit_summary.json")


if __name__ == "__main__":
    main()
