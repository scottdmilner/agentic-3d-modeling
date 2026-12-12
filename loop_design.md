# Creator / Judge Loop: Design Sketch

_Draft 2026-11-04. Built to plug into 3DCodeBench ([repo](https://github.com/gaoypeng/3dcodebench))._

## 0. What 3DCodeBench already has (and what's missing)

`core/runner.py` has a **`visual_feedback` mode** (`--max-critique-iterations N --render-views`). It works like this:
- The **same model** acts as critic and fixer in a single call. It gets the description, its previous script and 4 Cycles turntable renders (512², 64 spp, 3-point area lights from `core/render.py`). It replies `NEEDS_FIX: YES/NO`, a short assessment, and a **full replacement script**.
- A "do-no-harm" revert restores the previous script if the fix fails to render.

Gaps for our project:
- **It doesn't look runnable as released.** `core/visual_critique.py` loads prompts from `prompt/` (singular), but the repo has `prompts/`. The `visual_critique_user_template_{text,image}.txt` files are also missing. Needs a small patch.
- Creator and critic are one call, so there is no separate judge.
- The render setup is fixed (axis 2 needs it to vary).
- The model rewrites the whole script each turn and has no tools (axis 1 needs tools).
- It can't say "modify face 14", because there is no persistent scene.

**Plan:** use their patched `visual_feedback` as **baseline B0**, and write our own orchestrator for everything else. Reuse their metrics as-is, since they take a GLB plus the reference directory.

---

## 1. Architecture

```
               ┌────────────────────────── Orchestrator (per instance) ──────────────────────────┐
 prompt / ref  │                                                                                  │
 ───────────▶  │  ┌──────────────┐  actions   ┌────────────────────┐  snapshot  ┌─────────────┐  │
               │  │   CREATOR    │──────────▶ │  Blender session   │──────────▶ │  FEEDBACK   │  │
               │  │ (LLM + tools │ ◀──────────│  (persistent bpy   │            │  RENDERER   │  │
               │  │  + skills)   │  results   │   process / MCP)   │            │ (condition  │  │
               │  └──────▲───────┘            └─────────┬──────────┘            │  = axis 2)  │  │
               │         │ critique (JSON)              │ GLB per iter          └──────┬──────┘  │
               │  ┌──────┴───────┐                      ▼                              │ images  │
               │  │    JUDGE     │◀─────────────────────────────────────────────────────┘ + stats │
               │  │ (VLM, sep.)  │                                                                │
               │  └──────────────┘                                                                │
               └──────────────────────────────────────────┬──────────────────────────────────────┘
                                                          ▼  final.glb + every iter_k.glb
                                    3DCodeBench metrics (FIXED canonical render — never varied)
```

**Key separation:** the feedback renderer is the variable we test in axis 2. The evaluation renderer is 3DCodeBench's canonical setup and never changes. Otherwise we'd be grading the judge with its own kind of images.

---

## 2. Components

### 2.1 Blender session
- Starting point: a long-lived `blender --background` process running a small socket/JSON-RPC server, or the Blender MCP server.
- **Script mode** (matches 3DCodeBench): the creator submits a full script and the session resets and runs it. Used for B0 and ablations without tools.
- **Tool mode** (axis 1): the scene persists across calls. Every tool call is logged, so the run can be replayed as a `.py` script for reproducibility and to fit 3DCodeBench's "output a script" format.
- After every creator turn: export `iter_k.glb` (geometry-only, white) and save `iter_k.blend`.

### 2.2 Creator tools (axis 1)
Grouped by what they change. Each group can be switched off for ablations.

| Group | Tools (sketch) |
|---|---|
| **Raw** | `exec_python(code)`, the escape hatch. Always available. |
| **Inspect** | `scene_summary()` (objects, bboxes, vert/face counts, loose parts), `mesh_stats(obj)` (non-manifold, n-gons, quad %) |
| **Select (the hard part)** | `select_faces(obj, normal=±XYZ, region=bbox, tag=…)`, `select_edge_ring(obj, through_edge=…)`, `select_by_id(obj, ids)`, `tag(selection, name)` |
| **Box modeling** | `extrude(sel, offset)`, `inset(sel, t)`, `loop_cut(obj, edge_ring, n)`, `bevel(sel, w, segments)`, `bridge(sel_a, sel_b)`, `subdivide_surface(obj, levels)`, `mirror(obj, axis)`, `solidify`, `shrinkwrap` |
| **Primitives / curves** | `add_primitive(...)`, `curve_from_points(...) → mesh (bevel/taper)` |
| **Control** | `snapshot(note)`, `undo(to=snapshot)`, `finish()` |

Every op returns **handles**: the new face/edge IDs plus a tag. That way `extrude` → `inset` → `extrude` can chain without the model having to guess indices.

**Skills** (switched on/off separately from tools) are short procedure docs injected into context. Examples: "box-model a limb", "organic trunk via curve+taper", "use mirror for bilateral creatures", "check loose parts before finishing".

### 2.3 Feedback renderer (axis 2)
One config object, so every condition is a YAML entry:

```yaml
render_condition:
  views: turntable4        # turntable4 | ortho3 (front/side/top) | turntable4+ortho3 | agent_chosen
  shading: cycles_default  # cycles_default | clay | matcap | flat_contrast
  overlays: []             # [wireframe, face_ids, axes_grid, bbox_dims]
  aovs: []                 # [normal, depth, silhouette]
  layout: contact_sheet    # contact_sheet (one image) | separate
  resolution: 512
  text_feedback: []        # [bbox_dims, loose_parts, mesh_stats]
```

Implementation: copy `core/render.py`'s `_setup_scene` and branch on the condition. The AOVs come from Cycles render passes (normal, Z-depth, object index → silhouette) through the compositor. Matcap/clay is Workbench or a fixed gray Principled material. `face_ids` projects face centers into screen space and draws labels with PIL (set-of-marks style). It pairs with the `select_by_id` tool.

### 2.4 Judge
- A **separate call**, possibly a different model from the creator. It sees the prompt or reference images, the feedback images and the text feedback. It never sees the ground truth.
- Structured output, so its advice is concrete and its scores can be logged:

```json
{
  "done": false,
  "scores": {"prompt_match": 6, "completeness": 5, "proportion": 7, "connectivity": 4, "detail": 3},
  "issues": [
    {"part": "left claw", "problem": "floating, not attached to arm", "severity": "high",
     "suggestion": "extend arm segment or bridge claw base to arm tip"}
  ]
}
```
- The judge can only *critique*. The creator does all the changes. This matches the creator/adjudicator split in the proposal.

### 2.5 Invariant: nothing derived from the ground truth enters the loop

This rule is fixed (added 2026-12-08). Any new tool, feedback signal or render condition must keep it.

- **Allowed inputs.** The creator and the judge may see only:
  - the task text;
  - Blender error messages;
  - renders of the creator's **own** output;
  - facts measured on the creator's **own** output (`part_report`);
  - the judge's critique.
- **Banned from the loop:** GT meshes, GT renders, GT scripts, and anything computed from them (bboxes, Chamfer, image similarity, part stats of the GT).
- **No GT in loop control.** Final-iteration selection, do-no-harm reverts and stopping use only execution status and the judge's verdict, never evaluation metrics.
- **Coarse, part-level facts.** Counts, fractions, bounding box, part locations. Never vertex arrays or dense geometry.

**Checked per run** by `harness/check_no_gt.py` (prompts, images, executed scripts; see its docstring). A loop run is only used if it passes.

**Why.** In 3DHarnessBench's Full-3D setting, agents could measure the target. They dumped GT vertices and ran optimizers (scipy `least_squares`, grid search) against them. That measures fitting, not modeling (see `PAPER_NOTES.md` §4). With no target in the loop, there is nothing to fit.

**The remaining risk is circular evidence.** `floating_parts` is both feedback and a reported metric, so a drop in it mainly shows the feedback was acted on. A floating part can be resolved in several legitimate ways: attach it, sink it into another part, fuse the parts, or delete it. Sinking and fusing can improve Chamfer and image similarity. They don't advance the topology and modeling-practice goal, though, because penetration is itself a part-structure defect. Report both, and don't treat any one mechanism as bad by default. So:
- **Headline claims rest on metrics the loop never sees:** cd_trueyaw, SigLIP-2/DINOv3, `*_centered`.
- **Defect reductions are evidence that the feedback was acted on,** not the result itself.
- **Every loop run gets the fix-mechanism audit** (`harness/gaming_audit.py`; the filename is historical). It labels how floating parts were resolved (attached / sunk / fused / deleted) and reports held-out metric and structure changes per mechanism.

---

## 3. Loop pseudocode

```python
def run_instance(inst, cfg):
    sess    = BlenderSession(mode=cfg.creator.mode)          # script | tools
    creator = Creator(cfg.creator.model, tools=cfg.creator.tools, skills=cfg.creator.skills)
    judge   = Judge(cfg.judge.model) if cfg.judge.enabled else None
    log     = RunLog(inst, cfg)

    creator.start(task=inst.prompt, refs=inst.ref_images)
    for k in range(cfg.max_iters):                            # e.g. 5
        creator.act(sess, max_tool_calls=cfg.tool_calls_per_iter, budget=log.remaining_budget())
        glb = sess.export_glb(f"iter_{k}.glb"); log.snapshot(k, glb, sess.op_trace())

        if sess.empty_or_broken():                            # do-no-harm, like 3DCodeBench
            sess.revert_to_last_good(); creator.tell("Last change broke the scene; reverted."); continue

        fb_imgs, fb_text = render_feedback(sess, cfg.render_condition)
        if judge is None: break                               # single-shot ablation
        verdict = judge.critique(inst.prompt, inst.ref_images, fb_imgs, fb_text)
        log.judge(k, verdict)
        if verdict.done or log.out_of_budget(): break
        creator.tell(verdict.as_feedback(), images=fb_imgs if cfg.creator.sees_renders else None)

    final = choose_final(log, rule=cfg.final_rule)            # "last" | "best_judge_score" — never GT metrics
    sess.export_glb("final.glb"); sess.write_replay_script(f"{inst.name}.py")
    return log
```

Afterwards, score **every** `iter_k.glb` (not just the final one) with 3DCodeBench's Chamfer, SigLIP-2/DINOv3 and Uni3D, plus our topology metrics. That gives a plot of quality against iteration for each condition, which shows whether feedback actually helps or just wanders.

---

## 4. Experiment matrix (all expressed as configs)

> **Naming changed during implementation (2026-12-08).** An earlier version of this table used "B1" for the separate judge. In practice, B1 became *error feedback only*, and the separate-judge loop is **L1**. Every loop condition (L*, R*, T*) includes B1's error-feedback retries on each creator turn. The labels below are canonical; use them in `TODO.md`, run names and the paper. Run IDs and results are in `TODO.md`.

| ID | Creator mode | Tools | Skills | Judge | Render condition | Purpose | Defined in |
|---|---|---|---|---|---|---|---|
| B0 | script | — | — | self (3DCB `visual_feedback`, `vf2`) | default | reproduce existing baseline | `run_benchmark.py --stages single vf2` |
| B1 | script | — | — | none; error feedback only (≤2 retries on crash, `mt2`) | — | effect of error feedback; table stakes for everything below | `run_benchmark.py --stages mt2` |
| L1 | script | — | — | separate VLM, sees renders + measured part facts (`part_report`), ≤3 rounds, do-no-harm revert | default (cycles, turntable4, centered) | effect of a separate judge with measured facts. L1's `iter0` stage ≈ B1 | `harness/loop/configs/L1_default.yaml` |
| L1−facts | script | — | — | as L1, but measured facts withheld from judge **and** creator; same defect guidance in the judge prompt | as L1 | do own-output facts matter, or just the separate judge with renders? | `harness/loop/configs/L1_nofacts.yaml` (`measured_facts: false`) |
| L1+apiref | script | — | upstream Blender 5.0 API reference in the creator prompt | as L1 | as L1 | API-reference ablation (first-attempt exec, retries, cost) | L1 config with `api_reference:` set |
| L1+nomat | script | — | — | as L1 | as L1 | material-isolation ablation (skip or wrap material code; materials are stripped before scoring) | not built |
| R1 | script | — | — | as L1 | clay + ortho + part-id renders | **axis 2**: render conditions | `harness/loop/configs/R1_clay_partids.yaml` |
| R1+legend | script | — | — | as L1, also given the part-id color legend | as R1 | does mapping colors to part ids help the judge? | needs a `run_loop.py` change |
| R2…Rn | script | — | — | as L1 | {matcap, +wireframe, +normal, +depth, ortho3, +text stats, face_ids} | **axis 2**, one factor at a time, then best combination | not run |
| T1 | tools | raw+inspect | — | separate | best-R | tools without modeling ops | not built |
| T2 | tools | +select+box | — | separate | best-R | **axis 1**: tools | not built |
| T3 | script | — | on | separate | best-R | **axis 1**: skills only | not built |
| T4 | tools | all | on | separate | best-R | full system | not built |

**Offline analysis (not a loop condition): `validate_script` recall.** A static check that extracts every `bpy.ops`/`bmesh.ops` call, node type string, socket key and enum literal, and checks each against live Blender 5.0 introspection. It's scored by how many of the known API failures it flags before execution: the 114 replay failures and the L1_212 `iter0` failures. No model calls.

Hold constant: creator model, judge model, `max_iters`, token/$ budget per instance, seed. Report results for **organic vs. manufactured** categories separately.

---

## 5. Logging (per instance, per iteration)
`iter_k.glb`, `iter_k.blend`, feedback images, judge JSON, the creator's tool-call trace, tokens in/out, $ cost, wall-clock time, loose-part count, mesh stats. Use the same schema as 3DCodeBench's ModelLogs parquet where it overlaps, so we can compare against their 81K logged runs.

## 6. Open decisions
1. **Session transport:** our own socket server, the Blender Foundation MCP server ([repo](https://projects.blender.org/lab/blender_mcp): GPL-3, needs Blender ≥5.1, TCP add-on + stdio MCP, headless via `blender --background --command blender_mcp`), or a hybrid. **Leaning hybrid:** our own thin server for experiments, with our tools packaged in its tool-module format so they can also be exposed over MCP for the Claude Code / Codex setting.
2. **Creator harness:** a custom tool-use loop over the API, or Claude Code / Codex driving the MCP. Custom is easier to budget and log. A CLI harness matches 3DCodeBench's `coding_agent` setting.
3. **Does the creator see the renders directly, or only the judge's critique?** This is a small ablation worth running.
4. **Final-selection rule:** `last` vs. `best_judge_score`.
5. **Blender version:** 3DCodeBench needs 5.0, BlenderWorld needs 4.2.10. Use 5.0 and treat BlenderWorld as optional.
