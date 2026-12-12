"""Main results table for the midway report: live runs on the same 20 categories.
    python3 report/midway/results_table.py   -> prints rows + writes figs/results_table.json
"""
import csv
import json
import statistics as st
from pathlib import Path

P = Path(__file__).resolve().parents[2]
RUNS = [  # (label, run dir, stage)
    ("B0 single-shot", "20261107T002525Z_b0_g36flash_20", "single"),
    ("B0 + upstream VF (2 rounds)", "20261107T002525Z_b0_g36flash_20", "vf2"),
    ("B1 error feedback (<=2 retries)", "20261107T022041Z_b1_errfb_g36flash_20", "mt2"),
    ("L1 loop, iter 0 (= B1 protocol)", "20261107T035136Z_L1_g36flash_20", "iter0"),
    ("L1 loop, final (<=3 judge rounds)", "20261107T035136Z_L1_g36flash_20", "iter3"),
    ("R1 loop (clay+part-id renders), iter 0", "R1", "iter0"),
    ("R1 loop (clay+part-id renders), final", "R1", "iter3"),
]
KEYS = ["cd_yawmin", "cd_trueyaw", "cd_rot24", "siglip2", "dinov3", "penetrating_part_frac", "floating_parts"]


def resolve(run):
    if run == "R1":
        c = sorted(P.glob("runs/*_R1_clay_partids_g36flash_20"))
        return c[-1] if c else None
    return P / "runs" / run


def main():
    out = []
    for label, run, stage in RUNS:
        d = resolve(run)
        if d is None or not (d / "scores/per_instance.csv").exists():
            print(f"{label:42s} (not scored yet)")
            continue
        rows = [r for r in csv.DictReader(open(d / "scores/per_instance.csv")) if r["stage"] == stage]
        ok = [r for r in rows if r["exec_ok"] == "True"]
        rec = {"label": label, "run": d.name, "stage": stage, "n": len(rows), "exec": len(ok)}
        for k in KEYS:
            v = [float(r[k]) for r in ok if r.get(k) not in (None, "")]
            rec[k] = round(st.mean(v), 4) if v else None
        # penalized SigLIP (failures = 0), comparable across different executed subsets
        rec["siglip2_pen"] = round(sum(float(r["siglip2"]) if r["exec_ok"] == "True" and r["siglip2"] else 0
                                       for r in rows) / len(rows), 4)
        rec["cost_usd"] = round(sum(float(r["cum_cost_usd"]) for r in rows), 3)
        out.append(rec)
        print(f"{label:42s} exec {rec['exec']:2d}/{rec['n']}  " + "  ".join(f"{k}={rec[k]}" for k in KEYS)
              + f"  sigPen={rec['siglip2_pen']}  ${rec['cost_usd']}")
    (Path(__file__).parent / "figs/results_table.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
