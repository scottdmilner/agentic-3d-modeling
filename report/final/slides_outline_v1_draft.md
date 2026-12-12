# Final presentation: outline (draft 2026-12-09 ~18:50 UTC; results freeze 21:00 UTC; talk 23:00 UTC)

Story in one line: **for a cheap model writing Blender code, retries fix crashes, an API reference and modeling helpers
fix first attempts and part assembly, but none of the judge-feedback variants we tried moves shape or topology. The
reason is that no signal about topology reaches the loop. Tools help where they're used, and adoption is the bottleneck.**

Every number below traces to `PAPER_NOTES.md` §3 and `runs/_analysis/*.json`. Figures come from scripts in `report/final/`.

1. **Title.** Improving Tools for Agentic 3D Modeling. Gemini 3.6 Flash, Blender 5.0, 3DCodeBench (212 text-to-3D categories).
2. **Problem.** An LLM writes a Blender script from text. Three failure layers: it doesn't run → the shape is wrong → the topology is bad (stacked primitives, floating parts, triangle fans). Two levers: *tools* (axis 1) and *feedback to a separate judge* (axis 2).
3. **Setup and the no-ground-truth rule.**
   - Loop diagram: creator → Blender server → judge → revise.
   - Contrast with 3DHarnessBench: their measurements describe the *target*, which lets agents numerically fit it. Ours describe only the agent's own output, and `check_no_gt.py` passes on every run.
   - Pre-registered paired tests, 212 instances, 2 samples for the judge ablations.
4. **Metrics we added.**
   - Shape: true-yaw Chamfer (upstream rotates about the wrong axis), F-score, normal consistency.
   - Structure: floating parts, islands. Penetration has no direction (PI ordering: gap < touch ≈ penetrate < merged).
   - **Quad topology** (new; 3DHarnessBench has none): high-valence vertices, edge-loop terminations. 20/20 fixture checks.
   - Material-independent image similarity (clay renders).
   - Figure: fixture examples (quad sphere vs UV sphere; stacked vs extruded table).
5. **Result 1: executability.**
   - B0 57.5% → B1 98.1% (retries).
   - First attempt: +API reference 69.3% (p 0.012), +T3 helpers 72.2% (Holm 0.009). Gains are concentrated in manufactured objects.
   - Invented-API failures halve.
   - Caveat: both prompts also cut material code (79% → ~40%).
   - Figure: exec ladder. Gallery panel 5.
6. **Result 2: the judge loop removes floating parts, not shape error.**
   - Floating 1.68 → 0.30 (post-retry common set). Chamfer barely moves.
   - Mechanisms: fused, sunk, deleted. Gallery panel 4 (CauliflowerCoral fused; HookBase hooks deleted).
7. **Result 3: axis-2 ablations are null.**
   - Facts vs no facts: Chamfer 54/53. Renders, Cycles vs clay+part-id: 52/62.
   - Every metrics_v2 family is null too.
   - Power: renders rule out a between-arm effect > ~35% of the loop's own effect.
   - Figure: forest plot of the between-arm CIs against the within-arm effect.
8. **Result 4: what the judge does** (1,820 verdicts).
   - Focus: floating 30%, wrong shape 22%, missing parts 17%; materials ~0.
   - Missing-part and shape feedback is followed by real gains (cd 37/18, 70/40). Floating feedback fixes the count, not the shape.
   - Facts make the judge ask to *embed* parts (33% vs 17%).
   - Judge views: gallery panel 7 (what the judge sees).
9. **Result 5: T3 modeling helpers.**
   - Chamfer better 124/82 (Holm 0.017); first-attempt exec +14.6 pts.
   - **Topology improves only where the helpers are used:** bad loop ends 38/13 (n = 55). Adoption is 26%.
   - Without helpers, the guidance text alone improves shape.
   - Figure: split by helper use. Spot check (T3 vs B1 vs ground truth). Gallery panel 6.
10. **Result 6: J1, ranked + segmentation judge** (if ready by 21:00).
    - The judge decides "same piece" vs "separate piece" (legs vs cushions), ranks missing > shape > proportion > gap > merge.
    - J1 vs R1−facts.
11. **Lessons and caveats.**
    - No topology signal in any judge condition.
    - Material confound in image metrics, and blown-out Cycles judge views for ~21% of objects.
    - Single samples for apiref and T3. Post hoc analyses are labeled as such.
12. **Next.**
    - (B) own-output topology facts that name the helper to use; T3 v2 (hollow lathe, materials); raise adoption.
    - Held-out VLM segmentation audit; second samples.
13. **Cost.** Total API spend, $/instance per condition (results table).

Backup slides: results table (post-retry common set), judge calibration, failure taxonomy, 3DHarnessBench comparison table.
