"""Pre-registered analysis of the facts vs no-facts ablation (and any two-arm ablation built the same way).
Local only, no API calls.

    python3 harness/analyze_ablation.py --a runs/<facts s1> runs/<facts s2> ... --b runs/<nofacts s1> ... \
        [--stage iter3] [--out runs/_analysis/<name>.json]

All runs must start from the same iter0 (`run_loop.py --init-from`), so for every instance the arms differ
only in the judge rounds. Unit of analysis = instance. For each instance and metric:
    delta_i = mean over B samples(metric at final stage) - mean over A samples(metric at final stage)
using the instances that executed at the final stage in EVERY run. Samples within an arm are averaged
(not pooled as separate pairs), so each instance counts once and run-to-run noise shrinks with more samples.

PLAN below was fixed on 2026-12-09 at about 08:15 UTC, BEFORE the second samples
(`*_L1_init_g36flash_212_s2`, `*_L1nofacts_init_g36flash_212_s2`) were scored. Only sample 1 had been seen:
L1_212 vs `20261209T055554Z_L1nofacts_init_g36flash_212`. Changes after that point must be listed in
PLAN["amendments"] with a date and reason, and reported in the paper.

Tests: two-sided exact sign test on delta_i (ties = instances where the arms' averages are equal, mostly
"judge accepted iter0 in every run", are dropped from the test and counted). Effect size: mean and median
delta with a 95% bootstrap CI over instances (fixed seed). Holm-Bonferroni within each family.
Every family is also reported per sample (each A sample vs the B sample with the same index) and on the
organic / manufactured / reliable subsets, but only the "all instances, samples averaged" row of the
primary family is the confirmatory result.
"""

import argparse
import csv
import json
import random
import statistics as st
from math import comb
from pathlib import Path

PLAN_FACTS = {
    "name": "facts",
    "fixed_utc": "2026-12-09T08:15Z",
    "contrast": "B - A, where A = facts arm (L1), B = no-facts arm (L1-facts)",
    "stage": "iter3",   # final stage (carried forward after the judge says done)
    "families": {
        # confirmatory: one shape metric and one image metric, both never seen by the loop
        "primary": ["cd_trueyaw", "dinov3_centered"],
        # the topology / modeling-practice goal; these ARE the facts' own quantities, so not confirmatory
        "secondary": ["penetrating_part_frac", "floating_parts"],
        # everything else is reported but labelled exploratory
        "exploratory": ["cd_rot24", "cd_yawmin", "siglip2", "dinov3", "siglip2_centered",
                        "n_islands", "buried_area_frac", "n_parts"],
    },
    "lower_is_better": ["cd_trueyaw", "cd_rot24", "cd_yawmin", "penetrating_part_frac", "floating_parts",
                        "n_islands", "buried_area_frac"],
    "test": "two-sided exact sign test on per-instance delta (ties dropped)",
    "correction": "Holm-Bonferroni within each family, alpha = 0.05",
    "effect_size": "mean and median delta, 95% bootstrap CI over instances (10,000 resamples, seed 0)",
    "instance_set": "executed (exec_ok) at the final stage in every run of both arms",
    "subsets_reported": ["all", "organic", "manufactured", "reliable", "revised_in_any_run"],
    # also reported, not part of the families: each arm's own iter0 -> final change (secondary), and the
    # judge's revision rate per arm
    "amendments": [
        {"date": "2026-12-09T09:40Z",
         "change": "identical-script ties: if the compared scripts are byte-identical (B-A: every run's final "
                   "script is the same; within-arm: iter0 == final in every sample), delta is set to exactly 0",
         "reason": "implementation bug found after seeing sample 2 (no change to metrics, families, test or "
                   "correction). L1_212's iter1-3 were scored by score_run.py, re-scoring carried-forward "
                   "scripts, while all other runs copy scores for identical scripts (score_dedup.py). Re-scoring "
                   "the same script gives ~1e-6 MPS jitter on image metrics and different geometry for unseeded "
                   "scripts, so 'same object in both arms' showed up as tiny wins/losses that the sign test counted "
                   "(sample 1 dinov3_centered: 5 ties vs ~100 in sample 2). The plan's unit is the object; an "
                   "identical script is the identical object."},
    ],
}
# Second ablation: which own-output renders the (no-facts) judge sees. Fixed 2026-12-09 09:38 UTC, BEFORE
# any R1-facts run existed (only the smoke test is run after this). Same unit, test, correction and families
# as the facts plan; amendment 1 of the facts plan (identical-script ties) applies from the start.
PLAN_RENDERS = {
    "name": "renders_r1",
    "fixed_utc": "2026-12-09T09:38Z",
    "contrast": "B - A, where A = L1-facts (default Cycles turntable4 renders) and B = R1-facts (clay "
                "turntable4+ortho3 and part-id renders); both no facts, both from L1_212's iter0",
    "stage": "iter3",
    "families": PLAN_FACTS["families"],
    "lower_is_better": PLAN_FACTS["lower_is_better"],
    "test": PLAN_FACTS["test"],
    "correction": PLAN_FACTS["correction"],
    "effect_size": PLAN_FACTS["effect_size"],
    "instance_set": PLAN_FACTS["instance_set"],
    "subsets_reported": PLAN_FACTS["subsets_reported"],
    "amendments": [
        {"date": "2026-12-09T09:38Z", "change": "identical-script ties as in the facts plan's amendment 1, "
                                                "applied from the start", "reason": "see PLAN_FACTS"},
    ],
}
# Third plan: the second metric suite (harness/score_extra.py -> scores/per_instance_extra.csv), applied to the
# same contrasts as the plans above. Fixed 2026-12-09T15:21Z, BEFORE any of these metrics were computed on any ablation run
# (only on the 20 Blender fixtures, 4 shared L1_212 iter0 scripts and 2 ground-truth scripts, for validation).
# This is a SECOND analysis made after the primary results above were seen: report it as such. No family here
# is confirmatory in the sense of the original plans; Holm is applied within each family.
PLAN_METRICS = {
    "name": "metrics_v2",
    "fixed_utc": "2026-12-09T15:21Z",
    "contrast": "as in the plan the arms come from (facts: B = L1-facts vs A = L1; renders_r1: B = R1-facts vs "
                "A = L1-facts), stage iter3, plus each arm's iter0 -> iter3",
    "stage": "iter3",
    "families": {
        # absolute, ground-truth-free quad-modeling practice (the axis-1 target)
        "quad_modeling": ["high_valence_frac", "loop_bad_term_per100"],
        # existing mesh-quality columns, now reported (also ground-truth-free)
        "mesh_quality": ["non_manifold_frac", "closed_parts_frac", "self_intersect_face_frac"],
        # shape fidelity, robust to outliers (vs the ground truth, cd_trueyaw alignment)
        "shape": ["fscore_1_ty", "fscore_2_ty", "normal_consistency_ty"],
        # topology vs ground truth (3DHarnessBench-style)
        "topology_vs_gt": ["betti_norm_l1"],
        "exploratory": ["irregular_vertex_frac", "loop_pole_term_per100", "closed_loop_edge_frac",
                        "clean_loop_edge_frac", "loop_turn_deg", "fscore_2_r24", "normal_consistency_r24",
                        "boundary_frac", "cage_ngon_ratio"],
    },
    "lower_is_better": ["high_valence_frac", "loop_bad_term_per100", "non_manifold_frac", "self_intersect_face_frac",
                        "betti_norm_l1", "irregular_vertex_frac", "loop_pole_term_per100", "loop_turn_deg",
                        "boundary_frac", "cage_ngon_ratio"],
    "test": PLAN_FACTS["test"],
    "correction": PLAN_FACTS["correction"],
    "effect_size": PLAN_FACTS["effect_size"],
    "instance_set": PLAN_FACTS["instance_set"] + "; per metric, instances where the metric is defined in every run",
    "subsets_reported": PLAN_FACTS["subsets_reported"],
    "amendments": [],
}
# Fourth plan: J1, the ranked + segmentation judge prompt (harness/loop/prompts/judge_system_ranked.txt,
# configs/J1_ranked.yaml), vs R1-facts (same clay+ortho+part-id renders, same iter0 via --init-from L1_212, old
# prompt). Fixed 2026-12-09T18:05Z, BEFORE any J1 run, including its smoke test. J1 needs scores/per_instance_extra.csv
# (harness/score_extra.py) for the secondary family. Part structure follows the PI's ordering (PAPER_NOTES §1):
# gaps are defects; penetration and part count have no direction.
PLAN_J1 = {
    "name": "judge_j1",
    "fixed_utc": "2026-12-09T18:05Z",
    "contrast": "B - A, where A = R1-facts (judge_system_nofacts_renders.txt), B = J1 (judge_system_ranked.txt: "
                "segmentation step, ranked issue types, no issue cap, no scores, done-gate on types 1-4); both no "
                "facts, both clay+ortho+part-id renders, both from L1_212's iter0",
    "stage": "iter3",
    "families": {
        "primary": ["cd_trueyaw", "dinov3_centered"],
        "secondary": ["fscore_2_ty", "floating_parts", "n_islands", "loop_bad_term_per100"],
        "exploratory": ["dinov3_clay", "cd_rot24", "siglip2_centered", "high_valence_frac", "betti_norm_l1"],
        # reported two-sided, no better/worse direction
        "no_direction": ["penetrating_part_frac", "n_parts", "betti0"],
    },
    "lower_is_better": ["cd_trueyaw", "cd_rot24", "floating_parts", "n_islands", "loop_bad_term_per100",
                        "high_valence_frac", "betti_norm_l1", "penetrating_part_frac", "n_parts", "betti0"],
    "test": PLAN_FACTS["test"],
    "correction": PLAN_FACTS["correction"],
    "effect_size": PLAN_FACTS["effect_size"],
    "instance_set": PLAN_FACTS["instance_set"] + "; per metric, instances where the metric is defined in every run",
    "subsets_reported": PLAN_FACTS["subsets_reported"],
    "also_reported": "revision rate; issue-type mix and segmentation output from J1 verdicts "
                     "(harness/judge_trace_analysis.py); within-arm iter0 -> iter3",
    "amendments": [
        {"date": "2026-12-09T18:21Z",
         "change": "J1 prompt (not the analysis): one line added under issue type 2 'wrong shape' asking the judge to "
                   "check hollowness (open vs solid parts: cups, bowls, vases, tubs, boxes, drawers).",
         "reason": "PI request after the 4-instance smoke test 20261209T180707Z_J1_smoke_init (a hollow-cup case). "
                   "Families, test and arms unchanged; the smoke run used the earlier prompt and is not part of the "
                   "analysis."},
    ],
}
# Fifth plan (#10): 3DCodeBench's visual self-critique protocol vs our separate no-facts judge, route-matched.
# Fixed 2026-12-11T19:33Z, BEFORE any SC_upstream_or or L1nofacts_or run (smoke tests included). Both arms start from
# L1_212's iter0 (--init-from), OpenRouter route, Gemini 3.6 Flash. A = L1-facts (configs/L1nofacts_or.yaml, <=3
# judge rounds, final = iter3), B = upstream self-critique (configs/SC_upstream_or.yaml, <=2 rounds as upstream's
# vf2, final = iter2). Each protocol is compared as a whole at its own final stage (--stage-a iter3 --stage-b iter2).
PLAN_SELFCRIT = {
    "name": "selfcrit",
    "fixed_utc": "2026-12-11T19:33Z",
    "contrast": "B - A, where A = separate no-facts judge loop (L1nofacts_or, final iter3), B = 3DCodeBench visual "
                "self-critique transplanted (SC_upstream_or: one creator call critiques its own 4 upstream renders and "
                "rewrites; 2 rounds; failed fix reverts and stops; final iter2); both from L1_212's iter0, OpenRouter",
    "stage": {"A": "iter3", "B": "iter2"},
    "families": {
        "primary": ["cd_trueyaw", "dinov3_centered"],
        "secondary": ["floating_parts", "n_islands", "fscore_2_ty"],
        "exploratory": ["cd_rot24", "siglip2_centered", "dinov3", "loop_bad_term_per100", "high_valence_frac"],
        "no_direction": ["penetrating_part_frac", "n_parts"],
    },
    "lower_is_better": ["cd_trueyaw", "cd_rot24", "floating_parts", "n_islands", "loop_bad_term_per100",
                        "high_valence_frac", "penetrating_part_frac", "n_parts"],
    "test": PLAN_FACTS["test"],
    "correction": PLAN_FACTS["correction"],
    "effect_size": PLAN_FACTS["effect_size"],
    "instance_set": PLAN_FACTS["instance_set"] + "; per metric, instances where the metric is defined in every run",
    "subsets_reported": PLAN_FACTS["subsets_reported"],
    "also_reported": "revision rate; within-arm iter0 -> final (secondary); exploratory: same-round comparison "
                     "(A iter2 vs B iter2, run with --stage-a iter2 --stage-b iter2); self-critique decision mix "
                     "(DONE / FIX / malformed / reverted) from loop/*/iter*.verdict.json; context only, not a test: "
                     "the direct-route L1 and L1-facts runs and the indirect vf_replay_compare.json",
    "amendments": [],
}

# Sixth plan (#7): own-output topology facts inside the no-facts judge loop, on harness/topology_ladder_60.txt.
# Fixed 2026-12-11T19:33Z, BEFORE any L1nofacts_topo_or or L1nofacts_or run (smoke tests included). A = L1nofacts_or
# restricted to the 60 (route-matched judge loop), B = L1nofacts_topo_or (same judge; creator also gets topology facts
# until bad loop terminations <= 1 per 100 edges; latest running script kept). Both final = iter3.
PLAN_JUDGE_TOPO = {
    "name": "judge_topo",
    "fixed_utc": "2026-12-11T19:33Z",
    "contrast": "B - A, where A = L1-facts judge loop (L1nofacts_or), B = same loop + own-output topology facts to the "
                "creator (L1nofacts_topo_or); both from L1_212's iter0, OpenRouter, topology_ladder_60 subset",
    "stage": {"A": "iter3", "B": "iter3"},
    "families": {
        "primary": ["loop_bad_term_per100", "high_valence_frac"],
        # shape no-harm: two-sided sign tests; a significant B-worse result here counts as harm
        "secondary": ["cd_trueyaw", "dinov3_centered", "fscore_2_ty", "floating_parts", "n_islands"],
        "exploratory": ["cage_quad_ratio", "clean_loop_edge_frac", "fscore_1_ty", "normal_consistency_ty",
                        "cd_rot24"],
        "no_direction": ["penetrating_part_frac", "n_parts"],
    },
    "lower_is_better": ["loop_bad_term_per100", "high_valence_frac", "cd_trueyaw", "floating_parts", "n_islands",
                        "cd_rot24", "penetrating_part_frac", "n_parts"],
    "test": PLAN_FACTS["test"],
    "correction": PLAN_FACTS["correction"],
    "effect_size": PLAN_FACTS["effect_size"],
    "instance_set": "the topology_ladder_60 instances executed in every run; per metric, where defined in every run",
    "subsets_reported": PLAN_FACTS["subsets_reported"],
    "also_reported": "revision rate and rounds driven by topology alone (judge done, topology not clean); within-arm "
                     "iter0 -> iter3; context only, not a test: rung 4 (B1topofacts_or, no judge) on the same 60",
    "amendments": [],
}
PLANS = {"facts": PLAN_FACTS, "renders_r1": PLAN_RENDERS, "metrics_v2": PLAN_METRICS, "judge_j1": PLAN_J1,
         "selfcrit": PLAN_SELFCRIT, "judge_topo": PLAN_JUDGE_TOPO}
PLAN = PLAN_FACTS   # set from --plan in main()
ALPHA = 0.05
N_BOOT = 10_000


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def sign_p(better, worse):
    n = better + worse
    if not n:
        return None
    k = min(better, worse)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def holm(pvals):
    """Holm-Bonferroni adjusted p-values (None stays None)."""
    idx = sorted((p, k) for k, p in pvals.items() if p is not None)
    m, adj, running = len(idx), {}, 0.0
    for rank, (p, k) in enumerate(idx):
        running = max(running, min(1.0, (m - rank) * p))
        adj[k] = running
    return {k: adj.get(k) for k in pvals}


def boot_ci(d, stat, seed=0):
    if len(d) < 2:
        return None
    rng = random.Random(seed)
    n = len(d)
    vals = sorted(stat([d[rng.randrange(n)] for _ in range(n)]) for _ in range(N_BOOT))
    return [round(vals[int(0.025 * N_BOOT)], 5), round(vals[int(0.975 * N_BOOT) - 1], 5)]


def load(run, stage):
    rows = {r["instance"]: r for r in csv.DictReader(open(run / "scores" / "per_instance.csv"))
            if r["stage"] == stage}
    extra = run / "scores" / "per_instance_extra.csv"   # harness/score_extra.py (metrics_v2 plan)
    if extra.exists():
        for r in csv.DictReader(open(extra)):
            if r["stage"] == stage and r["instance"] in rows:
                rows[r["instance"]].update({k: v for k, v in r.items() if k not in rows[r["instance"]]})
    elif PLAN.get("name") in ("metrics_v2", "judge_j1", "selfcrit", "judge_topo"):
        raise SystemExit(f"{run}: no scores/per_instance_extra.csv (run harness/score_extra.py first)")
    if not rows:
        raise SystemExit(f"{run}: no rows for stage {stage}")
    return rows


def script(run, stage, inst):
    p = run / "snapshots" / stage / inst / f"{inst}.py"
    return p.read_text() if p.exists() else None


def test_metric(A_runs, B_runs, insts, metric, same=frozenset()):
    """`same`: instances whose compared scripts are byte-identical -> delta is exactly 0 (amendment 1)."""
    lb = metric in PLAN["lower_is_better"]
    d = []
    for i in insts:
        a = [fnum(R[i][metric]) for R in A_runs]
        b = [fnum(R[i][metric]) for R in B_runs]
        if any(x is None for x in a + b):
            continue
        d.append(0.0 if i in same else st.mean(b) - st.mean(a))
    better = sum((x < 0) if lb else (x > 0) for x in d)
    worse = sum((x > 0) if lb else (x < 0) for x in d)
    return {"n": len(d), "B_better": better, "B_worse": worse, "ties": len(d) - better - worse,
            "mean_delta": round(st.mean(d), 5) if d else None, "median_delta": round(st.median(d), 5) if d else None,
            "mean_delta_ci95": boot_ci(d, st.mean), "p_sign": sign_p(better, worse)}


def run_families(A_runs, B_runs, insts, same=frozenset()):
    out = {}
    for fam, metrics in PLAN["families"].items():
        res = {m: test_metric(A_runs, B_runs, insts, m, same) for m in metrics}
        adj = holm({m: r["p_sign"] for m, r in res.items()})
        for m in res:
            res[m]["p_holm"] = adj[m]
            res[m]["significant"] = adj[m] is not None and adj[m] < ALPHA
        out[fam] = res
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", type=Path, nargs="+", required=True, help="arm A runs (facts), one per sample")
    ap.add_argument("--b", type=Path, nargs="+", required=True, help="arm B runs (no facts), one per sample")
    ap.add_argument("--stage", default=None, help="final stage for both arms (default: the plan's, else iter3)")
    ap.add_argument("--stage-a", default=None, help="arm A final stage (overrides --stage)")
    ap.add_argument("--stage-b", default=None, help="arm B final stage (overrides --stage)")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--plan", choices=list(PLANS), default="facts", help="which pre-registered plan to apply")
    a = ap.parse_args()
    global PLAN
    PLAN = PLANS[a.plan]
    ps = PLAN.get("stage") or "iter3"   # a plan's stage is one name, or {"A": ..., "B": ...}
    sA = a.stage_a or a.stage or (ps["A"] if isinstance(ps, dict) else ps)
    sB = a.stage_b or a.stage or (ps["B"] if isinstance(ps, dict) else ps)
    A_paths, B_paths = [p.resolve() for p in a.a], [p.resolve() for p in a.b]
    A_runs, B_runs = [load(p, sA) for p in A_paths], [load(p, sB) for p in B_paths]
    stage_of = {**{p: sA for p in A_paths}, **{p: sB for p in B_paths}}
    allr = A_runs + B_runs
    insts = sorted(i for i in A_runs[0] if all(i in R and R[i]["exec_ok"] == "True" for R in allr))
    ref = A_runs[0]
    iter0_same = sum(len({script(p, "iter0", i) for p in A_paths + B_paths}) == 1 for i in insts)
    revised = lambda p, i: script(p, "iter0", i) != script(p, stage_of[p], i)  # noqa: E731
    rev_any = [i for i in insts if any(revised(p, i) for p in A_paths + B_paths)]
    subsets = {"all": insts,
               "organic": [i for i in insts if ref[i]["group"] == "organic"],
               "manufactured": [i for i in insts if ref[i]["group"] == "manufactured"],
               "reliable": [i for i in insts if ref[i]["reliable"] == "True"],
               "revised_in_any_run": rev_any}

    report = {"plan": PLAN, "A": [p.name for p in A_paths], "B": [p.name for p in B_paths], "stage": {"A": sA, "B": sB},
              "n_instances": len(insts), "n_iter0_identical_across_all_runs": iter0_same,
              "revision_rate": {"A": [round(sum(revised(p, i) for i in insts) / len(insts), 4) for p in A_paths],
                                "B": [round(sum(revised(p, i) for i in insts) / len(insts), 4) for p in B_paths]},
              "per_sample": {}}
    finals = lambda paths: {i: tuple(script(p, stage_of[p], i) for p in paths) for i in insts}  # noqa: E731
    fa, fb = finals(A_paths), finals(B_paths)
    same_all = frozenset(i for i in insts if len(set(fa[i] + fb[i])) == 1)
    report["n_final_identical_across_all_runs"] = len(same_all)
    report["samples_averaged"] = {k: run_families(A_runs, B_runs, v, same_all) for k, v in subsets.items()}
    for k in range(min(len(A_runs), len(B_runs))):
        same_k = frozenset(i for i in insts if fa[i][k] == fb[i][k])
        report["per_sample"][f"sample{k + 1}"] = run_families([A_runs[k]], [B_runs[k]], insts, same_k)
    # secondary: each arm's own iter0 -> final change, samples averaged
    report["within_arm_iter0_to_final"] = {}
    for arm, paths in (("A", A_paths), ("B", B_paths)):
        firsts = [load(p, "iter0") for p in paths]
        lasts = [load(p, stage_of[p]) for p in paths]
        unrevised = frozenset(i for i in insts if all(not revised(p, i) for p in paths))
        report["within_arm_iter0_to_final"][arm] = run_families(firsts, lasts, insts, unrevised)

    if iter0_same != len(insts):
        print(f"WARNING: iter0 differs across runs for {len(insts) - iter0_same} instances; "
              f"the arms are not cleanly paired")
    dst = a.out or (PROJECT_RUNS / "_analysis" / f"{PLAN['name']}_ablation.json")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(report, indent=1))

    print(f"plan: {PLAN['name']} (fixed {PLAN['fixed_utc']})\nA: {report['A']}\nB: {report['B']}\nstages A {sA} / B {sB}; {len(insts)} instances "
          f"executed in all runs; iter0 identical in all runs: {iter0_same}; revision rate A {report['revision_rate']['A']} "
          f"B {report['revision_rate']['B']}")
    for sub in ("all", "revised_in_any_run"):
        print(f"\n== samples averaged, {sub} (n={len(subsets[sub])})  [B - A; confirmatory = primary/all]")
        for fam, res in report["samples_averaged"][sub].items():
            for m, r in res.items():
                if r["p_sign"] is None:
                    print(f"  {fam:11s} {m:22s} all ties")
                    continue
                lab = "B lower/higher/tie" if fam == "no_direction" else "B better/worse/tie"
                print(f"  {fam:11s} {m:22s} {lab} {r['B_better']:3d}/{r['B_worse']:3d}/{r['ties']:3d}  "
                      f"mean d {r['mean_delta']:+.4f} CI {r['mean_delta_ci95']}  p {r['p_sign']:.3g}  "
                      f"Holm {r['p_holm']:.3g}{'  *' if r['significant'] else ''}")
    print(f"\nwrote {dst}")


PROJECT_RUNS = Path(__file__).resolve().parents[1] / "runs"

if __name__ == "__main__":
    main()
