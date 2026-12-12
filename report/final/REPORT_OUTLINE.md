# Final report outline (draft 2026-12-11; updated with the 2026-12-11 free analyses and pending runs; sub-bullets added 2026-12-11)

Sources merged: `final_report_spec.pdf`, `PAPER_NOTES.md` (§1–7), `slides_outline.md` v3, `HANDOFF_presentation.md`,
the Google Slides deck (1ZVJEuQy…), `TODO.md`. Every number below is already in PAPER_NOTES §3 with its run ID / analysis JSON.

**Writing constraint (spec, "AI writing policy"):** the prose must be human-written; AI only for typo/grammar edits
(up to 50% deduction otherwise). So this file is bullets and pointers only. Turn bullets into prose yourself.

**Format:** ICLR template (reuse `report/midway/` LaTeX), ≤ 8 pages main text. References, authorship statement,
AI-use statement (after authorship) and appendix don't count.

**Proposed page budget:** Intro 1.0 · Related 0.6 · Methods 2.0 · Experiments 0.8 · Results 3.0 · Conclusion 0.6 = 8.0

---

## Title / author
- Keep "Improving Tools for Agentic 3D Modeling" (matches proposal + talk), or a result-forward subtitle:
  "…: the bottleneck is the signal, not the model" (talk framing v3, PAPER_NOTES §1).
  - Subtitle pros: tells the reader the headline before page 1; matches the talk.
  - Subtitle cons: strong claim resting on a 60-object, 1-sample ladder. Maybe soften: "…signal, not capability".
  - #7 landed (topology facts work inside the judge loop, 48/3, shape flat), so the subtitle is better supported; still 60 objects, 1 sample.

## Abstract (200–300 words): hit these beats
1. Problem: cheap LLM writes Blender 5.0 code from text; fails at 3 layers (doesn't run / wrong shape / badly built).
   - One clause on why code-built 3D matters (editable, procedural), then the three layers as the structure of the paper.
2. Setup: 3DCodeBench text-to-3D, 212 categories, Gemini 3.6 Flash creator + separate judge, own-output feedback only (no GT, checked every run).
   - "Own-output only" is the key difference from 3DHarnessBench; say it here so reviewers see it early.
3. Results, one clause each: retries 58→98% exec; API ref / helpers raise first-try exec to 69% / 72%;
   judge removes gaps (floating 1.68→0.30), shape only slightly; facts & render ablations null;
   a matched comparison with 3DCodeBench's own self-critique is null (cd 77/88, n=208);
   topology moves only when asked (40/10) or measured (49 of 57 improved; inside the judge loop 48/3), shape flat.
   - Keep the order = the three failure layers (run → shape → build quality).
   - Apiref exec: add "partly via less material code" or drop it from the abstract (material confound, 5.2).
   - #10 clause: "a separate judge is no better than the same model critiquing itself" (honest null; frames the judge as a design choice).
4. Contributions beyond prior work: corrected Chamfer, part-structure + quad-flow metrics, pre-registered paired ablations, $0.11/object.
   - Maybe also the held-out static checker (59% of crashes flagged, 0 false flags) if space allows.
   - End on the takeaway sentence (signal, not capability), not on cost.

## 1. Introduction (~1 page)
- **Motivation:** code-built 3D is editable/procedural, but only valuable if well built (assembly, clean quads), not just right silhouette.
  - Example: a chair whose legs float 1 cm below the seat scores fine on Chamfer but is unusable as an asset.
  - Three-layer framing (runs / right shape / well built); Figure 1 strip illustrates each.
  - Cheap models matter: frontier agents already run 80/80 (author's 3DHarnessBench audit), the open question is the cheap tier.
- **Gap:** 3DCodeBench: retries fix crashes, self-critique barely moves shape. 3DHarnessBench: gains come from target access, and agents numerically fit GT (Astra `least_squares` on 901k verts). Nobody tests *own-output* feedback with no target.
  - 3DCodeBench numbers to quote: Gemini 3.5 Flash 0.479 → 0.946 exec with retries; self-critique cd 0.0686 → 0.0685.
  - 3DHarnessBench: frame neutrally (their setting allows the target; ours forbids it), the overfitting example makes the point.
  - Our question = what can an agent do with only its *own* output as signal?
- **Research questions** (state explicitly, the spec asks for this):
  - RQ1 (axis 1, tools): do an API reference / modeling helpers raise first-attempt executability and build quality?
    - Why first attempt: retries already saturate final exec (98%), so first-try is where the headroom is (cost, tokens).
  - RQ2 (axis 2, feedback): does a separate judge improve shape/assembly, and do measured own-output facts or different renders help it?
    - Original headline question; the null results motivate RQ3.
  - RQ3 (emerged): is topology a capability problem or a signal problem?
    - Say honestly that it emerged from the data (judge never touched topology), not pre-planned at proposal time.
- **Preview of findings + contribution list** (3–4 bullets → one paragraph).
  - Contribution 1: harness + own-output feedback loop with a checked no-GT invariant.
  - Contribution 2: evaluation fixes (true-yaw Chamfer, part structure, quad flow).
  - Contribution 3: pre-registered paired ablations at 212, incl. honest nulls.
  - Contribution 4: topology ladder → signal, not capability.
- Figure 1 candidate: `figs/problem_{crash,shape,built}.png` (3-failure-layer strip) or hero before/after from `gallery/panel8_slide.png`.
  - Strip is better for the intro (sets up structure); save the hero for 5.4.

## 2. Related work (~0.6 page; could move to after Intro or before Conclusion)
- 3DCodeBench (task, stages, Table 1 retry result, optional API reference with no reported results).
  - We use their task, prompts, eval renders and GT; we reuse their vf protocol verbatim for #10.
  - Point out they ship an API reference but report no results with it → our apiref arm fills that.
  - Mention the Chamfer axis bug briefly here or in 3.5 (not both).
- 3DHarnessBench (target-access ladder; target measurements Table 4/S9 and tools S10 vs our own-output facts; overfitting audit). PAPER_NOTES §4 has the verified details and the comparison table.
  - Their "facts" are measurements of the target; ours are measurements of the agent's own output.
  - Their frontier agents vs our cheap model: different regime, complementary.
- Broader: LLM→CAD/Blender code generation, VLM-as-judge / self-refinement, agent tool design. Pull from `references.md`. **[need citations]**
  - Self-refinement literature: self-critique often fails without an external signal → our separate judge + measured facts sits there.
  - Tool design for agents (API docs in context, helper libraries) → RQ1.
  - Mesh quality / quad topology metrics in graphics (edge flow, valence) → background for 3.5.
- Optional compact version of the slide-3 comparison table (or move full table to appendix).
  - Columns: target access, feedback source, model tier, metrics. 3–4 rows max in main text.

## 3. Methods (~2 pages): frame as an agent system (spec: env / observation / action spaces)
### 3.1 Task formalization
- Input: text prompt only. Output: Blender 5.0 Python script → meshes. Scoring vs Infinigen GT, never visible to the loop.
  - Define success layers formally: exec (≥1 mesh), shape (cd_trueyaw, image sims), build (floating, islands, quad flow).
  - Note materials are stripped before scoring (upstream), relevant for the material confound later.
### 3.2 Agent environment
- **Action space:** creator writes a full script per turn (script mode). Tools: optional API reference, T3 helpers (box, extrude_faces, inset_faces, lathe, sweep, attach, union, mirror, smooth, bevel).
  - Why script mode and not tool-call-per-op: matches 3DCodeBench, so results are comparable; cheaper.
  - Helpers are prepended as one line; creator sees docs only. No helper sees GT.
- **Observations:** creator gets prompt, tracebacks, judge issues, (optionally) part facts / topology facts; never images. Judge gets prompt + own-output renders + (optionally) part facts.
  - Creator never sees images: design choice (cost, keeps judge role separate); listed as future work.
  - Make a small table: who sees what, per condition.
- **Blender server** (JSON-RPC, ours): run, render (Cycles / clay / ortho / part-id), `part_report`, `mesh_flow`.
  - Not the Blender Foundation MCP server; one sentence why (control over renders + measurements).
- **Static API checker `validate_script`** (offline only, not in the loop): AST pass over `bpy.ops` calls + kwargs, `bmesh.ops`, node type strings, socket keys, modifier types/props/enums, checked against an API inventory dumped from Blender 5.0.0 (`harness/blender_api_inventory_5.0.0.json`).
  - Inventory is dumped from the running Blender, so it's exact for 5.0.0, no doc scraping.
  - Offline only: we measure whether it *could* catch crashes; putting it in the loop is future work.
### 3.3 The loop (pseudocode box, Algorithm 1)
- attempt0 → ≤2 error retries (= B1/iter0) → ≤3 judge rounds → do-no-harm revert (keep latest running script).
  - Judge returns issues + `done`; stop on done or max rounds.
  - Do-no-harm = never accept a revision that fails to run; spell out it's exec-only, not metric-based (no GT).
- Topology-repair variant (rung 4): ≤2 rounds of mesh_flow facts, keep only if own bad loop ends drop.
  - Keep rule uses own-output metric only → still no GT, but optimizes the thing it reports; flag this here, discuss in 5.4.
- Judge + topology variant (#7): judge issues + mesh_flow facts each round, stop only when judge accepts AND topology clean; latest running script kept.
  - Difference from rung 4: no keep rule, judge can push shape changes at the same time → tests whether topology survives competing feedback.
  - Topology-only round when judge is done but topology dirty ("keep the shape as it is" + facts).
- Upstream self-critique variant (#10): 3DCodeBench's vf protocol verbatim (one call critiques its own 4 renders + rewrites, 2 rounds, failed fix reverts), started from the same iter0.
  - Matched on everything except who critiques: same model, same start, same 212, same metrics.
  - Faithful to upstream incl. its weaknesses (no retries on failed fixes; MALFORMED → stop). Only change: image labels renamed to pass the no-GT check.
- Figure: loop diagram (slide 4; needs a vector version for the paper).
  - Show the variants as dashed branches off the same box, not separate diagrams.
### 3.4 No-GT invariant
- `check_no_gt.py` checks (first prompt = benchmark prompt, no GT paths, no GT images, no GT file reads). PASS on every run. Contrast with 3DHarnessBench overfitting.
  - Plus `gaming_audit.py`: classifies fix mechanisms (sunk / attached / fused / deleted) so "defect removed" can't hide "part deleted".
  - Argue every feedback signal is own-output: facts measure the current mesh, can't encode a target.
### 3.5 Metrics (our contributions to evaluation)
- exec (first + final); `cd_trueyaw` (fixed upstream wrong-axis bug; Fork 0.584→0.008), report `cd_yawmin` alongside; F-score; DINOv3/SigLIP-2 + `_centered` + `dinov3_clay`.
  - Axis bug: upstream rotates about Z on Y-up GLBs → tries objects on their side; picks upside-down match 32/97. Reverses organic/manufactured gap.
  - `_centered`: upstream renders put parented meshes off-center.
  - `dinov3_clay`: shape-only image similarity, immune to material differences.
- Part structure: floating parts, islands (directional); penetration, n_parts (no direction; PI ordering in PAPER_NOTES §1).
  - Ordering: floating < touching ≈ penetrating < merged with clean topology. Which parts should merge is semantic → not measured.
  - Why absolute counts, not closeness to GT: GT itself interpenetrates; the defect vs GT is gaps.
- Quad flow: `loop_bad_term_per100`, `high_valence_frac` (fixtures 20/20). Figure: `figs/metric_quadflow.png` (+ `metric_chamfer`, `metric_floating`).
  - Intuition: edge loops that dead-end or poles with too many edges = hard to edit/subdivide.
  - Quad ratio alone is saturated (≈0.98 for baseline and GT), so it can't separate conditions.
  - Fixtures = hand-built meshes with known answers; mention as the validation.

## 4. Experiments (~0.8 page)
- Benchmark: 212 categories (108 organic / 104 manufactured), reliable subset 191. Model: Gemini 3.6 Flash both roles (note 3.5→3.6 serving).
  - Reliable = GT passed an oracle check; explain in one line, report both.
  - 3.5 requests silently served by 3.6 → we label g36flash, logs record served models.
- Conditions table (glossary labels): B0, B1, L1, L1−facts, R1−facts, B1+apiref, B1+T3, ladder rungs 1′/2/4, (J1 if finished).
  - Add #10 (self-critique) and #7 (judge + topology) rows.
  - Columns: what changes vs L1, n objects, samples, cost, route.
- Design choices to justify: ablations init from L1_212 iter0 (identical start, 77% cheaper); 2 samples for judge ablations; 1 sample for apiref/T3/ladder.
  - Identical start removes first-attempt noise from comparisons of the feedback phase; arms differ only after iter0.
  - Single samples: say what that limits (exec claims at 212 only, no variance estimates).
- Stats: pre-registered paired exact sign tests / McNemar, Holm within families, bootstrap CIs; plans + timestamps + amendments in `analyze_ablation.py` / `analyze_apiref.py`. metrics_v2 labeled as a second, post-hoc-planned analysis.
  - Primary/secondary/exploratory metric tiers fixed before data; say Holm only applies within the primary family.
  - Clearly mark post hoc analyses (material confound, detail audit, validate_script) as such in text.
- Baselines from prior work: 3DCodeBench self-critique (re-scored replay, indirect), cost comparison.
  - Indirect replay kept for context; #10 is the matched version.
- Ladder: 60-object subset, OpenRouter route, route-matched baseline.
  - How the 60 were chosen (check PAPER_NOTES / ladder config) **[verify]**.
- **Route:** direct Gemini key ran out mid-project; later runs use OpenRouter (same model, same price). Route check on the 60 (`route_check.json`): no detectable difference on shape, image, structure, exec or cost (one unadjusted p 0.04 of 10). New judge-loop runs still get a route-matched L1−facts arm.
  - attempt0 exec 56.7% direct vs 45.0% OR, p 0.21, n=60 → can't rule out a small exec difference; that's why route-matched arms.
- **Self-critique control (#10)** and **judge + topology (#7)**: plans `selfcrit` / `judge_topo` in `analyze_ablation.py`, fixed 2026-12-11 19:33 UTC before any data; runs `20261211T194453Z_*_or` (worker).
  - #10 primaries: cd_trueyaw, dinov3_centered. #7 primaries: bad loop ends, high valence; shape metrics as no-harm secondaries.
  - Stage comparison for #10: our iter3 vs their iter2 (each protocol's own final); same-round comparison is exploratory.

## 5. Results (~3 pages)
### 5.1 Main results table
- `tables/main_results.tex` (post-retry common set n=205 for loop rows; own-executed for exec). Split organic/manufactured, reliable/all (AGENTS.md reporting rule; full splits go in appendix).
  - Explain the common set in the caption (why 205 and not 212).
  - Bold nothing unless it's a significant paired difference; table is descriptive, tests come in 5.2–5.4.
  - One sentence reading guide: "rows group by failure layer".
### 5.2 RQ1: Tools fix first attempts
- B0 57.5% → B1 98.1%. First try: +apiref 69.3% (58/33, p 0.012), +T3 72.2% (Holm 0.010). Manufactured gains most.
  - Retries = table stakes (reproduces 3DCodeBench); our contribution is moving the first try.
  - Why manufactured gains most: more API-heavy constructions (bevels, booleans, arrays)? Check before claiming **[verify]**.
- Invented-API failures 45→23 (apiref). T3 Chamfer 124/82 (Holm 0.021); topology primary n.s.; helpers used in 26%.
  - Apiref works through the failure type it targets (invented API) → mechanism, not just a number.
  - T3: shape improves but topology doesn't; low adoption (26%) caps any topology effect.
- Figure: `figs/fig_exec_ladder.png`.
- **Material confound (`material_confound.json`, post hoc):** both prompts cut material code (79% → 43% / 38%), and in B1 scripts with material code run less often (54.7% vs 69.0%). Counting material-code failures as runs (an optimistic bound): apiref +11.8 → +8.0 pts, **p 0.012 → 0.082 (not robust)**; T3 +14.6 → +10.4 pts, **p 0.0017 → 0.026 (robust)**, manufactured p 0.013. → State the apiref exec claim with this caveat; the T3 claim stands.
  - Material code is stripped before scoring, so crashes in it are pure loss (≈22% of all 3.5 outputs in the replay).
  - Framing: part of the apiref gain is "write less risky code", not "write correct API". Still a real benefit for users, but a different mechanism.
  - Practical implication: a no-material instruction might be a free exec win (L1+nomat, not built → future work).
- **Static checking as an alternative (`validate_script.json`, post hoc):** flags the crashing line in 54/90 (60%) of 3.6 first-attempt failures, ~71% of API errors (invented 32/45, drift 20/28), 0 of logic/bmesh; 3.5 replay 77/114. Flags 0/122 scripts that ran (1/86 after retries). Tuned on these failures, so the headline is the **held-out** number (`validate_script_heldout.json`, checker frozen): **73/123 (59%) of first-attempt crashes flagged on the failing line, 78% of API errors; 0/421 false flags on scripts that ran** (vs 60% on the tuning set: no overfitting).
  - Point: ~3/4 of API crashes are catchable before running Blender, for $0 → cheaper than a retry.
  - Limits: misses logic and bmesh-state errors entirely (needs execution); top misses = removed APIs like `Mesh.calc_normals`, duplicate `faces.new`.
  - Held-out sets = apiref and T3 runs → different prompts than tuning, a real distribution shift.
  - Future: put it in the loop as a pre-execution check.
### 5.3 RQ2: Separate judge fixes gaps; feedback variants are null
- Within-arm: floating 19/4 (facts), no-facts cd 62/36 (Holm 0.011), dino 64/34. Shape gain small (mean −0.003).
  - Lead with the floating parts result: that's what the judge reliably does.
  - Shape: significant in sign test but tiny in magnitude → say both.
  - n=20 pilot (6/7 better) did not replicate at 212: good example of why n=20 is noise.
- Indirect vs 3DCodeBench self-critique: 27/34 cd, 8/5 floating (`vf_replay_compare.json`).
  - Caveat list: different model, start, instance set → context only.
- **#10 matched comparison (`selfcrit_ablation.json`, n=208): null.** Upstream self-critique vs our no-facts judge, same model/start/objects/metrics. Replaces the indirect row; keep the indirect one in the appendix.
  - Primary: cd self-crit better/worse 77/88 (Holm 0.87), dinov3_centered 84/81 (Holm 0.88). Floating 11/10, islands 15/13. Null in organic, manufactured, reliable; same-round (iter2 vs iter2) also null.
  - Process differs even though outcomes don't: self-critique revises 71% of objects vs judge 41%; 41 of its fixes crashed and reverted (no retries upstream); it removes floating parts by deleting them more often (9 of 19 vs 3 of 17).
  - Cost: self-critique $9.53 vs judge $7.29 for 212 (≈$0.045 vs $0.034/object on top of the shared iter0).
  - Framing: "separate judge" is a design choice, not a measured win. This sharpens the paper: the feedback *source* doesn't matter much; what matters is whether the signal measures the defect (RQ3).
  - Caveat: this run's judge arm shows a weaker within-arm shape gain (cd 46/40, p 0.59) than the direct-route L1−facts (62/36, Holm 0.011). One sample; say it.
- Ablations (head-to-head): facts cd 54/53, renders cd 52/62; penetration lower w/o facts 36/19 (Holm 0.060). metrics_v2 null.
  - Facts don't change shape; they change *how* gaps get fixed (more embedding → more penetration). Link to 5.5 mechanisms.
  - Penetration has no direction (PI ordering), so it's a behaviour difference, not a harm.
- Power: renders null is tight (rules out >~35% of loop effect); facts null is weak.
  - Say what effect size each null can exclude; don't just say "no effect".
- Figure: `figs/fig_judge_winloss.png` or `fig_forest_chamfer.png`.
  - Forest plot scales better if #10 and #7 rows are added.
### 5.4 RQ3: Topology is a signal problem
- Judge loop: topology untouched (39/26 n.s.). Ask (rung 2): bad loop ends 40/10 (Holm 5e-5), shape flat. Measure (rung 4): 49 of 57 improve (by-construction keep rule; say so), 40.2→3.1, held-out shape 23/26.
  - Ladder logic: same model, same objects, only the signal changes → if topology moves, the capability was there.
  - Rung 4's 49/57 is partly guaranteed by the keep rule; the real evidence is the size of the drop and that held-out shape didn't suffer.
  - Hero figure: before/after wireframes (panel8).
- **Detail audit (`repair_detail.json`, post hoc):** 49 repaired objects, fine-detail metrics flat (F@1% 28/21, clay DINOv3 23/26, normal consistency 26/23). 10/49 cross a fixed detail-loss threshold, about matched by same-size gains (clay drops 4 vs gains 3); face count collapses asymmetrically (<50% of iter0 in 7; FruitPineapple clay −0.23, Fish −0.12).
  - Addresses the obvious objection "it just simplified the mesh". Answer: mostly not, but some objects do lose detail.
  - Show FruitPineapple as the failure case (panel9).
  - Motivates a detail guard as future work.
- **#7 topology facts inside the judge loop (`judge_topo_ablation.json`, n=58): works.** vs the route-matched judge: bad loop ends 48/3 (Holm 4e-11), high valence 33/11 (Holm 0.0013); shape flat (cd 27/25, dino 26/26, F@2% 29/23, all Holm 1).
  - No keep rule here, so this answers the rung-4 objection: the signal works without a metric-specific acceptance test, while the judge pushes shape changes.
  - Within-arm 40.2 → 8.5 (median 22.4 → 0.09) vs rung 4's 3.1: competing feedback costs some, most survives.
  - Manufactured: loop ends significant, valence n.s. (Holm 0.50). Penetration up 20/6, parts down 22/7: rewrites merge parts (good under the PI ordering).
  - F@1% 23/29, normal consistency 25/27, n.s.: no clear detail loss, but check the face-count / detail audit on this run too.
  - Visual: ArmChair in `gallery/run_compare` (scattered pieces → coherent chair, both topology arms).
- Figures: `figs/fig_topology_ladder.png`, `gallery/panel8_slide.png`; failure cases `panel9`.
### 5.5 Analyses (spec: failure modes and their frequency)
- Failure taxonomy at 212: invented 50%, drift 31%, logic 16%, bmesh 3%; material domain 14% (vs 41% for 3.5 replay).
  - Compare with 3.5 replay mix (47% drift, 42% invented): newer model invents more, drifts less?
  - Ties to RQ1: apiref targets invented, validate_script catches both.
- How many crashes are statically preventable: `validate_script` result above (could go here instead of RQ1).
  - Pick one place; RQ1 if framed as a tool, here if framed as diagnosis.
- What the judge asks for (1,239 issues): floating 30 / shape 22 / missing 17 / material 0. Missing-part and shape feedback are followed by held-out gains; floating feedback fixes the count, not the shape.
  - Judge never asks about topology → direct motivation for RQ3. Use this as the bridge sentence.
  - Material 0: judge correctly ignores what isn't scored (or doesn't see it in clay?) **[verify which renders]**.
- Fix mechanisms: sunk / attached / fused / deleted; facts-arm judge asks to embed 33% vs 17%. That's the mechanism for extra penetration.
  - L1_212 audit: of 21 floating at iter0, 10 removed floats while cd got worse → "fixing the count" isn't always fixing the object.
- Judge calibration: sent-back objects really are worse (p 0.010); facts decouple Δscore from Δcd.
  - Judge is informative about which objects need work, even if its fixes are modest.
- T3 adoption split (exploratory): helper users 38/13 on bad loop ends.
  - Selection effect possible (easier objects use helpers?) → exploratory only.
- Cost: L1 $0.106/object vs coding agents $0.12–0.68 (`fig_cost_compare.png`; not a quality-per-dollar claim).
  - Note 3.6 Flash prices double 2027-01-01; costs are at 2026 prices.
  - Total project API spend could go in the appendix cost table.

## 6. Conclusion / limitations / future work (~0.6 page)
- Findings in 3 sentences (retries+tools → exec; judge → gaps; topology → needs a signal).
  - Close with the general lesson: for cheap agents, give them measurable signals about their own output; many "capability" gaps are signal gaps.
- Limitations (PAPER_NOTES §5–6): single cheap model; single samples for apiref/T3/ladder; ladder 60 objects + OpenRouter; rung 4 keep rule optimizes its own metric and can lose detail; material confound in image metrics; matched self-critique control is one sample; no semantic-segmentation metric; reference alpha-channel bug; Uni3D missing; GT topology quality is mixed ("garbage in", deck slide 12).
  - Group them: (a) scale/samples, (b) metric gaps, (c) benchmark/GT issues. Easier to read than a flat list.
  - Most important one to own: one model, one tier → generalization to frontier agents unknown.
- Future: topology facts inside the judge loop with a detail guard; T3 v2 + adoption; creator-sees-renders; image-to-3D; own-output tools for frontier agent CLIs.
  - #7 landed, so drop "topology facts inside the judge loop" from future work; keep "detail guard" and "at 212 / more samples".
  - Add validate_script in the loop and the no-material instruction (both cheap follow-ups).

## Back matter (not counted)
- References (`refs.bib` from midway + new).
- **Authorship statement** (required, one paragraph, even single author).
  - Who designed, ran, analysed, wrote; acknowledge PI/TA guidance (e.g. the part-structure ordering).
- **AI use statement** (required, after authorship; ICLR 2027 policy). Be specific: Claude Code wrote most harness code and ran/analysed experiments; prose human-written; AI for copy-editing only. Midway's `AI use disclosure` section is a starting point.
  - Also mention: AI-assisted literature lookup (if used), figure scripts, slide outline drafts.
  - Mention how AI-generated analyses were checked (pre-registration, fixtures, regression re-runs).
- **Appendix:** full results tables by group; all paired tests by subset (`tables/appendix_paired_tests.{md,tex}`, `appendix_tables.py`); route check; repair detail audit; validate_script per-kind table; Chamfer axis bug figure (`report/midway/figs/chamfer_alignment.pdf`); full 3DHarnessBench comparison; judge prompts; pre-registration timestamps + amendments; no-GT check details; gallery panels 1–7; T3 helper API; mesh-flow fixture definitions; cost table; known issues list.
  - Order the appendix to follow the main text (methods → RQ1 → RQ2 → RQ3), with a one-line pointer from each main section.
  - #10 / #7 full tables are in `tables/appendix_paired_tests.*` (rebuilt 2026-12-11); add stop-reason breakdowns.

## Other submission items (spec checklist), not yet done
- [ ] **GitHub repo + README** (install the three venvs from lockfiles, `.env` keys, run quick-start, reproduce eval). No README exists at project root yet, and the directory isn't a git repo. Exclude `.env`, `runs/` bulk.
  - README sections: what it is, install, smoke test, run a loop, score a run, reproduce a table.
  - Check `.env`, `runs/`, `external/` excluded before first push.
- [ ] **Artifacts links text file** (deck, repo, maybe HF dataset of run outputs / gallery page).

## Figure inventory (all script-generated, in `report/final/`)
| Fig | File | Script | Section |
|---|---|---|---|
| 1 | `figs/problem_*.png` | `make_problem_tiles.py` | Intro |
| 2 | loop diagram | **to draw** | 3.3 |
| 3 | `figs/metric_*.png` | `make_metric_fig.py` | 3.5 |
| 4 | `figs/fig_exec_ladder.png` | `make_slide_figs.py` | 5.2 |
| 5 | `figs/fig_judge_winloss.png` | `make_slide_figs.py` | 5.3 |
| 6 | `figs/fig_topology_ladder.png` + `gallery/panel8_slide.png` | `make_slide_figs.py`, `make_gallery.py` | 5.4 |
| T1 | `tables/main_results.tex` | `results_table.py` | 5.1 |
| App | `fig_t3_split`, `fig_forest_chamfer`, `fig_cost_compare`, panels 1–7, 9, `render_setups.png` | | Appendix |
Slide figures are PNGs sized for slides. For the paper, re-export as PDF at column width.
