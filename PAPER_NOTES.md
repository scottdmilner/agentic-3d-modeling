# Paper & presentation notes

A running list of claims, results, comparisons and caveats for the final paper and presentation. Every number must cite a run ID or source file. Mark anything unverified with **[verify]** and anything pending with **[fill in]**. Agents: see the "Paper notes" section of `AGENTS.md` for how to edit this file.

Started 2026-12-08 from the planning conversation. Writing time is available after the results deadline; results come first.

---

## 1. Framing / headline story

- **Talk framing (2026-12-09 ~20:40 UTC, `report/final/slides_outline.md` v3).** Reason: the topology capability ladder (§3) shows the creator can build and repair clean topology when asked or given own-output topology facts (bad loop ends 40/10 and 49/0, shape flat). The headline becomes "the bottleneck is the signal, not the model's ability": the judge loop fixes gaps, feedback variants are null, and topology moves only when something asks for or measures it. The facts/renders question stays as the null result that motivates this. Caveats: ladder is 60 objects, one sample, OpenRouter route.

- **Headline: own-output facts and renders for the judge.** Do measured facts about the agent's *own* output, and the choice of render conditions, help a separate judge improve shape quality in **text-to-3D**?
  - The facts are floating parts, penetration, islands, part counts and bbox.
  - Chosen 2026-12-08 over "separate judge vs. self-critique" because of token cost and time.
  - "Separate judge" is therefore a design choice, not a headline claim. No matched self-critique control was run.
- **Executability is mostly solved by error feedback** (≤2 retries). 3DCodeBench Table 1: Gemini 3.5 Flash 0.479 → 0.946; all models 0.69 → 0.97. Error feedback is table stakes in every loop condition, not a contribution.
  - Remaining headroom: first-attempt executability, retries/tokens/$ to reach a running script, and **shape quality once it runs** (retries fix crashes, not geometry).
- **How to judge part structure** (PI clarification, 2026-12-09; replaces any earlier reading of penetration as a harm):
  - **Ordering:** floating (gap) < touching ≈ penetrating (penetrating slightly better) < merged into one mesh with proper topology (e.g. box modeling).
  - **Which parts should be one mesh is semantic.** Table legs and top, a chair frame, a mug and its handle should be one piece. Couch cushions, pillows, drawers, lids and books are separate pieces that touch or overlap.
  - **So:**
    - **Gaps are always a defect.** `floating_parts` and `n_islands` (1 = assembled) have a direction.
    - **Penetration and part count have no direction.** `penetrating_part_frac`, `betti0` and `n_parts`.
    - **Merge quality is measured by quad flow** (`loop_bad_term_per100`).
    - **Whether the segmentation is semantically right is not measured** by any current metric. A held-out VLM audit is possible future work.
  - **Earlier statements to read in this light:**
    - "Penetration lower without facts" (facts ablation, secondary).
    - "Sinking made penetration worse" (judge traces).
    - These describe what the revisions did, not harms.
- **Executability findings apply to cheap models.** In the author's 3DHarnessBench audit (video project), 80/80 frontier-agent scripts ran in Blender 5.0.0 with zero errors.

## 2. Conditions

Canonical labels are in `loop_design.md` §4, with the glossary in `AGENTS.md`.

| Label | Description | Status |
|---|---|---|
| B0 | Upstream baseline: one attempt, then visual self-critique (`vf2`) | n=20 done |
| B1 | Error feedback only, ≤2 retries (`mt2`). L1's `iter0` ≈ B1 | n=20 done; at 212 via L1_212 iter0 |
| L1 | B1, then a separate judge (Gemini 3.6 Flash, low thinking) sees renders + own-output part facts, ≤3 rounds, do-no-harm revert | n=20 ×3, 212 done |
| L1−facts | L1 with part facts removed from **both** judge and creator; the judge prompt keeps the same defect guidance, phrased as things to look for in renders | **running on the worker** from L1_212's iter0 (`--init-from`): `20261209T055554Z_L1nofacts_init_g36flash_212`. Smoke test `20261209T055232Z_L1nofacts_smoke_init` (4 instances, $0.15) passed |
| R1 | L1 with clay + ortho + part-id renders | n=20 done (without legend) |
| R1+legend | R1, and the judge also gets the part-id color legend | planned; needs `run_loop.py` change |
| L1+apiref | L1 with upstream Blender 5.0 API reference in the creator prompt | optional |
| `validate_script` | Static API checker, scored offline by recall on known API failures | optional, $0 |

## 3. Results

### Midway findings (carry over)
Sources: `harness/3DCODEBENCH_NOTES.md`, `TODO.md`.

- **Replay of published Gemini 3.5 Flash outputs reproduces 3DCodeBench** (exec, Chamfer, SigLIP, VF Δ). `runs/20261106T135631Z_replay_gemini-3.5-flash`.
  - 114/212 fail to execute: 47% API drift, 42% invented API, 6% bmesh state errors, 4% logic bugs (mostly API misuse).
  - 41% of failures are in material/shader code, which the benchmark strips before scoring. That's ≈22% of *all* outputs lost to code that can't affect the score.
- **Upstream Chamfer "yaw-min" rotates about the wrong axis.** It spins Y-up GLBs about Z, so it tries the object on its side and upside down, never turntable yaw. Upstream picks an upside-down match for 32/97.
  - With true yaw (`cd_trueyaw`, `harness/chamfer_trueyaw.py`): mean CD 0.038 vs. upstream 0.068.
  - Examples: Fork 0.584 → 0.008, Spatula 0.293 → 0.001, TV 0.329 → 0.007.
  - It **reverses the organic/manufactured Chamfer gap:** manufactured 0.094 → 0.023, organic 0.040.
  - Source: `runs/20261106T135631Z_replay_gemini-3.5-flash/text_to_3D/_metrics/chamfer_axis_check.json`.
- **Upstream visual self-feedback leaves shape unchanged:** Chamfer 0.0686 → 0.0685; 13 better, 16 worse, 39 unchanged.
  - **Re-scored with our metrics and sign test** (2026-12-09 ~20:30 UTC, `report/final/vf_replay_compare.py` → `runs/_analysis/vf_replay_compare.json`; local, no API calls). Same replay run, single → vf2:
    - cd_trueyaw 27 better / 34 worse / 13 tied (n=74, p 0.44); reliable 24/32 (n=68, p 0.35).
    - floating_parts 8/5 (n=75, p 0.58).
    - Our L1 within-arm effect (2 samples, iter0 → iter3, from `facts_ablation_s1s2.json`): cd 42/31 (p 0.24), floating 19/4 (p 0.003).
    - **Indirect, not matched:** different model (published 3.5 Flash outputs vs 3.6), different start (single attempt vs after retries), different instance sets. Use it only as "neither harness moves shape consistently; only the separate judge with part facts consistently removes gaps."
- **Image metrics disagree on the organic/manufactured ordering:** SigLIP favors organic, DINOv3 manufactured. Report all metrics per group.
- **Quad ratio is saturated** (≈0.98 for baseline and GT), and the baseline does not interpenetrate more than the Infinigen GT. The defect vs. GT is floating parts and islands. Evaluate structure on *absolute* part metrics (`harness/part_analysis.py`), not closeness to GT.

### n=20, Gemini 3.6 Flash, one sample
| Run | Result | Cost | Run ID |
|---|---|---|---|
| B0 | 10/20 execute (6 invented API, 1 drift, 1 bmesh, 2 logic) | $1.40 | `20261107T002525Z_b0_g36flash_20` |
| B1 | 14/20 first attempt → 19/20 final; $0.076 per executed output (B0 $0.106). BushCoral rescued as 60 floating parts | $1.44 | `20261107T022041Z_b1_errfb_g36flash_20` |
| L1 | 18 ran; judge accepted 11 at round 1, revised 7. On the 7: cd_trueyaw 0.042 → 0.025 (6/7 better), floating parts removed, SigLIP/DINOv3 flat | $2.45 | `20261107T035136Z_L1_g36flash_20` |
| R1 | 6 revised, 5/6 better on cd_trueyaw, floating parts removed. **Ran without part-id legend** | $2.15 | `20261107T044150Z_R1_clay_partids_g36flash_20` |
| L1 smoke | LeafPalmPlant: CD 0.078 → 0.054, SigLIP 0.762 → 0.855, DINOv3 0.485 → 0.603 (n=2, anecdotal) | $0.16 | `20261107T024215Z_L1_smoke2` |

- **Executability at n=20 is noise:** B0 and B1 first attempts agree on only 10/20.

### Scaled runs (2026-12-08/09)
- **L1_212:** `20261209T020459Z_L1_g36flash_212`, $22.51. Gives B1 (iter0) and L1 (final) at 212. **[fill in when scoring finishes]**
  - Mid-run change: a `part_analysis.py` zero-area guard was added at 02:17 UTC after Boulder_seed0 hit a ZeroDivisionError (`NOTES_midrun_changes.txt`).
- **L1 repeat samples on the n=20 set:** `20261209T033256Z_L1_g36flash_20_s2` ($2.30) and `20261209T033310Z_L1_g36flash_20_s3` ($1.98). Together with `20261107T035136Z_L1_g36flash_20` that's 3 samples. **[fill in]**

### Ablations
- **Design: ablations start from L1_212's iter0** (`run_loop.py --init-from`). Facts can't affect iter0, so both arms start from the byte-identical script. That removes first-attempt sampling noise from the comparison and skips 77% of the cost ($17.27 of L1_212's $22.51 was generation up to iter0). The per-instance budget counts the inherited iter0 cost, for parity with L1. Methods text should say the arms share iter0 and differ only in the judge rounds.
- **L1_212 (facts arm)**, scored 2026-12-09:
  - Stage means over executed instances: exec 57.5% (attempt0) → 98.1% (iter0, = final). Final cd_trueyaw median 0.0237 / mean 0.0415, SigLIP-2 0.814, DINOv3 0.536. Mean floating parts 1.68 (iter0) → 0.22 (final).
  - Paired iter0 → final on the 64 revised instances: cd_trueyaw better/worse 36/28 (sign p = 0.38); SigLIP-2 26/38; DINOv3 38/26; `dinov3_centered` 40/24 (p = 0.06). **The n=20 pilot (6/7 better) did not replicate.**
  - Fix-mechanism audit, 21 revised with floating parts at iter0: sunk 9 (cd_trueyaw 3 better / 6 worse), attached 7 (4/3), fused 4 (3/1), unchanged 1. 10/21 removed their floating parts while cd_trueyaw got worse.
- **L1−facts:** `20261209T055554Z_L1nofacts_init_g36flash_212`. Generated on the worker for $7.55 (+$17.27 inherited), scored with `score_dedup.py` (126/1,060 computed).
  - Own iter0 → final, 87 revised: cd_trueyaw 50/37 (p = 0.20); DINOv3 58/29 (**p = 0.0025**); `dinov3_centered` 60/27 (**p = 0.0005**); SigLIP-2 46/41. 16 had floating parts at iter0: sunk 7, fused 3, unchanged 3, attached 2, deleted 2.
- **Facts vs no facts, paired at the final stage** (`harness/compare_arms.py`, B = no facts, A = facts; output in the L1−facts run's `scores/compare_vs_…json`). 208 instances executed in both, with byte-identical iter0. The judge revised 64 (facts) vs 87 (no facts), 100 in either.
  - **Shape: no difference.** cd_trueyaw 50/50 ties excluded (p = 1); cd_rot24 53/47.
  - **Images: no-facts slightly better on the 100 revised-in-either.** SigLIP-2 62/38 (p = 0.021), DINOv3 60/40 (p = 0.057), centered versions p = 0.09 / 0.06. Not significant over all 208 (p ≈ 0.3–0.5). Unadjusted for ~12 metrics × 5 subsets, so treat it as suggestive.
  - **Defects: facts trade floating parts for penetration.** Facts arm: fewer floating parts (mean 0.22 vs 0.49; instances worse without facts 10 vs better 3, p = 0.09) and fewer islands (1.37 vs 1.79), but more penetration (0.26 vs 0.23; no-facts lower on 31 vs 15 instances, **p = 0.026**). This matches the audit, where sinking is the most common fix.
  - **Confound:** without facts, the judge revises more often (87 vs 64), so no-facts gains may come from more revision rounds rather than from lacking facts.
  - **Reading:** a separate judge looking at renders improves DINOv3 on what it revises. Measured own-output facts add nothing on held-out shape or image metrics.
    - On structure, the facts resolve the defect they name (floating), most often by sinking or fusing. That's a legitimate fix with mixed Chamfer effects: sunk 3/6 with facts, 4/3 without.
    - So they trade floating parts for penetration instead of moving toward clean connected geometry. That's a shortfall against the topology/modeling-practice goal, not an error.
    - One sample per arm.
- **Second samples of both arms** (launched 2026-12-09 08:00 UTC on the worker, both from L1_212's iter0, `BLENDER5_THREADS=1`, 6 workers each; chain script `runs/_launch_logs/s2_chain.sh` on the worker runs loop → `score_dedup.py` → fix-mechanism audit): `*_L1_init_g36flash_212_s2` (facts) and `*_L1nofacts_init_g36flash_212_s2` (no facts). Purpose: separate run-to-run variance in the judge rounds from the facts effect.
  - Results: facts s2 `20261209T080027Z_L1_init_g36flash_212_s2` ($5.29; 198 done / 9 max_iters / 5 never executed) and no-facts s2 `20261209T080027Z_L1nofacts_init_g36flash_212_s2` ($7.09; 190 / 17 / 5). Both no-GT **PASS**. Both pulled back in full to `runs/` (scores identical to the light copies used for the first analysis).
- **Confirmatory result (pre-registered, `runs/_analysis/facts_ablation_s1s2.json`)**: 2 samples per arm, 208 instances, iter0 identical in all 4 runs. 101 instances ended with the identical script in all runs, so they tie exactly (amendment 1, below).
  - **Primary, facts vs no facts: null.** cd_trueyaw no-facts better/worse 54/53 (Holm p = 1). dinov3_centered 55/52 (Holm p = 1). The bootstrap mean for dinov3_centered is slightly positive, +0.0052 [0.0008, 0.0099], so a few large gains with no consistent direction.
  - **Secondary:** penetration is lower without facts, 36/19, mean −0.026 [−0.045, −0.008], Holm p = 0.060 (sample 1 p = 0.026, sample 2 p = 0.17). It's concentrated in manufactured objects (21/6, p = 0.006) vs organic (15/13). Floating parts are fewer with facts, 4/11, Holm p = 0.12.
  - **Revision rate is stable across samples:** facts 30.8% / 30.8%, no facts 41.8% / 39.4%.
  - **Within-arm iter0 → final (secondary):**
    - **No facts:** cd_trueyaw 62/36 (**Holm p = 0.011**), dinov3_centered 64/34 (**Holm p = 0.006**), floating parts 14/2 (**Holm p = 0.008**), penetration 28/22 (n.s.).
    - **Facts:** cd_trueyaw 42/31 (Holm p = 0.24), dinov3_centered 46/27 (Holm p = 0.069), floating parts 19/4 (**Holm p = 0.005**), penetration *up* 14/26 (p = 0.08).
  - **Reading:**
    - The separate judge looking at renders significantly improves both shape and image similarity over the first running script, and removes floating parts visually.
    - Adding measured own-output facts does not do better head-to-head on shape or image. It removes floating parts at least as reliably, at the cost of more penetration (borderline, mostly in manufactured objects).
    - Caution: "significant within one arm and not the other" is **not** a significant difference between arms. The head-to-head test is null.
  - **Amendment 1 (09:40 UTC, after seeing sample 2)**: identical-script ties. A metric-free implementation fix: L1_212's later stages were re-scored, not copied, so the same object showed MPS jitter or unseeded-geometry noise as tiny wins and losses. Means were unchanged; tie counts were corrected. Logged in `PLAN["amendments"]`.
- **R1−facts (render ablation, axis 2):** the no-facts judge sees clay (turntable4 + ortho3) and part-id renders instead of the default Cycles look.
  - Config `harness/loop/configs/R1_nofacts.yaml`. Judge prompt `judge_system_nofacts_renders.txt` = the no-facts prompt plus one paragraph explaining clay, ortho and part-id renders (part-id colors are a diagnostic, not materials).
  - Pre-registered plan `renders_r1` in `harness/analyze_ablation.py` (fixed 09:38 UTC, before the 09:39 smoke test and any data; an earlier note said 10:05, corrected from the session log): A = L1−facts s1+s2, B = R1−facts s1+s2, same families/test/correction.
  - Smoke test `20261209T093940Z_R1nofacts_smoke_init` (4 instances, ~$0.12) passed. In it, the clay judge rejected AgaveMonocot, which the Cycles judge had accepted ("thin radiating rods").
  - Two samples launched 09:41 UTC on the worker (`s2_chain.sh`): `20261209T094136Z_R1nofacts_init_g36flash_212_s1` ($7.49 new + $17.27 inherited iter0) and `_s2` ($6.64 new). Both pass `check_no_gt.py`. Analysis: `runs/_analysis/renders_r1_ablation.json`.
  - **Confirmatory result: null.** n = 208 instances executed in all four runs, iter0 identical in all 208, 94 with identical final scripts in all runs (ties).
    - Primary (Holm): cd_trueyaw R1 better/worse 52/62 (p 0.40, Holm 0.80, mean Δ +0.0001, CI [−0.0009, 0.0011]); dinov3_centered 53/61 (Holm 0.80).
    - Secondary: penetrating_part_frac 23/38 (p 0.072, Holm 0.14), a non-significant lean toward *more* penetration with clay renders; floating_parts 6/5 (Holm 1).
    - Organic: cd 30/31, dino 30/31. Manufactured: cd 22/31 (p 0.27), dino 23/30. Reliable: cd 48/58 (p 0.38). Nothing significant in any subset.
    - Per sample: s1 cd 51/55, s2 cd 38/57 (p 0.064), so they agree in direction (slightly worse) but neither is significant.
  - **Revision rate is lower with clay renders:** R1−facts 37.0% / 34.6% vs L1−facts 41.8% / 39.4%. The clay judge accepts more often, though the smoke test made it look stricter on one instance.
  - **Within-arm iter0 → final (exploratory):** R1−facts cd 52/33 (Holm 0.10), dino 47/38 (n.s.), floating 14/4 (Holm 0.062). This is weaker than L1−facts on the same instances (cd 62/36 Holm 0.011, dino 64/34 Holm 0.006, floating 14/2 Holm 0.008). The same caution applies: these are not a between-arm test.
  - **Fix-mechanism audit** (`gaming_audit.py`, run on the worker): s1 has 77 revised (62 had no floating parts at iter0; sunk 4, attached 3, fused 3, deleted 2); s2 has 72 revised (sunk 5, attached 4, fused 2, deleted 2). The held-out cd_trueyaw improves on the revised instances (s1 47/30, p 0.068; s2 41/31, p 0.29).
  - **Interpretation:** for this judge, swapping the Cycles look for clay + ortho + part-id views neither helps nor hurts shape or part structure. Combined with the facts result, both axis-2 manipulations (adding measured facts, changing the renders) are null head-to-head. The default Cycles-render, no-facts judge has the strongest within-arm improvement of the four conditions.
- **Sensitivity of the null results** (`harness/power_analysis.py` → `runs/_analysis/power.json`; post-hoc, not pre-registered):
  - **Sign-test sensitivity:** with ~107–114 non-tied instances, the primary sign tests have 80% power only if B wins at least ~65% of the non-tied instances (alpha 0.025, the first Holm step). They can't detect a small but consistent shift. For floating parts (11–15 non-tied) only a win share above ~90% is detectable, so the secondary floating-parts tests are uninformative.
  - **Renders (R1−facts vs L1−facts):** the cd_trueyaw CI [−0.0009, +0.0011] rules out a between-arm difference larger than ~35% of the loop's own iter0 → final Chamfer effect. For dinov3_centered the bound is ~50–55%. This is a reasonably tight null.
  - **Facts (L1−facts vs L1):** the cd_trueyaw CI is as wide as the loop's own effect (85–105%), so this null is weak. It can't rule out a facts effect as large as the whole loop's.
  - **Facts, exploratory:** the dinov3_centered mean-difference CI [+0.0008, +0.0099] excludes 0, favoring *no facts*, even though the pre-registered sign test is null (wins 55/52). The difference is in magnitude, not in how often. It's consistent with the penetration result (CI [−0.045, −0.008]). Report it as exploratory only.
  - The "fraction of the loop's own effect" figure is meaningless for penetration, because the within-arm penetration change is ≈ 0.
- R1+legend is superseded by R1−facts: no facts means no part ids in text to map colors to. (L1+apiref), (`validate_script` recall) optional.
- Fix-mechanism audit: done for L1_212 and L1−facts (results above).

### Executability at 212 (Gemini 3.6 Flash, L1_212 stages; secondary story)
- **First attempt:** 90/212 fail to execute (exec 57.5%). Error feedback (≤2 retries) rescues 86 of them, leaving 4 failing (iter0 exec 98.1%; plus 1 harness error).
- **Failure kinds** (`harness/failure_breakdown.py` on `snapshots/attempt0`, output in its `_metrics/failure_breakdown.json`): invented API 45 (50%), API drift 28 (31%), Python logic 14 (16%), bmesh state 3 (3%). **81% are Blender API errors** (3.5 Flash replay: 89%).
- **Failure domain:** geometry 53%, other 32%, **material 14%** (3.5 replay: 41%). So for 3.6, material-code failures no longer dominate; L1+nomat is less relevant.
- **`validate_script` offline recall (2026-12-11; exploratory, post hoc: the checker was built after these failures were known).** `harness/validate_script.py` is a static AST checker (no Blender at check time) against `harness/blender_api_inventory_5.0.0.json`, dumped by live introspection of Blender 5.0.0 (`harness/blender_api_dump.py`: 2,435 ops, 80 bmesh ops, 526 node types, sockets per node, 55 modifier types with their properties). It checks op names, kwargs and static enums; bmesh op names and kwargs; `nodes.new` types; modifier/constraint types; socket keys on nodes typed by a same-scope `nodes.new` / default-name lookup; modifier attributes and enum assignments; imported-module attributes. Findings inside `try` bodies, `in`-tested socket keys, `.inputs.get()` and dead version branches (`elif 'Clearcoat' in bsdf.inputs:`) count as guarded, not flags. Fixtures `harness/tests/validate_script_test.py` 19/19. Evaluation `harness/eval_validate_script.py` → `runs/_analysis/validate_script.json`. "Caught" = a finding on the traceback's failing line.
  - **Gemini 3.6 Flash first attempts** (L1_212 attempt0, 90 ERR_EXEC): caught 54/90 (60.0%); any flag 57/90. API errors 52/73 (71%): drift 20/28, invented 32/45; Python logic 2/14, bmesh state 0/3. Manufactured 36/50 (72%), organic 18/40 (45%).
  - **3.5 Flash replay** (114 ERR_EXEC): caught 77/114 (67.5%); any flag 87/114. API errors 77/102 (75%): drift 40/54, invented 37/48; logic 0/5, bmesh 0/7. Manufactured 42/55, organic 35/59. Material-domain 34/47.
  - **Flags on scripts that ran (false positives):** 0/122 (3.6 attempt0), 1/86 (new iter0 scripts; a dead `except` fallback in Pot), 0/98 (3.5 replay).
  - **Misses:** RNA attributes on objects it can't type statically (`Mesh.calc_normals`, `Mesh.use_auto_smooth`, `Material.shadow_method`, `BMFace.calc_center`), enum assignments on non-modifier structs (Math `ATANN`, text align `MIDDLE`), socket lookups on nodes it can't type, and all runtime bmesh-state / Python-logic errors. The optional looser `--attrs` tier adds 4 (3.6) and 4 (3.5) catches at the same 0–1.2% flag rate on scripts that ran.
  - **Reading:** a pre-execution check could have caught about 60% of the 3.6 first-attempt crashes with almost no false alarms. That is an upper bound on what the "validate before running" tool could save: it would still have to make the model fix the flagged call. Not tested in the loop.

- **API reference, B1+apiref (2026-12-09)**: `runs/20261209T140746Z_B1apiref_g36flash_212`, **$16.52**, run on the worker. The B1 protocol with the upstream Blender 5.0 API reference in the creator prompt, against L1_212's attempt0/iter0 (same prompt minus the reference). Pre-registered plan `harness/analyze_apiref.py`, fixed 14:01 UTC before the smoke test. No-GT check PASS. Output: `runs/_analysis/apiref.json`.
  - **Primary, first-attempt executability: 57.5% → 69.3%** (+11.8 pts, CI [+3.3, +20.3]). Instance-level 58 gained, 33 lost, exact McNemar p = 0.012. **Significant.** Reliable subset: 57.6% → 70.2% (+12.6 pts, p = 0.013).
    - **Manufactured: 51.9% → 70.2%** (32/13, p = 0.007). **Organic: 63.0% → 68.5%** (26/20, p = 0.46, n.s.). The reference helps where invented and drifted API are most common.
  - **Secondary:**
    - Creator calls to reach a running script: 1.56 → 1.36 (68/37 instances fewer calls, Holm 0.010); manufactured −0.32 calls (Holm 0.004).
    - Final (iter0) exec 98.1% → 99.5%, n.s. (4/1); retries already rescue nearly everything.
    - $ to a running script: −$0.0035 per instance, n.s. (Holm 0.61). The ~4.7k-token reference roughly offsets the saved retries.
  - **First-attempt failures** (`failure_breakdown.py` on `snapshots/attempt0`): 90 → 64. Invented API 45 → 23 (halved); API drift 28 → 22; Python logic 14 → 11; bmesh state 3 → 8; material-domain failures 13 → 5. **The reference mostly fixes invented API, less so drift.**
  - **Shape and structure at iter0** (exploratory, conditional on executing in both arms): no differences. cd_trueyaw 113/94 (p 0.21), dinov3_centered 111/96, floating parts 19/16, penetration 73/63.
    - Post hoc and not in the apiref plan: the metrics_v2 columns at iter0 are also flat (F@2% 114/93, p 0.16; high valence 88/94). Bad loop ends lean better with the reference (113/85, p 0.055).
  - **Caveat:** one sample per arm. Exec per instance is noisy (n=20 first-attempt exec ranged 0.35–0.60 across samples), but n = 212 with a paired exact test is what AGENTS.md asks for.

- **T3 modeling helpers, B1+T3 (2026-12-09)**: `runs/20261209T163105Z_B1T3_g36flash_212`, **$16.26**, run on the worker. The B1 protocol plus helpers (one-line preamble) and their doc in the creator prompt, against L1_212 attempt0/iter0. Plan `analyze_apiref.py --plan t3`: fixed 16:24 UTC; amendment 1 (17:43, n_islands replaces penetration in primary); amendment 2 (17:54, dinov3_clay added to secondary). No-GT check PASS. Output: `runs/_analysis/t3.json` and `t3_original.json`.
  - **Primary: nothing significant after Holm.**
    - loop_bad_term 110/88 (p 0.135, mean −8.0 per 100 edges, CI [−13.8, −2.2]); high_valence 96/86; floating 26/17; n_islands 35/20 (p 0.058, Holm 0.23).
    - Manufactured: loop_bad_term 60/37 (p 0.025, Holm 0.10).
    - Original pre-amendment plan: same conclusion. Penetration 65 lower / 89 higher (p 0.064, Holm 0.25).
  - **Secondary:**
    - **cd_trueyaw better 124/82 (Holm 0.021)** and **first-attempt exec 57.5% → 72.2% (62/31, Holm 0.010; manufactured 51.9% → 74.0%, Holm 0.008)**. Holm values are from `t3.json` regenerated ~18:52 UTC with dinov3_clay in the secondary family. The earlier 0.017 / 0.009 / 0.007 came from the 5-metric family before the clay pass (superseded 2026-12-09 19:15 UTC).
    - Final exec, F@2% (117/89, p 0.06) and dinov3_centered (102/104) are n.s.
    - **dinov3_clay (material-independent, filled 2026-12-09 ~19:10): 102/101, p 1.** No image-similarity harm once materials are removed. cd_trueyaw stays Holm 0.021.
    - Post hoc for apiref: dinov3_clay 107/97 (p 0.53), also flat.
  - **Exploratory:** creator calls to a running script −0.21 (Holm 0.009); clean_loop_edge_frac better 116/82 (p 0.019).
    - First-attempt failures 90 → 59: invented API 45 → 34, drift 28 → 13, material-domain 13 → 4.
    - Material assignment 38% vs 79% (see §5), so part of the exec gain is less material code, as with apiref.
  - **Helper adoption is the bottleneck:** only 25.9% of iter0 scripts call any helper.
    - Exploratory split by helper use (self-selected, so not causal):
      - **Uses helpers (n=55):** loop_bad_term 38/13 (p 0.0006); shape flat (cd 29/23, F@2% 26/26).
      - **No helpers (n=157):** cd 95/59 (p 0.005), F@2% 91/63 (p 0.03), n_islands 29/14 (p 0.03); loop_bad_term flat (72/75).
    - Reading: the helpers deliver quad topology when used. The doc's good-practice text alone ("one connected mesh per part, no gaps or overlaps") seems to improve shape and assembly. The bundle can't separate the two (a doc-only arm would).
  - **Known helper issues, from the spot check:** lathe() caps both ends, so vessels come out solid; helper objects often have no material.

- **J1, ranked + segmentation judge (2026-12-09; ABORTED 2026-12-11, no result yet):** both samples launched 18:33 UTC on the worker, were SIGSTOPped ~10 min in, and were killed for the worker migration on 2026-12-11. Partial dirs `runs/20261209T183356Z_J1_init_g36flash_212_s{1,2}_ABORTED_worker_migration` (67/68 of 212 instances judged; cost from events.jsonl s1 $2.25, s2 $2.36; no usage.csv). Must be relaunched before the pre-registered plan below can run. Chain: `runs/_launch_logs/j1_chain.sh`.
  - **Prompt:** `harness/loop/prompts/judge_system_ranked.txt`, config `configs/J1_ranked.yaml` (identical to R1−facts except the prompt plus `max_feedback_issues: null`).
    - Step 1: segment the object into same-piece vs separate-piece parts (table legs vs couch cushions).
    - Step 2: rank issues missing > shape (including hollowness) > proportion > gap > merge (same-piece parts built separately; never "push/sink") > detail.
    - No issue cap, no scores, fixes in terms of parts rather than coordinates. Accept if no type 1–4 issue at medium or above remains.
  - **Plan:** `analyze_ablation.py --plan judge_j1`, fixed 18:05 UTC before any J1 run. A = R1−facts s1+s2, B = J1 s1+s2. Primary: cd_trueyaw, dinov3_centered. Secondary: fscore_2_ty, floating_parts, n_islands, loop_bad_term_per100. No direction: penetration, n_parts, betti0. Amendment 1 (18:21): the hollowness line, added after the smoke test.
  - **Smoke test** `runs/20261209T180707Z_J1_smoke_init` ($0.25, 4 instances; no-GT PASS):
    - Every verdict parsed and carried segmentation and issue types. The segmentation is sensible but drifts between rounds (accepted as is).
    - Bird: shape feedback gave cd 0.166 → 0.111.
    - Sofa: 3 rounds of correct "everything floating" feedback that the creator never fixed (islands 16 → 22).
  - **Early sanity check** (first 8 finished of s1; judge clay views; `/private/tmp/…/scratchpad/j1_early_check.png`, temporary):
    - Same accept/send-back decisions as R1−facts on all 8, with fewer, more focused issues.
    - Bed got assembled after one gap issue.
    - Bowl was accepted despite a medium shape issue, against its own accept rule.
    - Early finishers over-represent round-1 accepts (14/17 accepted at round 1).
- **No topology signal reaches the creator in any judge condition** (checked 2026-12-09):
  - The revise prompt carries only the judge's issues (and part facts in the facts arms). No judge view shows edges (no wireframe), and no prompt asks about edge flow, valence or n-gons.
  - That's why no judge condition moves loop_bad_term or high_valence (metrics_v2).
  - The proposed fix is option "B": own-output topology facts (mesh_flow per object), ideally naming the T3 helper to use. Not built; it's the "next step".
- **Material-subgroup check of the render ablation** (exploratory): on the 45 instances whose iter0 has no materials (where Cycles judge views are blown-out white), R1−facts vs L1−facts is null: cd 13/10, dinov3_centered 9/14, floating 4/1 (has-material n = 167 also null). No evidence the blown-out views hurt the L1 judges at the population level, but power is low.
- **apiref exec gain vs material code:** non-material first-attempt failures went 77 → 59, so 18 of the 26 fewer failures are outside material code.
- **Clay image metric** (`dinov3_clay`, `siglip2_clay`; `render_centered.py --shading clay`, `score_extra.py --steps clay`; clay ground truth `runs/20261209T180414Z_clay_gt`):
  - Validation: ground-truth clay vs ground-truth clay = 1.000 on matching views. Ground-truth clay vs the upstream full-material references = only 0.35–0.76 DINOv3, so much of the upstream image metric is materials and background.
  - Computed for L1_212 (attempt0/iter0/iter3: dinov3_clay mean 0.540 / 0.566 / 0.583). B1+apiref and B1+T3 are running locally. The judge-ablation runs were skipped, since their arms share iter0.
  - When the T3 run has it, rerun `analyze_apiref.py --plan t3` to fill the pending secondary metric.
- **Judge-renderer bug** (not fixed, to keep J1 comparable with R1−facts): scripts that call `read_factory_settings(use_empty=True)` remove the World, so the judge's clay/part-id views get a black background instead of gray. The clay-metric renderer was fixed for the same issue.

- **Topology capability ladder (2026-12-09, 60-instance subset `harness/topology_ladder_60.txt`, 30 organic + 30 manufactured, reliable):** all new runs go through **OpenRouter** (`provider: openrouter`, google/gemini-3.6-flash, reasoning effort medium), because the direct Gemini prepay ran out at ~18:56 UTC. Plans in `analyze_apiref.py` (`ladder_instruct`, `ladder_repair`): fixed 18:57 UTC, route amendment 19:16, both before any ladder data. No-GT PASS on all 3 runs. Outputs `runs/_analysis/ladder_instruct.json`, `ladder_repair.json`, `ladder_instruct_vs_direct.json`.
  - **Rung 1′, B1 via OpenRouter** (route-matched baseline): `runs/20261209T192057Z_B1plain_or_ladder60`, $5.13. First-attempt exec 45%, final 95%.
  - **Rung 2, "can it when asked?"** B1+instruct (clean-topology requirements in the creator prompt, no helpers): `runs/20261209T192057Z_B1instruct_or_ladder60`, $6.22. Against rung 1′ (route-matched, confirmatory):
    - **Primary:** **bad loop ends better 40/10 (Holm 5e-5; mean −14.6 per 100 edges)**; **high-valence 29/12 (Holm 0.012)**.
    - **Shape no-harm:** cd 29/24 (p 0.58), F@2% 34/19 (p 0.053), dinov3_clay 30/23; islands 8/5 and floating 6/4 flat.
    - **Exec cost:** first attempt 45% → 35% (9/15, n.s.), final 95% → 93%.
    - **Exploratory:** cage_quad_ratio 42/5 (Holm 2e-7), clean_loop_edge_frac 40/10. Fewer separate parts (n_parts 34 lower / 8 higher), so more merging.
    - **By group:** organic loop 21/3, high-valence 18/2; manufactured loop 19/7 (p 0.03), F@2% 20/8 (p 0.04).
    - Context vs direct-API L1_212 iter0: loop 41/8, high-valence 29/13, cd 33/21.
  - **Rung 4, "can it repair when told exactly what's wrong?"** Up to 2 rounds of own-output topology facts (mesh_flow per object, no judge, no GT); a revision is kept only if its own measured bad loop ends drop. `runs/20261209T192057Z_B1topofacts_or_ladder60_init`, $5.90 new (+$5.17 inherited iter0). Against its own starting script (L1_212 iter0):
    - **Primary:** **bad loop ends better 49/0 (Holm 7e-15; mean 40.2 → 3.1 per 100 edges, Δ −37.1)**; **high-valence 33/8 (Holm 1e-4)**.
    - **Shape no-harm:** cd 23/26, F@2% 24/25, dinov3_clay 23/26 (all p ≥ 0.77); islands 5/5, floating 3/5.
    - **Exploratory:** cage_quad_ratio 45/1, clean_loop_edge_frac 48/1.
    - **By group:** organic 23/0, manufactured 26/0.
    - **Loop stats:** 80 repair rounds, 67 kept. Stops: topology_ok 25, max_iters 30, never_executed 3 (failed in the source), unmeasurable 1 (Boulder zero-area), revision_failed 1.
  - **Reading:** the creator **can** produce much cleaner quad topology when asked (rung 2), and **can repair** its own topology almost every time when given precise own-output measurements (rung 4). Neither costs measurable shape fidelity on average. The default (rung 1) and every judge condition leave topology untouched because nothing asks for it.
  - **Caveats:**
    - Single sample per rung, 60 instances.
    - Rung 4's keep rule optimizes the measured metric, so a revision can "win" by simplifying. A sanity check showed FruitPineapple's scales smoothed away and a Fish body rendering invisibly (still 1,906 faces, probably flipped normals). The aggregate shape metrics don't show harm, but per-instance detail loss exists.
    - Rung 2's prompt slightly lowers first-attempt exec.
    - OpenRouter route for all three. B1-direct vs B1-OpenRouter looked alike in the sanity check, but they weren't tested against each other.
    - Sanity graphic (temporary): `/private/tmp/claude-501/s/731310151879/scratchpad/ladder_check/ladder_check.png` (`ladder_check.py`, `ladder_fetch.sh`).

- **#10 self-critique control and #7 topology facts in the judge loop (2026-12-11, DONE; results below):** both pre-registered in `harness/analyze_ablation.py` (`--plan selfcrit`, `--plan judge_topo`), fixed 19:33 UTC before any run, smoke tests included. All arms `--init-from` L1_212's iter0, **OpenRouter route** (direct Gemini key still out of credit on 2026-12-11; a test call hung on silent retries).
  - **#10, `configs/SC_upstream_or.yaml`** (`feedback_mode: self_critique_upstream` in `run_loop.py`): 3DCodeBench's visual self-critique transplanted onto our loop. Upstream prompts verbatim, upstream renderer (4 turntable Cycles views, 64 spp, 512 px), one creator call critiques its own renders and rewrites, 2 rounds as upstream's vf2, malformed answer stops, a fix that doesn't run reverts and stops, no error retries on fixes. Image names are relabeled in our prompts (`cycles_default_upstream_az45` …) because upstream's `Image_0xx` names match the GT reference names that `check_no_gt.py` flags; the provider never sends names. Compared at each protocol's own final stage (A iter3, B iter2); same-round iter2 vs iter2 is exploratory. This replaces the indirect `vf_replay_compare.json` comparison with a matched one: same model, start script, objects and metrics. It still compares the protocol as a whole (critic identity, prompt, rounds, retry policy).
  - **Comparison arm `configs/L1nofacts_or.yaml`:** L1−facts, route-matched. Chosen over L1 because its judge also sees 4 Cycles turntable views and gets no part facts. Its topology_ladder_60 subset is also #7's baseline.
  - **#7, `configs/L1nofacts_topo_or.yaml`** (`feedback_mode: judge_plus_topology`): the no-facts judge loop, plus own-output topology facts (`mesh_flow`, same text as rung 4) added to the creator's revise prompt whenever bad loop ends > 1 per 100 edges. The loop stops only when the judge accepts AND topology is clean (≤3 rounds); a judge accept with dirty topology sends the topology facts alone. No keep-if-improved rule (unlike rung 4). On the 60. Primary: loop_bad_term, high_valence; shape no-harm secondary.
  - Offline mock (no API, scratchpad) passed for both modes. Smoke tests (4 instances: Bird, Bowl, ArmChair, Sink; this machine; all no-GT **PASS**): `20261211T193813Z_SC_upstream_smoke_init_or` ($0.19), `20261211T193813Z_L1nofacts_smoke_init_or` ($0.47), `20261211T193813Z_L1nofacts_topo_smoke_init_or` ($0.71). Self-critique: Bird's round-1 fix crashed (bmesh `ensure_lookup_table`), reverted and stopped, as upstream does. Judge+topology: Bowl judge-accepted at round 1 with dirty topology, got one topology-only round (5.0 → 0 bad loop ends) and stopped; Sink 122 → 5.9 → 0.1; Bird got worse (20 → 111) under shape rewrites, since there is no keep rule. After the smoke test, `run_loop.py` also logs the failed fix's traceback in `iterK.verdict.json` (`exec_error`; logging only).
  - **Full runs launched 2026-12-11 19:44 UTC on the (new) worker** (`runs/_launch_logs/final_runs_20261211.sh`, `ladder_chain.sh`: loop → score_dedup → check_no_gt → score_extra): `20261211T194453Z_SC_upstream_init_g36flash_212_or`, `20261211T194453Z_L1nofacts_init_g36flash_212_or`, `20261211T194453Z_L1nofacts_topo_init_g36flash_ladder60_or`. All three finished 23:35 UTC, pulled to this machine, `check_no_gt.py` **PASS** on all three, `gaming_audit.py` run. Costs (new API spend, on top of the inherited iter0): SC $9.53 (iter1 $6.18, iter2 $3.36), L1−facts $7.29 (+$17.27 inherited), judge+topology $8.26 (+$5.17 inherited). 208/212 executed at iter0 in both 212 runs (4 never executed, identical across arms).
  - **#10 result: null. Our separate judge and 3DCodeBench's self-critique are indistinguishable on shape and assembly** (`runs/_analysis/selfcrit_ablation.json`, n=208, B = self-critique − A = judge, A iter3 vs B iter2):
    - Primary: cd_trueyaw self-crit better/worse/tie 77/88/43 (mean Δ +0.0012, CI [−0.0022, 0.0052], p 0.44, Holm 0.87); dinov3_centered 84/81/43 (p 0.88, Holm 0.88).
    - Secondary: floating_parts 11/10, n_islands 15/13, F@2% 81/84 (all Holm 1). Exploratory: loop_bad_term 71/83 (p 0.38), all n.s.
    - No primary significant in organic (n=106; Holm 0.46 / 0.33), manufactured (n=102; 0.82 / 0.14) or reliable (n=187; 0.83 / 1.0).
    - Same-round exploratory (iter2 vs iter2, `selfcrit_ablation_sameround.json`): cd 75/90 (p 0.28), dino 84/81, also null.
    - No-direction: self-critique has fewer parts more often (79/36, Holm 0.00015) but a larger mean (outliers); penetration 46/38 n.s.
    - Process differences (descriptive): self-critique revised 71% of objects vs the judge's 41%; stop reasons SC: 88 self-approved, 76 used both rounds, 41 fixes crashed and reverted (no retries in upstream's protocol), 2 unparseable; judge: 197 accepted, 10 used all 3 rounds.
    - Within-arm iter0 → final (`gaming_audit`): judge 86 revised, cd 46/40 (p 0.59); self-crit 147 revised, cd 77/69 (p 0.56). Floating-part mechanisms: judge sunk 6 / fused 3 / attached 3 / deleted 3 / unchanged 3 (17); self-crit deleted 9 / sunk 8 / attached 3 / unchanged 3 (19), so self-critique removes floating parts by deleting them more often.
    - **Cost (post hoc, not pre-registered; from each run's `usage.csv`, judge-round spend only):** judge arm $0.034/object vs self-critique $0.045 (−24%); paired per object, self-critique cost more on 145 and less on 62 (sign test p 8e-9). Mechanism: the judge is a cheap gatekeeper ($0.80 of $7.29, low thinking) that accepts most objects, so creator rewrites happen on 86 objects (131 calls, $0.050/call). Self-critique makes every check a creator call with images, on 207 objects (354 calls, $0.027/call), even when it ends with "no fix needed". The two protocols also differ in rounds (3 vs 2), retries, prompts and thinking level, so this is protocol vs protocol, not "two agents vs one" in isolation. The quality null is "no detectable difference" (cd mean Δ CI [−0.0022, 0.0052]), not a pre-registered equivalence test.
    - Reading: with the same model, start and objects, the separate judge is a design choice, not a measured gain over self-critique; neither moves shape much in this route-matched pair. Note L1−facts' within-arm cd here is 46/40 (p 0.59), weaker than the direct-route L1−facts 62/36 (2 samples), so the "judge improves shape slightly" claim should cite the direct-route runs and state this replication as weaker. **[verify: whether the difference is route, sample or noise; one sample here]**
  - **#7 result: topology improves strongly inside the judge loop, shape unchanged** (`runs/_analysis/judge_topo_ablation.json`, n=58, B = judge+topology − A = judge, both iter3):
    - Primary: loop_bad_term_per100 better/worse/tie 48/3/7 (mean Δ −30.2, CI [−43.1, −19.3], Holm 4e-11); high_valence_frac 33/11/14 (Holm 0.0013).
    - Shape no-harm secondaries: cd_trueyaw 27/25 (p 0.89), dinov3_centered 26/26, F@2% 29/23, floating 3/0, islands 3/1 (all Holm 1).
    - By group: organic (n=29) loop ends Holm 3e-6, valence 3e-4; manufactured (n=29) loop ends Holm 2e-5, valence n.s. (0.50). Reliable = all 58.
    - Exploratory: cage_quad_ratio 45/2, clean_loop_edge_frac 47/4 (both Holm < 1e-9); F@1% 23/29, normal consistency 25/27 (n.s.; fine detail not clearly lost, cf. the rung-4 detail audit).
    - No-direction: penetration higher 20/6 (Holm 0.016), fewer parts 22/7 (Holm 0.016): topology rewrites merge parts.
    - Within-arm iter0 → iter3: bad loop ends mean 40.2 → 8.5 (median 22.4 → 0.09), 46/4 of 57; rung 4 with its keep rule reached 3.1.
    - Reading: own-output topology facts work without a metric-specific keep rule and while the judge pushes shape changes. Strengthens RQ3 ("signal, not capability"). Caveats: 60 objects, one sample, OpenRouter.
  - Visual check: `report/final/make_run_compare.py` → `report/final/gallery/run_compare/` (60 objects × 7 columns × 4 views), published as a private artifact page.
  - Own-output only (§4): self-critique sees renders of its own script; the topology facts are the rung-4 measurements of the agent's own mesh.

- **Free analyses for the final report (2026-12-11, all post hoc / exploratory, local, $0):**
  - **#1 Material confound in first-attempt exec** (`harness/analyze_material_confound.py` → `runs/_analysis/material_confound.json`). Material-code regex reproduces the §5 rates exactly (79/43/38% of executed iter0). B1's own attempt0: scripts that write material code run 54.7% vs 69.0% for those that don't. Counting a failure *in material code* as a run (an optimistic counterfactual, since such a script might also fail later in geometry, so the true adjusted gain lies between the two rows):
    - **B1+apiref:** raw 57.6% → 69.3% (58/33, p 0.012) becomes 63.7% → 71.7% (51/34, **p 0.082**); manufactured 32/13 p 0.007 → 28/15 p 0.066. **So the API reference's exec gain is not robust to the material confound.**
    - **B1+T3:** raw 57.6% → 72.2% (62/31, p 0.0017) becomes 63.7% → 74.1% (56/34, **p 0.026**); manufactured 36/13 p 0.0014 → 33/15 p 0.013. **The helpers' gain survives.**
    - Instances where both arms write material code: apiref 27/16 (p 0.13), T3 22/14 (p 0.24); neither writes: apiref 6/9, T3 8/5 (small n). Unadjusted p (exact McNemar), not Holm.
  - **#2 Detail loss in topology repair (rung 4)** (`harness/analyze_repair_detail.py` → `runs/_analysis/repair_detail.json`; iter0 clay values filled from L1_212 where the iter0 script is byte-identical). 49 instances with a kept revision, iter0 → iter2: fine-detail metrics flat (F@1% 28/21 p 0.39, recall@1% 25/24, normal consistency 26/23, dinov3_clay 23/26 p 0.78). Thresholds fixed before looking at per-instance values: F@1% drop ≥ 0.05 in 2 (Fish, Sink), dinov3_clay drop ≥ 0.05 in 4 (FruitPineapple −0.23, Fish −0.12, LeatherCoral −0.09, SpatulaBase −0.07), modeled faces < 50% of iter0 in 7; 10/49 cross any threshold. Same-size gains: F@1% 3, dinov3_clay 3. **Reading:** no average detail loss; a handful of large per-instance losses roughly matched by gains in image/shape metrics, but face count collapses asymmetrically (median face ratio 0.91, min 0.10).
  - **#3 Route check, OpenRouter vs direct** (`harness/analyze_route_check.py` → `runs/_analysis/route_check.json`). B1plain_or vs L1_212 attempt0/iter0 on the ladder 60 (independent generations, so route + sampling noise). First-attempt exec 56.7% (direct) vs 45.0% (OR), 8/15 p 0.21 (agree 37/60, about the n=20 sample-to-sample agreement); iter0 96.7% vs 95.0%. Paired at iter0 (n = 56): cd 28/28, dinov3_centered 25/31, F@2% 30/26, dinov3_clay 30/26, floating 7/5, islands 11/7, high valence 24/24, all p ≥ 0.48; bad loop ends OR better 35/19 (p 0.04 unadjusted, 10 metrics, not significant after Holm). Cost $0.086 vs $0.086 per instance to iter0. **No detectable route effect.**
  - **#5 Appendix tables** (`report/final/appendix_tables.py` → `report/final/tables/appendix_paired_tests.{md,tex}`): every pre-registered paired test by subset (all/organic/manufactured/reliable), copied from the analysis JSONs; picks up `selfcrit_ablation.json` and `judge_topo_ablation.json` when written.
  - #4 `validate_script`: tuned-set results in the entry under *Executability at 212*. **Held-out check** (`harness/eval_validate_script_heldout.py` → `runs/_analysis/validate_script_heldout.json`; checker frozen, sha256 recorded; first-attempt failures of B1+apiref (64) and B1+T3 (59), never looked at while building it; 0 scripts duplicate the tuning sets): flags the failing line in **73/123 (59.3%)** pooled (apiref 36/64, T3 37/59), vs 60.0% on the tuning set, **so no sign of overfitting**. API errors 72/92 (78%: drift 29/35, invented 43/57); logic 1/21, bmesh state 0/10. Organic 40/65, manufactured 33/58. Flag rate on held-out scripts that ran: strict **0/211 (apiref), 0/210 (T3)**. The optional `--attrs` tier flags all 210 T3 scripts because the helper preamble calls `base64.b64decode` (preamble artifact; strict tier is the headline). Top held-out misses: `Mesh.calc_normals` (4), `faces.new` duplicate-vertex/face (bmesh runtime, 6), `to_mesh()` arity, `BMFace.calc_center`.

### Judge calibration (`harness/judge_calibration.py`, output `runs/_analysis/judge_calibration.json`)
The judge never sees GT. Do its scores and decisions track GT anyway? Per run (~207 round-1 verdicts each; pooled rows share iter0 scripts across runs, so their p-values are overstated, so use per-run):
- **Round-1 mean judge score vs GT:** weak but consistently the right sign. Spearman with cd_trueyaw −0.20 / −0.17 (facts s1/s2, p ≈ 0.004/0.014) and −0.17 / −0.11 (no facts). With dinov3_centered +0.05…+0.14. With floating parts −0.30 / −0.33 (facts), −0.19 (no facts).
- **Accept vs send back at round 1:** sent-back objects have worse Chamfer in every run (median cd_trueyaw 0.022 vs 0.034 in L1_212, Mann-Whitney p = 0.010; facts s2 p = 0.034; no facts p = 0.08 / 0.24). So the judge sends back the objects that are actually worse.
- **Change validity (round k → k+1):** in **no-facts** runs, the change in the judge's score tracks real shape and image change: rho with Δcd_trueyaw −0.22 / −0.28, with Δdinov3_centered +0.32 / +0.29. In **facts** runs, its score change is decoupled from shape (Δcd rho +0.05 / −0.10; Δdinov3 +0.24 / +0.20). This fits the facts steering the judge toward the named defect rather than overall shape. Per-run n and p, Δcd_trueyaw / Δdinov3_centered:
  - no facts s1: n = 117, p = 0.017 / 0.0005; no facts s2: n = 108, p = 0.003 / 0.002;
  - facts s1: n = 80, p = 0.65 / 0.03; facts s2: n = 79, p = 0.37 / 0.08.
  - Exploratory; this wasn't in a pre-registered plan.

### Judge feedback analysis (exploratory, post hoc)
Script `harness/judge_trace_analysis.py` (stdlib, no API calls, deterministic) → `runs/_analysis/judge_traces.json`. Runs: L1 `20261209T020459Z_L1_g36flash_212` + `20261209T080027Z_L1_init_g36flash_212_s2`; L1−facts `20261209T055554Z_L1nofacts_init_g36flash_212` + `20261209T080027Z_L1nofacts_init_g36flash_212_s2`; R1−facts `20261209T094136Z_R1nofacts_init_g36flash_212_s1` + `_s2`. That's 1,820 verdicts, 643 sent back, 1,239 issues, 0 parse errors. Verdict k reviews stage iter(k−1), and its revision becomes iter k. Sign tests are at the **instance level**, using the mean Δ per instance over its rounds in the subset, because the six runs share iter0 and the same instance appears many times. Pooled-row rhos are descriptive only. Hypotheses were formed after seeing the data. None of this is confirmatory.
- **Taxonomy.** Keyword/regex rules (`RULES`) were designed from about 45 hand-read issues and applied to issue part + problem. Issues can carry several labels; the primary label is the first rule that matches. 5.8% of issues are unclassified. Spot-check of 20 issues (seed 7, `SPOTCHECK` in the script): primary label correct 14/20, and the correct category is among the labels 18/20. Floating labels were 4/4 correct. Most errors are "lacks X" read as a missing part when it is really a shape complaint.

| primary type (share of 1,239 issues) | all | L1 (n=319) | L1−facts (479) | R1−facts (441) | organic (819) | manuf. (420) |
|---|---|---|---|---|---|---|
| floating / disconnected | 30% | 34% | 27% | 31% | 22% | **47%** |
| wrong shape / silhouette | 22% | 20% | 22% | 23% | 26% | 13% |
| missing part | 17% | 16% | 22% | 13% | 19% | 13% |
| surface / mesh quality | 8% | 7% | 9% | 8% | 9% | 7% |
| proportion / scale | 7% | 7% | 7% | 7% | 10% | 2% |
| interpenetration | 3.5% | 1.9% | 3.1% | 5.0% | 2.2% | 6.0% |
| orientation 2.8%, count/symmetry 3.0%, grounding 0.5%, **material/color 0%** (any label: 2/1,239) | | | | | | |
- **The judge follows the geometry-only instruction.** No issue is primarily about material, color or texture appearance; "texture" always means geometric surface relief. So material feedback is not a confound for the metrics.
- **Conditions differ little in what the judge complains about.** With facts, the judge names a script object in 6.6% of issues and refers to the facts in 6.6%; without facts it names one in 0%. With clay/part-id renders it flags penetration more often (21% of instances vs 8–12%). Severity: 54% high, 43% medium. Only 12.8% of issues contain a number, even though the prompt asks for concrete values.
- **By round.** Floating complaints rise from 28% of issues (round 1, n=879) to 36% (rounds 2–3, n=360). **23% of round-2+ issues repeat** a complaint from the previous round (same type plus word overlap). For floating complaints it is 35% (n=131), so the creator often does not fix floating parts on the first try.
- **Which feedback is followed by held-out gains.** This uses 640 executed revisions over 121 instances (3 revisions failed and were kept by do-no-harm; none were identical). Over all revisions: cd_trueyaw better/worse 73/48 (p = 0.029), dinov3_centered 74/47 (p = 0.018), F@2% 74/47.
  - **Missing part** (55 instances): cd 37/18 (p = 0.015), dino 40/15 (p = 0.001). When it is the top issue (35 instances): cd 26/9 (p = 0.006).
  - **Wrong shape** (110 instances): cd 70/40 (p = 0.005), dino 67/43 (p = 0.028).
  - **Floating** (68 instances): floating parts go down 22/5 (p = 0.0015), but held-out shape doesn't move: cd 35/33, dino 35/33, F@2% 34/34. Rounds with floating feedback have worse Δcd and Δdino than rounds without it (Mann-Whitney on rows, p < 0.001 / 0.002).
  - **No change** after interpenetration (cd 15/17), surface (37/24, p = 0.12) or grounding feedback.
  - By group: organic revisions improve dino 48/18 (p = 0.0003), while manufactured ones fix floating (8/0) but not dino (26/29).
- **Fix mechanisms after floating feedback, per round** (same thresholds as `gaming_audit.py`; 159 labels, a round can get more than one): sunk 42, attached 38, fused 21, deleted 8, unchanged 50. Sunk rounds: cd 12/3 better (p = 0.035), but penetration worse in 14/15 instances (p = 0.001). Attached rounds are flat (cd 10/9).
  - **The judge itself often asks for sinking.** With facts, 33% of floating complaints (n=110) suggest embedding or intersecting the part, vs 17–18% without facts (n=129 / 137). That's a likely mechanism for the facts arm's extra penetration.
- **Specificity doesn't predict gains.** Rounds where every issue has a number (27 instances): cd 17/10 (n.s.). Rounds with no numbers (113 instances): cd 77/36 (p = 0.0001). n_issues, n_high and naming a script object all have pooled rho with Δcd of 0.06 or less. Rewrite size does: rho(script similarity, Δcd) = +0.15, so larger rewrites see larger Chamfer gains (n=640 rows, clustered). Near-unchanged revisions (similarity ≥ 0.95, 5.6%) lean worse on dino (7/15).
- **Accept vs send back.**
  - Accept rate at round 1: L1 69%, L1−facts 59%, R1−facts 64% (n ≈ 413 each).
  - It tracks measured floating parts, most sharply with facts. With floating parts at the judged stage, the judge accepts 26% with facts vs 43% / 39% without (n=54 each); with no floating parts, 76% vs 62% / 68% (n=358).
  - **Likely false alarms:** floating complaints on an object whose own `part_report` shows 0 floating parts make up 16% of them with facts (18/110), but 48% (62/129) for L1−facts and 41% (56/137) for R1−facts. Some of these are real visual gaps between parts that touch elsewhere.
  - 115 accepted verdicts still list issues: 0 high and 9 medium. So the "no medium issue left" rule is broken 9 times.
  - **Score degeneracy:** both arms repeat a modal score vector when they accept, at different levels:
    - Facts: completeness/connectivity/detail/prompt_match/proportion = 7/7/6/7/7 on 34% of accepted verdicts (L1_212, n=201).
    - No facts: 10/10/9/10/10 on 24% (L1−facts s1, n=197). (Corrected 2026-12-09 from the agent's "57% vs 4–7%", which counted only the 7-ish pattern; checked against the verdict files.)
    - Facts-arm judges cap near 7 and rarely move scores between rounds. That is consistent with the facts-run decoupling of Δscore from Δcd in *Judge calibration*.
- **Examples** (verbatim; Δ = iter k − iter k−1):
  - *Actionable shape, gain:* `20261209T080027Z_L1_init_g36flash_212_s2` Mussel r1: "excessively long and narrow, lacking the wide, curved teardrop profile … Shorten the longitudinal axis and widen the center of the valves". Δcd −0.076, Δdino +0.159.
  - *Missing part, gain:* `20261209T080027Z_L1nofacts_init_g36flash_212_s2` SingleCabinet r3: "The rear wall of the cabinet is missing … Add a solid rectangular back panel". Δcd −0.003, Δdino +0.044.
  - *Facts-driven, fixed by fusing:* `20261209T020459Z_L1_g36flash_212` CauliflowerCoral r1: "87 floating parts make up a large portion of the outer surface … bridge the floating polyp clusters … into a single continuous central mesh". Floating −87, Δcd −0.002.
  - *Facts-driven, judge asks to sink:* same run, Carnivore r3: "Both eyes are floating … Embed the eye spheres into the head mesh"; also "Head lacks defined features … Sculpt clear facial structure" (vague). Δcd +0.0004, Δdino −0.008.
  - *Material feedback:* none found. The closest is "lack distinct geometric breaks/ferrules for metallic accents", which is still about geometry.
- **Implications.**
  - Rank semantic issues (missing part, wrong silhouette) above connectivity in the judge prompt; they are where held-out gains come from.
  - For floating parts, ask for contact ("make the part touch / rest flush"), not "embed / intersect", and show the penetration fact next to the floating fact so sinking is visible.
  - Drop or anchor the 1–10 scores, which degenerate on accept.
  - Numeric specificity is not the bottleneck.
  - Next experiment: a judge prompt with semantic-first ordering and contact-not-embed wording (no facts, Cycles), pre-registered against L1−facts.
- **Limitations.** Post hoc and observational: issue type is confounded with object type (floating issues are mostly multi-part manufactured objects). The regex taxonomy is about 70% accurate on the primary label (n=20). The round-3 revision is never re-judged. Δ counts pool all three conditions.

### Pre-registered analysis: facts vs no facts (fixed 2026-12-09 ~08:15 UTC, before sample 2 was scored)
Code is the source of truth: `harness/analyze_ablation.py` (`PLAN` dict at the top). Run with `--a <facts runs…> --b <no-facts runs…>`; it writes `runs/_analysis/facts_ablation.json`.
- **Unit:** instance. Per instance, delta = mean over no-facts samples − mean over facts samples, at the final stage. Uses instances that executed in every run; all runs share iter0 (`--init-from`).
- **Primary (confirmatory):** `cd_trueyaw` and `dinov3_centered`, all instances, samples averaged. Two-sided exact sign test (ties dropped), Holm within the family, α = 0.05.
- **Secondary:** `penetrating_part_frac` and `floating_parts` (the topology goal; these are the facts' own quantities), plus each arm's iter0 → final change and the revision rate.
- **Exploratory:** all other metrics, the per-sample rows, and the organic / manufactured / reliable / revised-in-any-run subsets.
- **Effect size:** mean/median delta with 95% bootstrap CI over instances.
- **Amendments** after 08:15 UTC go in `PLAN["amendments"]` with date and reason, and are reported.
- **Sample 1 under this plan** (for reference; seen before fixing): primary `cd_trueyaw` 50/50, Holm p = 1; `dinov3_centered` 109/94, Holm p = 0.65. Secondary penetration 31/15 in favor of no facts, Holm p = 0.052. Floating parts 3/10, Holm p = 0.092. Note: the sign test is conservative where most instances tie; some exploratory bootstrap CIs exclude 0 (e.g. SigLIP-2 mean +0.004) while their sign tests don't.

### Reporting checklist (per condition)
Report each overall, organic vs. manufactured, and reliable (191) vs. all (212):
- exec on first attempt and final;
- cd_trueyaw as the headline, with upstream cd_yawmin for comparability and rot24 as in 3DHarnessBench;
- SigLIP-2 and DINOv3, plus `*_centered`;
- floating parts, islands, part count, penetration;
- $ per instance and per executed output, with the creator/judge split.

Also: paired iterN-vs-iter0 deltas on revised instances (sign test or bootstrap CI), and how often the judge revised vs. accepted.

### Second metric suite, `metrics_v2` (built 2026-12-09; plan fixed 15:21 UTC before computing on any ablation run)
This is a **second analysis**, made after the primary ablation results were seen, and must be reported as such. Evaluation only: none of these values enters the loop.
- **Quad-modeling practice** (`harness/mesh_flow.py`, no ground truth). Measured on the *modeled mesh*: evaluated with Subdivision/Multires off, other modifiers on, coincident vertices welded. Per connected part, then an area-weighted mean.
  - `high_valence_frac`: share of vertices with interior valence ≥ 6 (boundary ≥ 5). These are avoidable poles: triangle fans, UV-sphere poles, cylinder caps.
  - `loop_bad_term_per100`: edge loops that end at a bad vertex (valence ≥ 6, next to a non-quad face, or non-manifold) per 100 edges. Loops that close, end on a boundary, or end at an all-quad valence-3/5 pole (every cube corner) don't count.
  - Context: `irregular_vertex_frac`, pole terminations, `closed_loop_edge_frac`, `clean_loop_edge_frac`, `loop_turn_deg` (mean turning angle along loops in the tangent plane).
- **Mesh quality**, already computed and now reported: `non_manifold_frac`, `closed_parts_frac`, `self_intersect_face_frac`.
- **Shape** (`harness/shape_fscore.py`): F-score at τ = 1% and 2% of the ground truth's bbox diagonal, and normal consistency (mean |cos| of nearest-neighbor normals, both directions). 32,768 points per mesh, aligned with the cd_trueyaw rotation (`_ty`), and with rot24 (`_r24`) for 3DHarnessBench comparability.
  - Self-match check: F@2% = 1.00, F@1% ≥ 0.95.
  - Normal consistency tops out below 1 (~0.88) on thin, double-sided organic meshes such as Bird and Agave, even on a self-match.
- **Topology vs ground truth:** `betti_norm_l1` = Σ|β − β_gt| / Σβ_gt over (b0, b1, b2) on welded meshes. Same formula as 3DHarnessBench's "Betti Norm. L1": Z2 Betti numbers β0–β2 after merging coincident vertices, Σ|β_gt − β_rec| / Σβ_gt, median over instances (supp. S2.3 and their `metrics/shape_betti.py` L8, verified 2026-12-09). Differences: they exclude failed instances from the median (`evaluate.py` L375–394), and they weld the exported triangulated GLB at trimesh's default tolerance (`merge_vertices`, tol 1e-8 absolute), while we weld the Blender modeled mesh at 1e-6 × bbox diagonal. Ground-truth Betti numbers: `runs/20261209T152427Z_flow_gt`.
- **Validation:** `harness/tests/flow_fixtures.py` has 20/20 checks on meshes with known answers, passing on both machines:
  - cube and torus Betti numbers;
  - quad sphere better than UV sphere;
  - a triangulated cube and triangle-fan caps flagged;
  - welding of a cube built from separate faces;
  - Subdivision switched off, Mirror kept on;
  - a stacked-primitive table has 5 parts, an extruded table 1.
- Driver: `harness/score_extra.py` → `scores/per_instance_extra.csv`. Analysis: `analyze_ablation.py --plan metrics_v2`.
  - Families, Holm within each: quad_modeling, mesh_quality, shape, topology_vs_gt, plus exploratory.
- Caveat: unseeded scripts are re-executed for the Blender metrics, so their geometry can differ slightly from the scored GLB. This is the same caveat as for `topology_metrics.py`.
- **3DHarnessBench reports none of these mesh-quality metrics,** nor F-score or normal consistency (verified against the full arXiv PDF and the released repo's `metrics/`, which has only shape_chamfer, shape_betti, shape_uni3d and image_similarity; 2026-12-09).
- **Results (2026-12-09)** in `runs/_analysis/metrics_v2_{facts,renders}.json`. All 6 ablation runs have `scores/per_instance_extra.csv`, with full coverage of the 208 executed instances.
  - **Between arms: nothing significant in any family, for either contrast.**
    - Facts (no facts − facts): high_valence 46/45, loop_bad_term 51/48, F@1% 50/57, F@2% 56/51, normal consistency 55/52, betti_norm_l1 32/44 (Holm 0.21); mesh-quality all ~50/50.
    - Renders (R1−facts − L1−facts): high_valence 45/52, loop_bad_term 53/54, F@2% 50/64 (Holm 0.67), betti 45/35 (Holm 0.31).
    - No subset (organic, manufactured) is significant either.
  - **The judge loop doesn't change quad-modeling practice in any arm.** From iter0 to iter3, high_valence and loop_bad_term are about 50/50 in all four arms (best: L1 loop_bad_term 39/26, Holm 0.27). That's expected, since nothing in the judge's feedback targets topology. **It is the baseline T3 has to move.**
  - **F-score moves where Chamfer didn't, and vice versa** (within arm, iter0 → iter3):
    - L1 *with* facts: F@1% and F@2% both 49/24 (Holm 0.014), where Chamfer was n.s. (42/31).
    - L1−facts: F@2% 58/40 (Holm 0.26), where Chamfer was significant (62/36).
    - So "which arm's revisions improve shape" depends on the metric: facts revisions improve *coverage within tolerance* (consistent with fixing floating or misplaced parts); no-facts revisions improve *average distance*.
  - **Ground truth vs generated** (medians, L1_212, `runs/20261209T152427Z_flow_gt`):
    - **Manufactured ground truth has cleaner quad flow than generated:** loop_bad_term 19.5 vs 27.3 (B0) and 26.0 (L1); clean_loop_edge_frac 0.71 vs 0.50; loop_turn_deg 2.2 vs 3.7.
    - **Organic is comparable:** bad terminations 14.5 vs 15.2; the ground truth has *more* high-valence vertices (0.017 vs 0.001), because Infinigen organic meshes are triangle-heavy.
    - closed_loop_edge_frac is *higher* for generated (0.44 vs 0.06 organic), because primitive cylinders and UV spheres are made of closed rings. It rewards primitives, so keep it as context only. That's why it's exploratory in the plan.
  - **betti_norm_l1 is heavy-tailed, with median ≈ 1.0.** Many ground-truth meshes have huge Betti numbers: BasketBase b1 = 32,492, BedFrame b2 = 2,545. A simple generated mesh then scores about 1 against them. Means are dominated by a few instances (mean Δ ±8 with wide CIs), so report medians and sign tests only. The ground-truth pass failed on FanCoral and ElkhornCoral, which are already known to be unreliable.

### Cost per object vs 3DCodeBench / 3DHarnessBench (added 2026-12-09, `report/final/cost_comparison.py`)
Output `report/final/tables/cost_comparison.{md,json}`. Sources: 3DCodeBench released logs in `runs/_external/3dcodebench_logs/` (HF `YipengGao/3DCode` @ b9ebb354, text_to_3D + text_to_3D_agent parquets + agent_meta.json; `SOURCE.txt`); 3DHarnessBench project page "Interaction Efficiency" table (= supp. Table S3), typed into the script; ours from `runs/<id>/usage.csv`. No API calls. **3DCodeBench is the primary comparison.** 3DHarnessBench is context only: its S3/S4 agents can inspect the ground truth.
- **Ours (measured, mean / median $ per object, all 212, failed attempts and retries included):**
  - B0: 0.059 / 0.059
  - B1: 0.082 / 0.077
  - L1: 0.106 / 0.092 (3.3 LLM calls)
  - B1+apiref: 0.078 / 0.071
  - B1+T3: 0.077 / 0.068
  - Ladder-60 (OpenRouter): B1_plain_or 0.086, B1_instruct_or 0.104, B1_topofacts_or 0.185 including the inherited iter0 (0.098 for the repair rounds alone)
  - All priced at the 2026 3.6 Flash rate; ×2 from 2027-01-01. Run IDs: L1_212 `20261209T020459Z`, apiref `20261209T140746Z`, T3 `20261209T163105Z`, ladder `20261209T192057Z_*`.
- **3DCodeBench single-shot text_to_3D (212 trials each, their logged cost_usd unless marked ESTIMATE):**
  - Claude Fable 5: 0.562 (5.3× L1)
  - GPT-5.5: 0.252 (2.4×)
  - Sonnet 4.6: 0.312
  - Opus 4.8: 0.204
  - GPT-5.4: 0.171
  - Opus 4.7: 0.073 (0.7×)
  - Gemini 3.1 Pro: 0.158 (ESTIMATE)
  - Gemini 3.5 Flash: 0.053 (ESTIMATE at upstream's placeholder price; 0.067 at our 3.6 rate, about our B0's 0.059)
- **3DCodeBench coding agents (text_to_3D_agent):**
  - Claude Code + Fable 5: 0.677 measured (6.4× L1, ~4.6 turns)
  - Gemini CLI + 3.1 Pro: ≤0.504 (ESTIMATE, upper bound: no cache split logged)
  - Codex + GPT-5.5: 0.299 (ESTIMATE)
  - Codex + GPT-5.4: 0.315 (ESTIMATE)
  - Claude Code opus (= Opus 4.7 per paper Table 2): 0.169 measured
  - Claude Code sonnet (Sonnet 4.6): 0.122 measured
  - Antigravity: no cost or tokens logged
- **Executability (3DCodeBench's own Table 2, text-to-3D):** single-turn 0.45–0.89, agents 0.99–1.00. The parquet `status` is only generation/parse status. Ours: B1/L1 0.98.
- **3DHarnessBench (reported, 100 objects, USD assumed, unit not printed):**
  - S1 single-view: Fable 5 2.00, Opus 5 2.04, GPT-6 Astra 1.39*, GPT-5.6 Sol 1.26*
  - S3/S4: 3–11 (target access)
  - `*` = the authors' token estimate. This is ~12–19× our L1 even at S1.
- **Not a quality-per-dollar claim.** Metrics and protocols differ, and frontier models are priced at frontier rates. Quality appears only as each source's own metric.

## 4. Comparison to 3DHarnessBench

Liu, Gong, Parakkat, Ovsjanikov. *3DHarnessBench: Probing Agentic 3D-to-Code Capabilities of Frontier Vision-Language Models.* arXiv:2609.06535 (2026). Local repo: `../video/external/3DHarnessBench`. Author's audit notes: `../video/OUTLINE.md`.

### What it is
- **Task:** recover a *given target* as Blender Python from reference renders or the GT mesh. **Text-to-3D is not in scope.**
- **Setup:** 100 objects sampled from 3DCodeBench, one per category, plus 10 Panic3D characters. 8 frontier agents drive their own CLIs over the official Blender MCP.
- **Main contribution:** a ladder of **access to the target**: single view → multi-view (4) → active visual (viewport-only reference instance) → full 3D interaction (GT in the agent's own scene). All models improve with more access.
- **Ablations**, 10-instance subsets, one model each, mostly organic categories:
  - camera-pose and grid cues;
  - viewport-state normalization;
  - inspection views as input;
  - **explicit target measurements** (§4.4, Table 4 = Table S9; Opus 5, 10 instances, Multi-view + measurements). "Global" = target bbox, center, dimensions. "Parts" = anonymous part centers, dimensions and component/repetition stats "extracted from the ground-truth mesh". Measurements are fixed in advance, not agent-selected. Chamfer (×10⁻²) / Betti L1: MV 1.502 / 0.905; MV+Global 1.031 / 0.709; **MV+Parts 0.988 / 0.419**; MV+Global+Parts 0.836 / 0.578; Active Visual 0.725 / 0.771; Full 3D 0.358 / 0.517.
  - **measurement tools in Active Visual** (Table S10; GPT-6 Astra, 10 instances): `measure_bbox`, `list_components`, `highlight_component`, `slice_profile`. Chamfer 0.360 → 0.182, Uni3D 0.907 → 0.945, Betti 0.494 → 0.364; Full 3D 0.099 / Betti 0.633 on the same subset. The paper doesn't say which scene the tools query (Active Visual's target side only allows viewport/camera ops) or explain why S10's Full 3D (0.099, Betti 0.633) differs from Table 1's (0.118, Betti 0.060).
  - **Their formalism:** measurements are target-side, m_t = Measure(G*, q_t) (§3.2.3, Eqs. 9–11).
  - **Verified 2026-12-09** by reading the arXiv HTML (v2) directly: main text, Table 4 and supplement S2–S6. Not read: the end of S6 and S7, plus about 40 characters of S4.3. **No experiment gives the agent measured facts about its own reconstruction**; floating/attachment appears only as a checklist item in their skill prompt. The tools are not in the released repo.
- **Finding:** "initialization quality and self-correction are distinct agent capabilities" (§4.4).
- **Metrics:** Chamfer (8,192 points, centroid + unit sphere, mean squared NN distance both ways, min over the 24 right-handed axis-aligned rotations; headline is the penalized mean, failures get 1.5× the run's worst; tables show ×100; verified in supp. S2.3 and `metrics/shape_chamfer.py`), Betti Norm. L1 (median), SigLIP-2/DINOv2/DINOv3, Uni3D; offline Gemini judge.
- **Not reported:** organic/manufactured split, Blender API failure analysis, own-output render ablations, automated floating/penetration feedback.
- **Agent count** (corrected 2026-12-09; earlier noted as an inconsistency): 11 agents in total, 8 on 3DCodeBench (Table 1) and 4 on Panic3D (Table 2). Only GPT-6 Astra is in both.

### How our work differs
| Aspect | 3DHarnessBench | Ours |
|---|---|---|
| Task | Image/3D → code; target available | Text → code; **no target** |
| What's varied | Agent's access to the **target** | Facts and renders of the agent's **own output** (axis 2); tools (axis 1) |
| Critic | Agent self-compares to the target | Separate judge VLM + measured own-output facts |
| Own-output render conditions | Not studied (default screenshots) | Clay, ortho, part-id, wireframe, AOVs |
| Measured facts | About the **target** (Table 4/S9; measurement tools S10), which improves fit to the target | About the agent's **own output** (`part_report`), with no target to fit; own-output facts are not studied in 3DHarnessBench |
| Floating/penetrating parts | Skill checklist item, checked by eye | Automated `part_report`, sent to judge and creator |
| API failures | Not studied | Taxonomy; API-reference ablation; `validate_script` |
| Organic vs. manufactured | Not reported | Reported on all metrics |
| Models / harness | Frontier agent CLIs, MCP | Cheap model (Gemini 3.6 Flash), scripted loop, full token/$ accounting |
| Chamfer alignment | 24 rotations (forgives upside-down) | True turntable yaw headline + upstream + rot24 |

- **Closest overlap: their target measurements and `list_components`/`highlight_component` vs. our own-output part facts and part-id renders.**
  - Theirs describe the target; ours describe the agent's own output and feed a separate judge.
  - Cite them and state this distinction explicitly.
  - R1+legend is our analogue of `highlight_component`.
- **Use their initialization-vs-self-correction finding** to motivate reporting iter0 and the judge's improvement separately.

### T3 modeling helpers keep the invariant (added 2026-12-09)
- The helpers (`harness/loop/helpers/t3_helpers.py`) are generic geometry builders and editors: box, extrude_faces, inset_faces, lathe, sweep, attach, union, mirror, smooth, bevel. They read only the scene the script itself built. `attach` ray-casts between two of the agent's own parts. Nothing in them reads a file, the reference GLB, or any measurement of the target.
- So they can't be used to fit a target: no target exists in the loop. The text prompt is the only input about the object. This is the opposite of 3DHarnessBench's `measure_bbox`/`list_components`/`slice_profile`, which query the *target*.
- Every B1+T3 run is still checked with `check_no_gt.py`; the smoke test passed.

### Why we are not susceptible to their overfitting problem
**The problem in 3DHarnessBench.** From the author's audit (`../video/OUTLINE.md` §5c). The full-3D setting allows "inspection and numerical measurement", and agents use it to fit the target numerically:
- **Opus 5 on Agave:** dumped ~1M GT vertices and grid-searched parameters to maximize silhouette IoU (0.72 → 0.88).
- **GPT-6 Astra on Auger:** read 901k GT vertices, ran scipy `least_squares` 8 times, and pasted 17 fitted constants (8 d.p.) plus the exact GT bbox into a script whose header claims no GT access.
- **Scripts with ≥5 floats at ≥6 decimals:** 26.5% in full 3D vs. 0.4% in single view.
- **Conclusion:** the active-visual → full-3D gain partly measures willingness to write an optimizer, not 3D perception. It's a benchmark-design issue, invisible to final-code audits.

**Why our loop can't do this.** There is no target to fit. Verified in `harness/loop/run_loop.py`, whose docstring says "The judge never sees ground truth":
- The **creator** sees the text prompt, error tracebacks, the judge's critique, and facts about **its own** geometry.
- The **judge** sees the text prompt, renders of the creator's current output, and the same own-output facts.
- **Final selection and do-no-harm revert** depend on execution success, never on GT metrics.
- **The facts are coarse and part-level:** bbox size, part/island counts, floating and penetration fractions, and centers of floating parts. No vertex data, and nothing GT-derived.
- **Text-to-3D removes the confound by construction.** Any improvement has to come from the agent looking at its own output.

**Our analogous risk: circular evidence.** "Floating parts" is both a feedback signal and a reported metric, so "L1 removed all floating parts" mostly shows compliance. A floating part can be resolved by attaching, sinking, fusing or deleting it.
- These are legitimate modeling choices. Sinking or fusing can improve Chamfer and image similarity, and the Infinigen GT itself interpenetrates.
- They differ only on our separate topology and modeling-practice goal, where penetration is a defect in its own right.
- So this is not "gaming"; the question is which fix a given signal elicits. Mitigations:
1. **Headline evidence comes from metrics the loop never sees:** cd_trueyaw, SigLIP-2/DINOv3, `*_centered`.
2. **Report a drop in floating parts as compliance** (the feedback was acted on), not as the result.
3. **Fix-mechanism audit on revised instances** (`harness/gaming_audit.py`, historical filename; writes `scores/gaming_audit*.{csv,json}`): labels each floating-part fix as attached / deleted / sunk / fused, and reports held-out metric deltas per mechanism. Heuristic labels, so check examples in renders. L1_212 results are in §3.
   - n=20 pilot (`20261107T035136Z_L1_g36flash_20`): 7 revised, 3 had floating parts at iter0. FruitBlackberry went 110 → 0 floating by *sinking* every drupelet into the core (penetrating fraction 0.04 → 1.0); BushCoral *fused* 43 parts into 1; Rack *attached* its 4 floaters. Sunk and fused both still improved cd_trueyaw (−0.031, −0.032), and attached got slightly worse (+0.005). So "sunk"/"fused" are not automatically bad, and the defect metric alone can't tell good from bad fixes. n is tiny; anecdotal.
4. **Invariant: nothing derived from the ground truth enters the loop.** Written into `loop_design.md` §2.5 and the `run_loop.py` docstring, and **checked per run** by `harness/check_no_gt.py`, which writes `scores/no_gt_check.json`. It checks:
   - the first creator prompt is exactly the benchmark text prompt;
   - no GT paths or file names appear in any logged prompt;
   - every image sent is one of our feedback renders, and none is byte-identical to a GT reference render;
   - no executed script references or reads GT files (the creator's code runs with filesystem access);
   - GT-factory lines in prompts are a warning only.

   Tested on planted violations (all caught). **L1_212: PASS** (709 prompts, 1,435 images, 423 unique scripts). **L1−facts s1: PASS** (467 prompts, 1,620 images, 445 scripts). The remaining warnings are generic Blender idioms.
5. **Any new feedback signal or tool must describe own output only,** and must not give the creator a numeric objective beyond the defects themselves.

## 5. Known issues to disclose or fix before final numbers
- **Material use differs between conditions** (found 2026-12-09 from a T3 spot check; regex count of material assignment in executed iter0 scripts):
  - **Counts:** B1 (L1_212) 79%, B1+apiref 43%, B1+T3 38%. Neither added prompt tells the creator to skip materials; it looks like a side effect of the longer, geometry-focused prompt.
  - **Effect on scores:**
    - Image metrics (SigLIP-2, DINOv3) compare against full-material reference renders, so conditions that write fewer materials are penalized for reasons unrelated to geometry.
    - Chamfer, F-score and the topology metrics are unaffected.
  - **apiref executability:** 8 of the 26 fewer first-attempt failures (13 → 5) are in material code, so part of the gain may come from writing less material code. A stratified check is still to do.
  - **The judge's view:**
    - Material-less objects render in the default Cycles judge views as nearly blown-out white silhouettes, so the L1/L1−facts judge can't see form, cavities or joints on them.
    - Clay and part-id renders (R1, J1) are independent of materials. Any judge built on T3 should use them.
  - **The judge prompt is wrong about evaluation:** it says "the evaluation strips all materials". That's true for Chamfer, not for the image metrics.
  - **Option:** a material-independent image metric (DINOv3 on clay renders of both the generated and ground-truth meshes).
- **T3 plan amendment 1 (2026-12-09 17:43 UTC), made before the full B1+T3 run was scored or seen:**
  - **Change:** primary `penetrating_part_frac` → `n_islands`. Penetration, `betti0` and `n_parts` are now reported with no direction.
  - **Reason:** the PI clarification above, not the data. Only the 4-instance smoke test had been seen.
  - **The original families are also reported** (`analyze_apiref.py --plan t3 --original`), so the effect of the switch is visible.
- **Part-id legend missing.** `harness/loop/prompts/judge_system.txt` says "Part ids in the facts match the colors in the part-id renders", but `run_loop.py` never passes `part_legend.json`. R1 ran with this broken promise; fix before R1+legend.
- **Facts go to the creator too** (`run_loop.py` `feedback_text`), not only the judge. L1−facts (`measured_facts: false`) removes them from both, and still saves `part_report.json` per round for analysis.
- **L1_212 mid-run change:** `part_analysis.py` zero-area guard (see §3).
- **Some generated scripts are nondeterministic** (unseeded `random`/noise): re-running gives different geometry. Topology and centered renders re-run the script, while Chamfer and upstream image metrics use the evaluation GLB, which is rendered once per unique script. Example: FruitBlackberry in `20261107T035136Z_L1_g36flash_20` scored 218, 212 and 206 parts for one identical script in three stages. Image metrics on MPS also jitter by about 1e-6. `harness/score_dedup.py` copies scores for identical scripts, which removes these phantom between-stage changes. It was validated on that run: every GLB-based metric matched exactly, and the only differences were this pre-existing nondeterminism plus upstream `cd_yawmin` (shared RNG). Disclose it.
- **Uni3D not computed** (3DCodeBench reports it; probably needs CUDA).
- **Model labels:** `gemini-3.5-flash` requests are served by `gemini-3.6-flash`. All live runs are labeled 3.6.
- **Pricing:** Claude cache-write prices in `harness/pricing.json` are assumed. Gemini 3.6 Flash prices double on 2027-01-01 (all our runs are before).
- **Upstream eval renders** put parented meshes off-center. Report `*_centered` alongside.
- **Naming change:** `loop_design.md` originally used "B1" for the separate judge. Canonical labels changed 2026-12-08.

- **Reference images lost their alpha channel** (found 2026-12-09 ~21:40 UTC; not fixed). `harness/setup_3dcodebench_refs.py` converts the upstream WebP renders with `.convert("RGB")`. WebP stores blocky color under fully transparent pixels, so a blocky gray fringe (8 px blocks) now shows around every reference silhouette (seen on Bird_seed0 Image_005 at 1024 px). It affects how ground-truth tiles look in the gallery and slides, and probably slightly affects the image metrics (SigLIP-2/DINOv3) that compare against these PNGs, equally for every condition. The original WebPs are not on disk; fixing it means re-fetching them from the HF dataset and compositing on black with alpha.

- **No-GT check files were missing for three second-sample runs** (found 2026-12-09 ~22:10 UTC by a fact-check of the talk deck). `L1_init_…_s2` and `L1nofacts_init_…_s2` had no `scores/no_gt_check.json` on either machine, despite "Both no-GT PASS" in §3. `R1nofacts_init_…_s2`'s check was on the worker only. Fixed: pulled the R1 file (PASS), and ran `check_no_gt.py` locally on the other two: both **PASS** (380 prompts / 1,430 images / 396 scripts; 451 / 1,575 / 438), logs in each run's `no_gt_check_stdout.log`.
- **Gallery panel 6 selection bug** (fixed 2026-12-09 ~22:15 UTC): `rule_t3_bad_terms` had no helper-use filter, and none of its four picks (GlowingRocks, Jellyfish, ArmChair, LiteDoor) called a helper, though the panel claimed helper use. It now requires `analyze_apiref.helper_calls` to find a helper call in the B1+T3 iter0 script. New picks: NumLeafGrass, Tree, SimpleBookcase, CellShelf.
- **Talk framing corrections from the fact-check** (2026-12-09): (1) the judge loop does improve Chamfer slightly (within-arm mean −0.0026 to −0.0032, every 95% CI excludes 0; no-facts sign test 62/36, Holm 0.011), so "not shape" was overstated. Say "shape improves only slightly". (2) Rung 4's "0 worse" on bad loop ends is guaranteed by the keep rule (`run_loop.py` `topology_score` = `loop_bad_term_per100`). Report "49 of 57 improved" plus held-out shape (23/26). (3) The judge loop keeps the *latest* running script, not the best.

## 6. Limitations / future work
- **Axis-1 box-modeling and selection tools (T1–T4) not built.** `validate_script` is offline only.
- **Render conditions R2…Rn not run;** only R1 (± legend).
- **No matched self-critique control,** so separate judge vs. self-critique is not isolated.
- **Single cheap creator/judge model.** Frontier agents may not have the API-failure problem.
- **Not done:** image-to-3D track, material isolation (L1+nomat).
- **Image access not explored (look at more if time for the paper, noted 2026-12-09).** The creator never sees any render in any condition (`creator_sees_renders: false`; B0's upstream vf2 is the only place a model sees its own renders), and the judge never sees a GT reference image (text prompt + own-output renders only; `check_no_gt.py` PASS on every run). So the R1 null is "better renders *for the judge* didn't help"; creator-sees-renders and judge-sees-reference (image-to-3D, cf. 3DHarnessBench's target-access axis) are untested.
- **Future:** own-output feedback for frontier agent CLIs; restricting measurement tools to own output in target-access benchmarks (a fix for 3DHarnessBench's full-3D confound).

## 7. Presentation ideas
- **"What can the agent measure?" slide:** 3DHarnessBench = the target (Astra `least_squares` example); ours = only its own output.
- **Chamfer axis bug figure:** `report/midway/figs/chamfer_alignment.pdf` (Fork / Spatula / TV).
- **Failure taxonomy:** `report/midway/figs/failures.pdf`, `failures_kind.pdf`. Half the outputs are lost to API errors, and error feedback fixes most of them.
- **Loop example:** before/after renders with the judge's critique and facts (`report/midway/figs/loop_example.jpg`, LeafPalmPlant; `appendix_examples.jpg`, `blackberry.jpg`).
- **Main results table:** L1_212 iter0 vs. final, plus ablation deltas, organic vs. manufactured.
- **Cost panel:** $ per instance and per executed output, creator vs. judge split.
- **Fix-mechanism panel:** floating parts vs. Chamfer/area changes on revised instances.
- **Final-talk figures (built 2026-12-09 ~19:45 UTC, `report/final/figs/`):** `fig_exec_ladder.png`, `fig_forest_chamfer.png`, `fig_t3_split.png` from `report/final/make_slide_figs.py` (values in `slide_figs_numbers.json`; the T3 split is recomputed with `analyze_apiref.load` and matches §3: 38/13, 72/75, 29/23, 95/59). Metric tiles `metric_quadflow.png` (fixtures via `fixture_dump_blender.py`: UV sphere 32 vs quad sphere 0 bad loop ends per 100 edges), `metric_chamfer.png` (schematic), `metric_floating.png` (Bed, L1_212 iter0) from `make_metric_fig.py`.
- **"What moves topology" figure (2026-12-09 ~20:35 UTC):** `report/final/figs/fig_topology_ladder.png` from `make_slide_figs.py` (`topology_ladder()`): better/worse share on bad loop ends and Chamfer for judge loop (39/26; 42/31), B1+T3 (110/88; 124/82), ask (40/10; 29/24), own-output topology facts (49/0; 23/26). Sources: `metrics_v2_facts.json`, `facts_ablation_s1s2.json`, `t3.json`, `ladder_instruct.json`, `ladder_repair.json`. Harness comparison table and indirect self-critique table: `report/final/slides_outline.md` slides 3 and 8.
- **Gallery rebuilt (2026-12-09 ~21:05 UTC, `report/final/make_gallery.py --centered`; rules in `report/final/gallery/README.md`):** panels 1–7 now use centered eval renders. Panel 6 (T3) now shows modeled-mesh wireframes (clay + `cage_wireframe` overlay, `report/final/render_wire.py`, tiles in `gallery/_wire/`) instead of shaded renders, where topology was invisible. New **panel 8** (topology-facts repair, largest bad-term drop: HoneycombCoral, FruitPineapple, ArmChair, Sink; B1 | B1+instruct | repair wire | repair shaded) and **panel 9** (repair with the largest Chamfer increase: Fish 0.006 → 0.036, body vanishes; Hardware 0.050 → 0.060). Sources: ladder runs `20261209T192057Z_B1{plain,instruct,topofacts}_or_ladder60*`.
- **Slide tiles (2026-12-09 ~21:45 UTC):** `report/final/make_problem_tiles.py` → `figs/problem_{crash,shape,built}.png` (slide 2; fixed picks from L1_212 listed in its docstring). The slide 6 topology tile `figs/metric_quadflow.png` now contrasts a triangle-fan-capped cylinder (200 bad loop ends per 100 edges) with a quad-capped cylinder of the same silhouette (0), both new fixtures in `report/final/fixture_dump_blender.py`, measured with `harness/mesh_flow.py` (not added to `harness/tests/flow_fixtures.py`).
- **Cost-per-object slide (idea, 2026-12-09):** horizontal dot plot of mean $/object, log x-axis. Our B0/B1/L1/apiref/T3 are in one color; 3DCodeBench single-shot and coding agents in a second, with hollow markers for ESTIMATE rows and an upper-bound whisker for Gemini CLI. Add a 3DHarnessBench S1 band in grey as context, footnoted "GT access in S3/S4; not shown". Footnote the price date, protocol and instance set. No quality axis. Data: `report/final/tables/cost_comparison.json` (`report/final/cost_comparison.py`).
- **More slide figures (2026-12-09 ~22:30 UTC):**
  - `report/final/figs/fig_judge_winloss.png` (slide 9) replaces the forest plot, which stays as a backup. It shows better/worse counts on final Chamfer: the judge loop vs before (42/31, 62/36, 52/33) and setup vs setup (54/53, 52/62). Sources: `facts_ablation_s1s2.json`, `renders_r1_ablation.json`.
  - Slide versions of the gallery panels, without header bands: `gallery/panel4_slide.png` (CauliflowerCoral, Bed) and `gallery/panel8_slide.png` (ArmChair, Sink, FruitPineapple).
  - `figs/category_clusters.png` (slide 5): hand-picked reference objects, all reliable; picks in `figs/category_clusters.json`.
- **Verdict and cost slides (2026-12-09 ~22:45 UTC):**
  - New deck slide "Verdicts: tools and topology feedback work". It has one table row per intervention (verdict, evidence, next step); every number is sourced on an earlier slide.
  - New deck slide "Our full loop costs $0.11 per object", with `report/final/figs/fig_cost_compare.png` from `make_slide_figs.py` (`cost_compare()`, data `report/final/tables/cost_comparison.json`). It shows all 3DCodeBench rows with a logged or estimated cost, except the two the paper itself excluded, plus our 212-object conditions on a log axis. The 3DHarnessBench single-view range is shaded as context only.
  - Note for the talk: single-try Opus 4.7 ($0.073, 89% run) and several small models are cheaper than our loop; frontier coding agents cost $0.12–$0.68.
- **Primitive vs box modeling figure (2026-12-11):** `report/final/figs/fig_box_modeling.{pdf,png}` illustrates the "primitive modeling vs box modeling" paragraph. (a) is a chair built agent-style from `bpy.ops` cubes and cylinders, with labels for legs piercing the seat and the unattached backrest. (b) is the same chair box-modeled from one box with the T3 helpers. (c) shows extrude / inset / sweep / union, before → after. It's illustrative and uses no run data. The part counts under (a)/(b) (8 parts, 6 penetrating pairs, 2 islands vs 1, 0, 1) are `harness/part_analysis.py` run on these two hand-built chairs (`report/final/figs/box_modeling/meta.json`), not benchmark results. Rebuild: `harness/bin/blender5 -b --factory-startup --python report/final/box_modeling_fig_blender.py`, then `.vision-venv/bin/python report/final/make_box_modeling_fig.py`.
- **System diagram (2026-12-11, done):** flowchart of task → creator → Blender server (Loop 1: error feedback, B1) → feedback renderer + part report → judge (Loop 2: critique, L1, do-no-harm) → final script → offline evaluation against 3DCodeBench GT meshes; axis-1 inputs shown as optional. Horizontal paper version (drawn at print size, 7.4×2.55 in, 7 pt text; include at `\textwidth`): `report/final/make_system_diagram.py` → `report/final/figs/system_diagram.{png,pdf}`. Vertical slide version: `report/final/make_system_diagram_vertical.py` → `report/final/figs/system_diagram_vertical.{png,pdf}`.
- **Clay / part-ID judge renders figure (2026-12-11):** `report/final/figs/fig_clay_renders.{pdf,png}` accompanies the "Judge + clay renders" item. One row, SideTable only (round 1, az045; Sink and BasketBase were dropped at the user's request 2026-12-11 to keep the figure long and thin); columns are the agent's-materials render the L1 judge saw (`runs/20261209T055554Z_L1nofacts_init_g36flash_212`) and the clay and part-ID renders the R1 judge saw (`runs/20261209T094136Z_R1nofacts_init_g36flash_212_s1`). Both arms judge the same iter0 script. Objects were picked by a scan of all iter1 default renders for flat white object pixels. No run has a comparably pure black render (closest is Balloon, 67% of pixels below 0.04 luminance), so the caption should say "e.g. pure white". The judge verdicts on these objects are about the same in both arms (renders ablation is null), so the figure shows the setup only and not a win. Clay backgrounds differ by object (black vs. dark gray) exactly as rendered. Script: `report/final/make_clay_render_fig.py`.
