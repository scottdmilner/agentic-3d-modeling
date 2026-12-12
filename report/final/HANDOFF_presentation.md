# Handoff: final presentation (written 2026-12-09 ~19:00 UTC)

You are picking up the slides for the CS329Z final presentation. **The talk is at 23:00 UTC on 2026-12-09.** The plan agreed with the user: **results freeze at 21:00 UTC**, deck work runs 21:00–22:30, then a buffer.

Read in this order:
1. `AGENTS.md` (project rules, glossary of condition labels B0/B1/L1/L1−facts/R1−facts/B1+apiref/B1+T3/J1, worker usage).
2. `report/final/slides_outline.md` (draft outline: storyline, 13 slides plus backups, figure sources per slide). The user will edit it with you.
3. `PAPER_NOTES.md` §1 (framing, including the part-structure ordering), §3 (every result with run IDs: start at "Scaled runs", "Ablations", then the B1+apiref, B1+T3, J1 entries, "Judge feedback analysis", the metrics_v2 section), §4 (3DHarnessBench comparison, verified), §5 (known issues/confounds that must be disclosed).
4. `TODO.md` (run list and costs).

## User preferences (standing)
- **Ask before running anything at scale** (any full run or full metric pass, even a free one). Small validations are fine.
- Results first, writing later. Keep this machine light (`nice`); the worker (`ssh worker`) is for big runs.
- **Part-structure ordering** (PI): floating/gap < touching ≈ penetrating (penetrating slightly better) < merged into one mesh with proper topology. Which parts should be one mesh is semantic (table legs vs couch cushions). So **penetration and part count have no better/worse direction**; gaps (floating_parts, n_islands) do; merge quality = quad flow.
- Sinking parts into each other is not inherently bad (helps Chamfer/visuals). Don't call it "gaming"; call it "fix mechanism".
- No ground-truth information may enter the loop (the 3DHarnessBench overfitting failure mode). Every run passes `harness/check_no_gt.py`.
- Every number on a slide must trace to a run ID / analysis JSON. Labels must match the glossary.

## Still running at handoff time
| Job | Where | What finishing looks like | Then |
|---|---|---|---|
| **J1, 2 samples — ON HOLD** (suspended on the worker at 66/212 each, 18:56 UTC; direct Gemini key out of credit; resume per `runs/_launch_logs/J1_ON_HOLD_README.txt` on the worker after topping up, or rerun via OpenRouter) | worker: `runs/*_J1_init_g36flash_212_s{1,2}`, logs `runs/_launch_logs/J1_init_g36flash_212_s{1,2}.log` | log line `j1 done runs/...` (expected ~20:15–20:30 UTC) | pull each with `harness/bin/sync_worker.sh pull <run_id>` (6 GB each; or rsync only `scores/`, `loop/*/iter*.verdict.json`, `summary.json`, `loop_results.json` if short on time), then `python3 harness/analyze_ablation.py --plan judge_j1 --a runs/20261209T094136Z_R1nofacts_init_g36flash_212_s1 runs/20261209T094136Z_R1nofacts_init_g36flash_212_s2 --b <J1 s1> <J1 s2> --out runs/_analysis/judge_j1.json`. Needs `scores/per_instance_extra.csv` in the J1 runs (the chain makes it). Record in PAPER_NOTES under the J1 entry. |
| **Clay pass** for B1+apiref and B1+T3 (attempt0/iter0) | this machine, `/private/tmp/claude-501/s/731310151879/scratchpad/clay_local2.sh`, log `clay_local2.log` there | log line `all done` | rerun `cd harness && python3 analyze_apiref.py --plan t3 --a ../runs/20261209T020459Z_L1_g36flash_212 --b ../runs/20261209T163105Z_B1T3_g36flash_212 --out ../runs/_analysis/t3.json` to fill the pending `dinov3_clay`; optionally `--plan apiref` exploratory look at dinov3_clay (post hoc there). Then `nice python3 report/final/results_table.py`. |

If J1 isn't done by 21:00, present it as "running; early sanity check" using the early-check graphic (below) and say so.

## Headline results (details + run IDs in PAPER_NOTES §3)
- **NEW, strongest result (20:25 UTC): topology capability ladder** (60-instance subset, OpenRouter route, pre-registered):
  - **asked (rung 2):** bad loop ends 40/10 (Holm 5e-5), high valence 29/12 (Holm 0.012);
  - **repaired with own-output topology facts (rung 4):** bad loop ends 49/0 (Holm 7e-15, 40.2 → 3.1 per 100 edges), high valence 33/8;
  - **shape no-harm** holds in both (Chamfer, F@2%, dinov3_clay all n.s.);
  - **story:** the default and every judge condition leave topology untouched because no signal asks for it; when asked or told, the model can do it;
  - **caveats:** single sample; rung 4 can simplify detail (pineapple, fish examples); OpenRouter route (direct Gemini prepay ran out at ~18:56).
  - Sanity graphic: `/private/tmp/claude-501/s/731310151879/scratchpad/ladder_check/ladder_check.png`.
- **Executability:** B0 57.5% → B1 98.1% (retries). First attempt: B1+apiref 69.3% (p 0.012), B1+T3 72.2% (Holm 0.009); gains concentrated in manufactured objects. Invented-API failures halve. Caveat: both prompts also cut material code (79% → ~40% of scripts).
- **Judge loop (L1):** removes floating parts (1.68 → 0.30 mean, post-retry common set); shape barely moves. Fix mechanisms: fused/sunk/deleted (gallery panel 4).
- **Axis-2 ablations null:** facts vs no facts (Chamfer 54/53), Cycles vs clay+part-id renders (52/62); every metrics_v2 family null. Sensitivity: renders rule out > ~35% of the loop's own Chamfer effect; facts null is weak.
- **Judge behavior** (1,820 verdicts): focus floating 30% / shape 22% / missing 17%; missing-part and shape feedback is followed by real gains; floating feedback fixes the count not the shape; facts make the judge ask to embed parts.
- **B1+T3 helpers:** Chamfer better 124/82 (Holm 0.017), first-attempt exec +14.6 pts; primary topology family not significant after Holm, **but where helpers are used (26% of scripts) bad loop ends improve 38/13** (exploratory, self-selected). Helper issues found: lathe caps vessels solid; helper objects often lack materials.
- **No topology signal reaches the creator in any judge condition** → the "next step" slide (own-output topology facts naming the helper to use).

## Figures and tables (all script-generated)
- Results table: `report/final/tables/main_results.{md,tex,json}` from `report/final/results_table.py` (use the **post-retry common set**, n=205, for loop/ablation rows; includes T3).
- Gallery: `report/final/gallery/panel{1..7}*.png` + `README.md` (selection rules), from `report/final/make_gallery.py` (`.vision-venv/bin/python`). Panel 6 = T3 topology gains; panel 7 = what the judge sees.
- Temporary sanity-check graphics (scratchpad, not durable; regenerate from the scripts next to them if needed):
  - T3 spot check: `/private/tmp/claude-501/s/731310151879/scratchpad/t3_spot/t3_spotcheck.png`
  - J1 smoke: `/private/tmp/claude-501/s/731310151879/scratchpad/j1_probe.png` (`j1_probe_graphic.py`)
  - J1 early check: `/private/tmp/claude-501/s/731310151879/scratchpad/j1_early_check.png` (`j1_early_graphic.py`)
  - Clay metric validation: `/private/tmp/claude-501/s/731310151879/scratchpad/clay_test/clay_side_by_side.png`
- **Figures still to build ("A", user wants careful design; not started):** proposed four, awaiting the user's OK: (1) executability ladder (B0 → B1, +apiref, +T3 first attempt), (2) forest plot of between-arm CIs vs the within-arm loop effect (`runs/_analysis/power.json`, `facts_ablation_s1s2.json`, `renders_r1_ablation.json`), (3) T3 split by helper use (numbers in PAPER_NOTES B1+T3 entry; recompute from `per_instance*.csv`), (4) ground-truth vs generated quad flow by group (metrics_v2 section). Put scripts in `report/final/`.

## Analyses and their outputs (`runs/_analysis/`)
`facts_ablation_s1s2.json`, `renders_r1_ablation.json`, `power.json`, `metrics_v2_facts.json`, `metrics_v2_renders.json`, `apiref.json`, `t3.json`, `t3_original.json` (pre-amendment plan), `judge_calibration.json`, `judge_traces.json`, `judge_j1.json` (after J1). Pre-registered plans live in `harness/analyze_ablation.py` (facts, renders_r1, metrics_v2, judge_j1) and `harness/analyze_apiref.py` (apiref, t3), each with timestamps and logged amendments.

## Caveats that must appear on slides
- Single samples for B1+apiref and B1+T3. metrics_v2 and all trace/subgroup analyses are post hoc/exploratory.
- Material confound in image metrics (and blown-out white Cycles judge views for material-less objects) — see §5; clay metric is the fix for evaluation.
- T3 plan amendments (n_islands replaced penetration in primary; dinov3_clay added) were made before the full T3 run was seen; original-plan result is reported too and reaches the same conclusion.
- Judge accepts sometimes violate their own accept rule (accepted with medium issues).

## Costs (API, USD; summary.json of each run)
L1_212 $22.51 · facts s2 $5.29 · L1−facts $7.55 + $7.09 · R1−facts $7.49 + $6.64 · B1+apiref $16.52 · B1+T3 $16.26 · smokes ~$1 · J1 ~$15 (pending). Judge-ablation runs inherited L1_212's $17.27 attempt0+iter0 spend.
