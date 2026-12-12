"""Pre-registered analyses of B1-protocol conditions vs L1_212's attempt0/iter0: B1+apiref (--plan apiref, the
default) and B1+T3 modeling helpers (--plan t3).
Local only, no API calls.

    python3 harness/analyze_apiref.py --a runs/20261209T020459Z_L1_g36flash_212 \
        --b runs/<B1apiref s1> [runs/<B1apiref s2> ...] [--out runs/_analysis/apiref.json]

A = no reference (L1_212's attempt0/iter0: same creator model, prompt, retry template and retry count).
B = B1+apiref (harness/loop/configs/B1_apiref.yaml; only `api_reference` and `max_iters: 0` differ).
Unlike the judge ablations, the arms differ from the very first creator call, so there's no --init-from
and no shared iter0. Unit = instance; with several samples per arm, each instance's metric is averaged
over that arm's samples first.

PLAN was fixed on 2026-12-09, before any B1+apiref run (including its smoke test) existed. Changes after
that point go in PLAN["amendments"] with a date and reason.
"""

import argparse
import csv
import json
import statistics as st
from pathlib import Path

from analyze_ablation import boot_ci, holm, sign_p

ALPHA = 0.05
PLAN_APIREF = {
    "name": "apiref",
    "fixed_utc": "2026-12-09T14:01Z",
    "contrast": "B - A, where A = no API reference (L1_212 attempt0/iter0), B = B1+apiref",
    "families": {
        # confirmatory: the one thing the reference is meant to change
        "primary": ["exec_attempt0"],
        # the B1 outcome and what it costs to get a running script
        "secondary": ["exec_iter0", "creator_calls_to_iter0", "cost_usd_to_iter0"],
        # shape/structure on instances that executed in every run (conditional, so exploratory only)
        "exploratory": ["cd_trueyaw", "dinov3_centered", "floating_parts", "penetrating_part_frac"],
    },
    "higher_is_better": ["exec_attempt0", "exec_iter0", "dinov3_centered"],
    "instance_sets": {
        "exec_*, creator_calls_to_iter0, cost_usd_to_iter0": "all 212 instances",
        "exploratory": "executed at iter0 in every run of both arms; metrics at iter0",
    },
    "test": "two-sided exact sign test on per-instance delta, ties dropped (for single-sample binary exec "
            "this is the exact McNemar test)",
    "correction": "Holm-Bonferroni within each family, alpha = 0.05",
    "effect_size": "difference in means (exec: rate difference) with 95% bootstrap CI over instances "
                   "(10,000 resamples, seed 0)",
    "subsets_reported": ["all", "organic", "manufactured", "reliable"],
    "also_reported": "failure-type breakdown of attempt0 failures per arm via harness/failure_breakdown.py "
                     "(descriptive, not tested)",
    "amendments": [],
}

# B1+T3 (modeling helpers, harness/loop/configs/B1_T3.yaml) vs the same A. Fixed 2026-12-09T16:24Z, BEFORE any B1+T3 run
# (including its smoke test) existed. The helpers target part structure and quad topology, so those are primary;
# shape and executability must not get worse (secondary, two-sided).
PLAN_T3 = {
    "name": "t3",
    "fixed_utc": "2026-12-09T16:24Z",
    "contrast": "B - A, where A = no helpers (L1_212 attempt0/iter0), B = B1+T3 (helpers + their docs in the "
                "creator system prompt); both B1 protocol, stage iter0 for structure",
    "families": {
        # confirmatory: the defects the helpers are built to remove (metrics_v2 quad flow + part structure)
        "primary": ["loop_bad_term_per100", "high_valence_frac", "floating_parts", "n_islands"],
        # no-harm checks: shape fidelity and executability
        "secondary": ["cd_trueyaw", "dinov3_centered", "fscore_2_ty", "exec_attempt0", "exec_iter0", "dinov3_clay"],
        "exploratory": ["penetrating_part_frac", "betti0", "n_parts", "closed_parts_frac", "non_manifold_frac", "cage_quad_ratio",
                        "clean_loop_edge_frac", "irregular_vertex_frac", "betti_norm_l1", "creator_calls_to_iter0",
                        "cost_usd_to_iter0"],
    },
    "higher_is_better": ["exec_attempt0", "exec_iter0", "dinov3_centered", "fscore_2_ty", "closed_parts_frac",
                         "cage_quad_ratio", "clean_loop_edge_frac"],
    "instance_sets": {
        "exec_*, creator_calls_to_iter0, cost_usd_to_iter0": "all 212 instances",
        "every other metric": "executed at iter0 in every run of both arms; metrics at iter0",
    },
    "test": PLAN_APIREF["test"],
    "correction": PLAN_APIREF["correction"],
    "effect_size": PLAN_APIREF["effect_size"],
    "subsets_reported": PLAN_APIREF["subsets_reported"],
    "expectation_not_tested": "largest gains on manufactured objects (metrics_v2: ground truth has cleaner quad "
                              "flow than generated there; organic is comparable)",
    "also_reported": "helper usage per instance (which helpers the creator's iter0 code calls), descriptive",
    # metrics reported two-sided with no better/worse label (no agreed direction)
    "no_direction": ["penetrating_part_frac", "betti0", "n_parts"],
    # the families as originally registered at 16:24Z; also reported (--original) so readers can check the switch
    "original_families": {
        "primary": ["loop_bad_term_per100", "high_valence_frac", "floating_parts", "penetrating_part_frac"],
        "secondary": ["cd_trueyaw", "dinov3_centered", "fscore_2_ty", "exec_attempt0", "exec_iter0"],
        "exploratory": ["n_islands", "n_parts", "closed_parts_frac", "non_manifold_frac", "cage_quad_ratio",
                        "clean_loop_edge_frac", "irregular_vertex_frac", "betti_norm_l1", "creator_calls_to_iter0",
                        "cost_usd_to_iter0"],
    },
    "amendments": [
        {"date": "2026-12-09T17:43Z",
         "change": "primary: penetrating_part_frac -> n_islands. penetrating_part_frac, betti0 and n_parts are reported "
                   "with no direction (exploratory). The original families stay available via --original and are "
                   "reported alongside.",
         "reason": "domain clarification from the PI, not the data: penetration is no worse than touching (slightly "
                   "better), both are worse than merging with proper topology; whether two parts should be one mesh or "
                   "separate (table legs vs couch cushions) is semantic, so part count has no direction either. "
                   "n_islands (groups after linking touching/penetrating parts; 1 = assembled) has a direction for any "
                   "segmentation. Made before the full B1+T3 run was scored or seen; only the 4-instance smoke test "
                   "(20261209T162511Z_B1T3_smoke) had been seen, where penetration went up on 1 and down on 2 instances."},
        {"date": "2026-12-09T17:54Z",
         "change": "secondary: add dinov3_clay (DINOv3 on clay renders of generated and ground-truth meshes, i.e. "
                   "material-independent image similarity; harness/score_extra.py clay step).",
         "reason": "a spot check of in-progress B1+T3 renders showed many helper-built objects without materials; "
                   "material assignment in executed iter0 scripts is 79% (B1) vs 38% (B1+T3), so dinov3_centered "
                   "penalizes missing materials, not geometry. Made before any B1+T3 metric was seen (the spot check "
                   "was renders only, 8 instances)."},
    ],
}
# Topology capability ladder (2026-12-09), subset harness/topology_ladder_60.txt (30 organic + 30 manufactured,
# reliable). Rung 1 = B1 (L1_212 iter0, existing), rung 3 = B1+T3 (existing). Both plans fixed 2026-12-09T18:57Z, BEFORE any run of
# either condition, including smoke tests. "Can it model clean topology when asked?" (rung 2) and "can it repair
# topology when told exactly what is wrong about its own model?" (rung 4).
LADDER_PRIMARY = ["loop_bad_term_per100", "high_valence_frac"]
LADDER_NOHARM = ["cd_trueyaw", "fscore_2_ty", "dinov3_clay", "n_islands", "floating_parts"]
LADDER_EXPL = ["clean_loop_edge_frac", "irregular_vertex_frac", "cage_quad_ratio", "closed_parts_frac", "penetrating_part_frac",
               "betti0", "n_parts", "dinov3_centered"]
PLAN_LADDER_INSTRUCT = {
    "name": "ladder_instruct",
    "fixed_utc": "2026-12-09T18:57Z",
    "contrast": "B - A, A = B1 (L1_212 attempt0/iter0), B = B1+instruct (configs/B1_instruct.yaml: explicit clean-topology "
                "modeling requirements in the creator prompt, no helpers), stage iter0, on the 60-instance ladder subset",
    "families": {"primary": LADDER_PRIMARY, "secondary": LADDER_NOHARM + ["exec_attempt0", "exec_iter0"],
                  "exploratory": LADDER_EXPL + ["creator_calls_to_iter0", "cost_usd_to_iter0"]},
    "higher_is_better": PLAN_T3["higher_is_better"] + ["dinov3_clay"],
    "no_direction": ["penetrating_part_frac", "betti0", "n_parts"],
    "instance_sets": PLAN_T3["instance_sets"],
    "test": PLAN_APIREF["test"], "correction": PLAN_APIREF["correction"], "effect_size": PLAN_APIREF["effect_size"],
    "subsets_reported": PLAN_APIREF["subsets_reported"],
    "also_reported": "the same contrast vs B1+T3 iter0 on the subset (descriptive ladder table)",
    "amendments": [
        {"date": "2026-12-09T19:16Z",
         "change": "route: both arms through OpenRouter (provider: openrouter, google/gemini-3.6-flash, reasoning effort "
                   "medium). A becomes B1_plain_or (plain B1 on the subset via OpenRouter), B = B1_instruct_or. The "
                   "direct-API L1_212 iter0 contrast is reported as secondary context only.",
         "reason": "the direct Gemini prepaid credits were depleted at ~18:56 UTC (402 RESOURCE_EXHAUSTED); OpenRouter's "
                   "medium reasoning may not equal the direct API's thinking=medium, so the confirmatory contrast must be "
                   "route-matched. No ladder data existed (both smoke runs aborted before any creator response)."},
    ],
}
PLAN_LADDER_REPAIR = {
    "name": "ladder_repair",
    "fixed_utc": "2026-12-09T18:57Z",
    "contrast": "B - A, A = B1 (L1_212 iter0), B = the same script after up to 2 topology-facts repair rounds "
                "(configs/B1_topofacts.yaml, --init-from L1_212; revision kept only if its own measured bad loop "
                "terminations drop), B at stage iter2, on the 60-instance ladder subset",
    "b_stage": "iter2",
    "families": {"primary": LADDER_PRIMARY, "secondary": LADDER_NOHARM, "exploratory": LADDER_EXPL},
    "higher_is_better": PLAN_T3["higher_is_better"] + ["dinov3_clay"],
    "no_direction": ["penetrating_part_frac", "betti0", "n_parts"],
    "instance_sets": {"every metric": "executed at iter0 in A and at iter2 in B (B starts from A's iter0)"},
    "test": PLAN_APIREF["test"], "correction": PLAN_APIREF["correction"], "effect_size": PLAN_APIREF["effect_size"],
    "subsets_reported": PLAN_APIREF["subsets_reported"],
    "also_reported": "share of instances where a revision was kept; per-round own-output bad-term change (loop_results)",
    "amendments": [
        {"date": "2026-12-09T19:16Z",
         "change": "repair rounds run through OpenRouter (configs/B1_topofacts_or.yaml); A unchanged (L1_212 iter0 is B's "
                   "starting script).",
         "reason": "direct Gemini prepay depleted; route only affects the treatment's revision calls. No ladder data existed."},
    ],
}
PLANS = {"apiref": PLAN_APIREF, "t3": PLAN_T3, "ladder_instruct": PLAN_LADDER_INSTRUCT, "ladder_repair": PLAN_LADDER_REPAIR}
PLAN = PLAN_APIREF   # set from --plan in main()
PENDING = set()   # plan metrics missing from some run
ALL_INSTANCE_METRICS = {"exec_attempt0", "exec_iter0", "creator_calls_to_iter0", "cost_usd_to_iter0"}
HELPERS = ["box", "extrude_faces", "inset_faces", "lathe", "sweep", "attach", "union", "mirror", "smooth", "bevel"]


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load(run, struct_stage="iter0"):
    """{instance: {metric: value}} with exec at both stages, calls/cost to iter0 and iter0 shape metrics."""
    per = {}
    for r in csv.DictReader(open(run / "scores" / "per_instance.csv")):
        per.setdefault(r["instance"], {})[r["stage"]] = r
    extra = run / "scores" / "per_instance_extra.csv"   # metrics_v2 (harness/score_extra.py)
    if extra.exists():
        for r in csv.DictReader(open(extra)):
            row = per.get(r["instance"], {}).get(r["stage"])
            if row is not None:
                row.update({k: v for k, v in r.items() if k not in row})
    use = {}
    for r in csv.DictReader(open(run / "usage.csv")):
        if r["stage"] in ("attempt0", "iter0"):
            u = use.setdefault(r["instance"], {"calls": 0, "cost": 0.0})
            u["calls"] += int(float(r["creator_calls"] or 0))
            u["cost"] += float(r["cost_usd"] or 0)
    out = {}
    for inst, st_rows in per.items():
        a0, i0 = st_rows.get("attempt0"), st_rows.get(struct_stage)
        if a0 is None or i0 is None:
            continue
        d = {"group": i0["group"], "reliable": i0["reliable"] == "True",
             "exec_attempt0": float(a0["exec_ok"] == "True"), "exec_iter0": float(i0["exec_ok"] == "True"),
             "creator_calls_to_iter0": use.get(inst, {}).get("calls"),
             "cost_usd_to_iter0": use.get(inst, {}).get("cost")}
        for fam in PLAN["families"].values():
            for m in fam:
                if m not in ALL_INSTANCE_METRICS:
                    if m not in i0 and i0["exec_ok"] == "True":
                        PENDING.add(m)   # not computed yet for this run (e.g. the clay step): reported as pending
                    d[m] = fnum(i0.get(m)) if i0["exec_ok"] == "True" else None
        code = run / "snapshots" / "iter0" / inst / f"{inst}.py"
        d["_helpers_used"] = helper_calls(code.read_text()) if code.exists() else {}
        out[inst] = d
    return out


def helper_calls(code):
    """Calls of each helper in the model's own code (the one-line preamble, if present, is skipped)."""
    import re
    first, _, rest = code.partition("\n")
    body = rest if "T3_HELPERS_PREAMBLE" in first else code
    return {h: n for h in HELPERS if (n := len(re.findall(rf"(?<![\w.])(?<!def ){h}\s*\(", body)))}


def test(A, B, insts, m):
    hb = m in PLAN["higher_is_better"]
    d = []
    for i in insts:
        a, b = [R[i][m] for R in A], [R[i][m] for R in B]
        if any(x is None for x in a + b):
            continue
        d.append(st.mean(b) - st.mean(a))
    better = sum((x > 0) if hb else (x < 0) for x in d)
    worse = sum((x < 0) if hb else (x > 0) for x in d)
    mean_a = st.mean(st.mean(R[i][m] for R in A) for i in insts if all(R[i][m] is not None for R in A + B)) if d else None
    return {"n": len(d), "B_better": better, "B_worse": worse, "ties": len(d) - better - worse,
            "mean_A": round(mean_a, 5) if d else None,
            "mean_delta": round(st.mean(d), 5) if d else None, "mean_delta_ci95": boot_ci(d, st.mean),
            "p_sign": sign_p(better, worse)}


def families(A, B, insts):
    out = {}
    shape_set = [i for i in insts if all(R[i]["exec_iter0"] == 1.0 for R in A + B)]
    for fam, ms in PLAN["families"].items():
        res = {m: test(A, B, insts if m in ALL_INSTANCE_METRICS else shape_set, m) for m in ms}
        adj = holm({m: r["p_sign"] for m, r in res.items()})
        for m in res:
            res[m]["p_holm"] = adj[m]
            res[m]["significant"] = adj[m] is not None and adj[m] < ALPHA
        out[fam] = res
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", type=Path, nargs="+", required=True, help="no-reference runs, one per sample")
    ap.add_argument("--b", type=Path, nargs="+", required=True, help="B1+apiref runs, one per sample")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--plan", choices=list(PLANS), default="apiref")
    ap.add_argument("--original", action="store_true", help="use the plan's original_families (pre-amendment)")
    a = ap.parse_args()
    global PLAN
    PLAN = dict(PLANS[a.plan])
    if a.original:
        if "original_families" not in PLAN:
            raise SystemExit("this plan has no original_families")
        PLAN["families"], PLAN["name"] = PLAN["original_families"], PLAN["name"] + "_original"
    A, B = [load(p.resolve()) for p in a.a], [load(p.resolve(), PLAN.get("b_stage", "iter0")) for p in a.b]
    insts = sorted(i for i in A[0] if all(i in R for R in A + B))
    ref = A[0]
    subsets = {"all": insts,
               "organic": [i for i in insts if ref[i]["group"] == "organic"],
               "manufactured": [i for i in insts if ref[i]["group"] == "manufactured"],
               "reliable": [i for i in insts if ref[i]["reliable"]]}
    report = {"plan": PLAN, "A": [p.name for p in a.a], "B": [p.name for p in a.b], "n_instances": len(insts),
              "rates": {arm: {m: [round(st.mean(R[i][m] for i in insts), 4) for R in runs]
                              for m in ("exec_attempt0", "exec_iter0")}
                        for arm, runs in (("A", A), ("B", B))},
              "results": {k: families(A, B, v) for k, v in subsets.items()}}
    report["pending_metrics"] = sorted(PENDING)
    for arm, runs in (("A", A), ("B", B)):
        used = [sum(bool(R[i]["_helpers_used"]) for i in insts) / len(insts) for R in runs]
        per = {h: [round(sum(h in R[i]["_helpers_used"] for i in insts) / len(insts), 3) for R in runs] for h in HELPERS}
        report.setdefault("helper_usage", {})[arm] = {"any_helper_frac": [round(u, 3) for u in used], "per_helper_frac": per}
    dst = a.out or (Path(__file__).resolve().parents[1] / "runs" / "_analysis" / f"{PLAN['name']}.json")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(report, indent=1))
    print(f"plan {PLAN['name']} (fixed {PLAN['fixed_utc']}); {len(insts)} instances; rates {report['rates']}")
    if PENDING:
        print("PENDING (not computed yet in some run; rerun when available):", sorted(PENDING))
    print("helper usage (share of instances whose iter0 code calls any helper):",
          {k: v["any_helper_frac"] for k, v in report["helper_usage"].items()})
    for sub, fams in report["results"].items():
        print(f"\n== {sub} (n={len(subsets[sub])})  [B - A; confirmatory = primary/all]")
        for fam, res in fams.items():
            for m, r in res.items():
                if r["p_sign"] is None:
                    print(f"  {fam:11s} {m:24s} n {r['n']} all ties")
                    continue
                lab = "B lower/higher/tie" if m in PLAN.get("no_direction", []) else "B better/worse/tie"
                print(f"  {fam:11s} {m:24s} n {r['n']:3d} {lab} {r['B_better']:3d}/{r['B_worse']:3d}/"
                      f"{r['ties']:3d}  A mean {r['mean_A']:.4g}  d {r['mean_delta']:+.4g} CI {r['mean_delta_ci95']}  "
                      f"p {r['p_sign']:.3g} Holm {r['p_holm']:.3g}{'  *' if r['significant'] else ''}")
    print(f"\nwrote {dst}")


if __name__ == "__main__":
    main()
