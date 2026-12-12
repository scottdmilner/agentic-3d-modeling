# Final presentation: outline v3 (2026-12-09 ~20:40 UTC; results freeze 21:00 UTC; talk 23:00 UTC)

Previous drafts: `slides_outline_v1_draft.md` (v2 was overwritten by this version; v3 adds the topology ladder, the
harness comparison table and the indirect self-critique comparison).

**Google Slides deck (built 2026-12-09 ~21:20 UTC, stock Simple Light theme, 12 slides + 5 backup):** https://docs.google.com/presentation/d/1ZVJEuQyceO5aRR9pZZKWjeSGw6LdllTAnFVmg70hqYo/edit. Figures are gray placeholder boxes naming the file to drag in; speaker notes carry the talk track and timing.

**Format:** 7 min talk + 3 min Q&A, one speaker. Google Slides, with a stock basic theme (e.g. "Simple Light"), not a custom theme.
One idea per slide, figures over text. 11 slides, target ~6:55 total (tight: rehearse and cut words, not slides).

**Story (v3):** for a cheap model writing Blender code, retries fix crashes and tools fix first attempts. A separate
judge fixes gaps between parts, but neither the judge nor any feedback variant we tried moves topology, because
nothing in the loop asks about it. When we *ask* for clean topology, or *measure it for the agent* from its own output,
topology improves almost every time (49/0) at no measurable shape cost. **The bottleneck is the signal, not the model's ability.**

**Running thread: how this differs from 3DCodeBench and 3DHarnessBench.** Slide 3 sets up the contrast as a table, each
result slide carries a one-line "vs prior work" footer (marked ▸), and slide 11 pays it off.

Every number traces to `PAPER_NOTES.md` §3/§4 and `runs/_analysis/*.json`. Figures: `report/final/figs/` (scripts listed at the end).

---

1. **Title** (0:10)
   - Improving Tools for Agentic 3D Modeling. Name, course.
   - Hero image: one object before and after (pick from the gallery).

2. **The problem** (0:35)
   - An LLM writes a Blender Python script from a text prompt, and the script builds the object.
   - Visual: three failure layers on real outputs: the script doesn't run → the shape is wrong → parts float, or the object is stacked primitives with bad topology.
   - Name the failure layers in plain words here; the precise metrics come on slide 6.
   - Why it matters: code-built 3D is editable and procedural, but only if it's well built, not just roughly the right silhouette.

3. **Prior work and the gap** (0:45). The key contrast slide: a native Slides table, no prose.

   | | 3DCodeBench | 3DHarnessBench | Ours |
   |---|---|---|---|
   | Task | Text → Blender code (212 categories) | Image or 3D → Blender code (100 + 10 objects); target given | Text → Blender code (the same 212) |
   | Agent | One model, scripted stages | Frontier agent CLIs over the Blender MCP server | Cheap model (Gemini 3.6 Flash), scripted loop |
   | Who critiques | Same model, its own renders | The agent, against the target | A separate judge model |
   | Feedback describes | Own renders | **The target** (views, measurements, GT in the scene) | **Own output only** (renders + measured part and topology facts) |
   | Modeling tools | None | Measurement tools (on the target) | API reference, modeling helpers |
   | Part / topology metrics | None | Betti numbers | Floating parts, islands, quad edge flow, Betti |
   | Can the agent fit the GT? | No | Yes: agents fit GT vertices numerically | No, by construction; checked on every run |

   - Speaker note: 3DCodeBench showed error retries fix crashes but self-critique barely changes shape. 3DHarnessBench's gains come from more access to the target; with full 3D access, agents ran `scipy.optimize.least_squares` on 901k GT vertices.
   - **Gap (one line on the slide):** with no target to fit, can feedback about the agent's own output, and better tools, improve shape, assembly and topology?
   - Sources: PAPER_NOTES §4 (3DHarnessBench, verified against the arXiv HTML), `harness/3DCODEBENCH_NOTES.md`.

4. **Our system** (0:50)
   - Loop diagram: creator (Gemini 3.6 Flash) → our Blender server → renders + measured part facts → separate judge → revise (≤3 rounds), with a do-no-harm revert.
   - Two levers:
     - **Tools** (axis 1): API reference, T3 modeling helpers (box, extrude, lathe, attach, …).
     - **Feedback** (axis 2): measured facts on/off, Cycles vs clay + part-id renders, and own-output topology facts (slide 10).
   - No-GT invariant: `check_no_gt.py` passes on every run.

5. **Experiment setup** (0:25)
   - 212 categories (108 organic, 104 manufactured). Gemini 3.6 Flash as creator and judge. Pre-registered paired tests; 2 samples for the judge ablations.
   - Condition ladder: B0 (upstream, 1 try) → B1 (+≤2 error retries) → L1 (+judge, ≤3 rounds) → ablations / +apiref / +T3. Topology ladder on a 60-object subset (slide 10).
   - **How to read our numbers:** "124/82" = number of objects where the new condition is better / worse than its baseline (ties dropped; sign test).

6. **How we measure** (0:45). Four tiles, one picture and one plain sentence each.
   - **Runs?** The script executes and produces at least one mesh. Reported on the first try and after retries.
   - **Shape: Chamfer distance.** Average distance from points on our object to the nearest point on the reference, and back. Lower is better.
   - **Assembly: floating parts.** Parts that touch nothing else. Gaps are always a defect; touching, overlapping and merged parts are all acceptable.
   - **Topology: bad edge-loop ends per 100 edges.** Clean quad meshes have edge loops that flow; primitives and triangle fans end them abruptly.

   <img src="figs/metric_chamfer.png" width="32%"> <img src="figs/metric_floating.png" width="22%"> <img src="figs/metric_quadflow.png" width="44%">

   - Footnote: also image similarity (DINOv3 on renders). The reference objects are used only for scoring and are never shown to the agent.
   - ▸ We fixed upstream's Chamfer (it rotated about the wrong axis) and added quad topology, which neither benchmark measures.

7. **Result 1: tools fix first attempts** (0:35)
   - B0 57.5% → B1 98.1% after retries. First attempt: +apiref 69.3% (p 0.012), +T3 72.2% (Holm 0.010). Gains are concentrated in manufactured objects; invented-API failures halve.

   ![Executability ladder](figs/fig_exec_ladder.png)

   - Optional second visual: gallery panel 5 (`gallery/panel5_apiref_first_attempt.png`).
   - ▸ Reproduces 3DCodeBench's retry result, then raises first-attempt executability with tools. 3DHarnessBench doesn't study API failures (frontier agents rarely crash).

8. **Result 2: the judge fixes gaps, not shape** (0:50)
   - Floating parts 1.68 → 0.30 (post-retry common set). Chamfer barely moves.
   - Fix mechanisms: fused, sunk, deleted.

   ![Gallery panel 4: floating parts fixed](gallery/panel4_floating_fixed.png)

   - **Side-by-side with 3DCodeBench's harness** (small table; `runs/_analysis/vf_replay_compare.json`, from `report/final/vf_replay_compare.py`):

     | | 3DCodeBench self-critique (2 rounds) | Our separate judge (≤3 rounds) |
     |---|---|---|
     | Chamfer, better / worse | 27 / 34 (p 0.44) | 42 / 31 (p 0.24) |
     | Floating parts, better / worse | 8 / 5 (p 0.58) | **19 / 4 (p 0.003)** |
     | Objects | 74 (replay of their published outputs) | 206–208, 2 samples |

   - Label on the slide: **indirect, not a matched comparison.** Their row replays the authors' published Gemini 3.5 Flash outputs, and their critique starts from the single attempt; ours is Gemini 3.6 Flash starting after retries. Both rows use our metrics (true-yaw Chamfer, floating parts) and the same sign test.
   - Takeaway: neither harness moves shape consistently; only the separate judge with part facts consistently removes gaps.
   - ▸ Unlike 3DCodeBench's self-critique, the separate judge fixes part structure, which neither benchmark measures.

9. **Result 3: feedback variants are null** (0:35)
   - Facts vs no facts: Chamfer 54/53. Cycles vs clay + part-id renders: 52/62. All metrics_v2 families null.
   - Say it straight: the renders null is tight (rules out > ~35% of the loop's own effect); the facts null is weak (its CI is about as wide as the loop effect).

   ![Forest plot: loop effect vs feedback-variant effect on Chamfer](figs/fig_forest_chamfer.png)

   - ▸ 3DHarnessBench's measurements help because they describe the target (10 instances, 1 model). Own-output part facts at 212 × 2 samples don't move shape. Frame this as a contrast, not a replication.

10. **Result 4: what moves topology** (1:00). The new headline result.
    - Judge loop: topology untouched (39/26, n.s.). Helpers: Chamfer 124/82 (Holm 0.021), but topology only where they're used (26% of scripts; split figure in backup).
    - **Ask for clean topology** (creator prompt, no tools): bad loop ends 40/10 (Holm 5e-5), shape flat (29/24).
    - **Measure it for the agent** (own-output topology facts, ≤2 repair rounds, no judge, no GT): bad loop ends **49/0** (Holm 7e-15; 40.2 → 3.1 per 100 edges), shape flat (23/26).

    ![What moves topology](figs/fig_topology_ladder.png)

    - Example visual (second build or the slide after): gallery panel 8, modeled-mesh wireframes before and after the repair (ArmChair also gets assembled, CD 0.034 → 0.016; Sink 122 → 0 bad loop ends).

    ![Gallery panel 8: topology facts repair the mesh](gallery/panel8_topology_repair.png)

    - Honest-failure visual (backup, or one row on the slide): gallery panel 9. Fish's body disappears in the repaired version (CD 0.006 → 0.036, likely flipped normals). Panel 8's Pineapple loses its scales.

    ![Gallery panel 9: where topology repair cost shape](gallery/panel9_topology_repair_cost.png)

    - Caveats in the footer: 60-object subset, one sample, OpenRouter route. The repair keep-rule optimizes the measured metric, so some revisions simplify detail (FruitPineapple's scales smoothed away); aggregate shape shows no harm.
    - ▸ Neither benchmark measures quad topology. Our topology facts describe only the agent's own mesh, so there is no target to overfit.

11. **Takeaways, how this differs, and next steps** (0:40)
    - New relative to prior work:
      1. Text-to-3D with own-output-only feedback (no-GT check on every run).
      2. The model can build clean topology; it just never gets the signal. Own-output topology facts supply it (49/0).
      3. Part-structure and quad-topology evaluation.
    - Next:
      - put topology facts into the judge loop (with a detail-preservation guard);
      - T3 v2 (hollow lathe, materials) and raising helper adoption;
      - second samples for apiref, T3 and the ladder; the full 212 for the ladder;
      - a held-out VLM segmentation audit.
    - Caveats line: single samples (apiref, T3, ladder), the material confound in image metrics, post hoc analyses labeled as such.

**Backup slides (Q&A):**
- T3 split by helper use: `figs/fig_t3_split.png`, gallery panel 6 (`gallery/panel6_t3_bad_terms.png`, now modeled-mesh wireframes)
- J1 ranked + segmentation judge (if done by 21:00; otherwise the early check, labeled as such)
- full results table (`tables/main_results.md`)
- judge calibration; what the judge asks for (floating 30%, shape 22%, missing parts 17%)
- what the judge sees: gallery panel 7
- material confound + clay metric
- cost per condition
- the Chamfer axis bug (`report/midway/figs/chamfer_alignment.pdf`)
- the full 3DHarnessBench comparison table (PAPER_NOTES §4)
- the T3 plan amendments; the ladder runs on OpenRouter

## Figures (all script-generated, in `report/final/figs/`)
- `make_slide_figs.py` (`.vision-venv/bin/python`): `fig_exec_ladder.png` (slide 7), `fig_forest_chamfer.png` (slide 9), `fig_topology_ladder.png` (slide 10), `fig_t3_split.png` (backup); plotted values in `slide_figs_numbers.json`.
- `fixture_dump_blender.py` (via `harness/bin/blender5`), then `make_metric_fig.py`: `metric_quadflow.png`, `metric_chamfer.png`, `metric_floating.png` (slide 6).
- `vf_replay_compare.py` → `runs/_analysis/vf_replay_compare.json` (slide 8 table).
- Gallery: `make_gallery.py --centered` (`.vision-venv/bin/python`) → `gallery/panel1–9` + `README.md` (selection rules). Wireframe tiles (panels 6, 8, 9) come from `render_wire.py` (clay + `cage_wireframe` overlay, cached in `gallery/_wire/`): run `make_gallery.py`, then `render_wire.py` for the missing tiles, then `make_gallery.py` again.
- Still to draw in Slides: loop diagram (slide 4), problem visual (slide 2). Slide 3 and the slide 8 comparison are native tables.
