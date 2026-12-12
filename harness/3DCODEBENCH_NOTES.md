# 3DCodeBench: local setup, patches, and known issues

Upstream: https://github.com/gaoypeng/3dcodebench @ `42c7780` (2026-06-01), cloned to `external/3dcodebench`.
Patches are on local branch `cs329z-patches` (uncommitted). Each run saves the exact diff as `runs/<id>/3dcodebench.diff`.

## Environment
- **Blender 5.0.0** (the version upstream pins), at `~/Applications/Blender 5.0.0.app`, left unmodified.
  Always launch it through `harness/bin/blender5`, which adds `.blender-venv` (uv, Python 3.11.13, from `harness/blender-requirements.txt`) to PYTHONPATH using `--python-use-system-env`.
  Needed because ground-truth factories (e.g. Fish, Lobster) and the system prompt's allowed libraries include **scipy**, which Blender doesn't bundle. Also includes scikit-image (CauliflowerCoral) and shapely (Countertop), which only the ground-truth factories use.
  Caveat: models can import these as well, although the system prompt doesn't list them as allowed.
- Runner venv: `external/3dcodebench/.venv` (uv, Python 3.12), from upstream `requirements.txt` plus **DracoPy** (see below).

## Data
- `benchmark/categories/<Cat>_seed0/`: the 212 eval factories and prompts (HF `YipengGao/3DCode`, `3DCodeBench/`).
- `data/<Cat>_seed0/{glb,images}/`: references taken from HF `3DCodeData/<Cat>_000/` (`_geo.glb` + 4 renders converted WebP→PNG).
  Verified on ArmChair: the eval factory equals `3DCodeData/<Cat>_000_geo.py` apart from comments. Built by `harness/setup_3dcodebench_refs.py`.
- Upstream's layout doesn't agree with itself: the runner reads `benchmark/categories/`, but the metrics and coding-agent scripts read `data/<inst>/`. The README's flags (`--results-dir`, `--reference-dir`, `--max-feedback-rounds`) don't match the code (`--results-root`, `--data-root`, `--max-render-retries`).

## Patches (branch `cs329z-patches`)
| File | Problem | Fix |
|---|---|---|
| `core/visual_critique.py` | Loads prompts from `prompt/`, but the folder is `prompts/` → `visual_feedback` mode can't run | path → `prompts/` |
| `prompts/visual_critique_user_template_{text,image}.txt` | **Missing upstream** | Written by us to fit the format keys and the system prompts' response contract. *Our reconstruction, not the authors' text; state this in the paper.* |
| `core/feedback.py` | Loads `prompt/render_feedback_user_template.txt`, which doesn't exist → multi-turn mode can't run | → `prompts/multi_turn_feedback_template.txt` (keys match) |
| `core/runner.py` (visual_feedback) | **Never re-exports the GLB after refinement** → Chamfer and Uni3D score the *baseline* mesh | When the final code differs from the baseline, archive `glb/` → `glb_history/attempt0/` and re-export |
| `core/runner.py` | Run-level JSONL log always goes to `<repo>/logs/` | `TDCB_LOG_ROOT` env override (the run wrapper sets it per stage) |
| `core/providers.py` | `"haiku" in model` sends `budget_tokens` → 400 on Haiku 5.5; xhigh is clamped for every non-Opus model | Restrict both to the 4.x models that need them (`haiku-4`, `sonnet-4-6`) |
| `configs/claude_*.yaml`, `configs/gpt_*.yaml` | `api_key: ${GEMINI_API_KEY}`: would send a Gemini key to Anthropic or OpenAI if one were exported | Use each provider's own env var |

## Known data issues
- **14 reference GLBs are Draco-compressed**, almost all organic: AgaveMonocot, BoulderPile, BushCoral, ColumnarCactus, Dandelion, Fern, GlobularCactus, KelpMonocot, LargePlantContainer, Lobster, Mushroom, MushroomGrowth, PlantContainer, Tree. Without DracoPy, trimesh replaces their vertices with zeros and prints only a warning, so Chamfer on them is meaningless and the organic-vs-manufactured comparison is skewed. DracoPy is installed in the runner venv; `run_benchmark.py` should refuse to score if it's missing.
- **Full oracle check** (`runs/20261106T131835Z_oracle_check` plus a rerun after adding skimage/shapely): 208/212 ground-truth scripts run, median yaw-min Chamfer 0.0005. **21 categories are unreliable** (the script fails, or Chamfer > 0.02 ≈ p90), so the eval script doesn't reproduce its reference, e.g. Chopsticks 0.39, Nautilus 0.11, Volute 0.09, Pot 0.08, Mushroom 0.022. FanCoral crashes in `scipy.sparse` (probably needs an older scipy) and ElkhornCoral exports a mesh that can't be sampled. **Reliable: 95/108 organic, 96/104 manufactured.** Per-category table, with reasons and groups: `harness/categories.csv` (from `harness/build_category_table.py`). Report headline results on reliable categories, and list the rest.
- Chamfer also varies with point sampling: the same mesh scored 0.167 and 0.175 on two runs. Fix the sampling seed, and don't treat differences of about 0.01 as meaningful.
- Reference images are renders of the *full-material* script, while generated outputs are rendered with whatever materials the model wrote (often none, so they appear white). This is a built-in gap in image-similarity metrics and affects every method equally.
- Upstream Chamfer aligns over 4 yaw angles (not the 24-rotation search in 3DHarnessBench). It samples 8,192 points and normalizes to a unit sphere.

## Reproduction check: replay of the authors' published outputs (no API calls)
`harness/replay_published.py` runs the code from the authors' ModelLogs parquet through our pipeline. Run: `runs/*_replay_gemini-3.5-flash/`.

| Gemini 3.5 Flash, text→3D | Ours (replay) | Paper |
|---|---|---|
| Single-shot executability (212) | **0.462** (98/212) | 0.410 (D.1), 0.448 (Tab. 2), 0.464 (A.1), 0.479 (A.2) |
| Chamfer, yaw-min, executed outputs only | **0.0675** | 0.064–0.072 |

**Our setup reproduces the paper.** Their figures differ between tables, apparently from separate sampling runs, and ours lands inside that range.

Organic vs manufactured (reliable categories only, single-shot): executability 0.46 vs 0.48. Upstream Chamfer 0.040 vs 0.094. **⚠ That gap is an artifact of upstream's wrong rotation axis (next section): with a true turntable yaw it is organic 0.040 vs manufactured 0.023.** Manufactured objects have a front and are often built turned 90°.

**Upstream visual feedback (2 rounds) barely changes shape.** Paired comparison on 68 reliable categories: Chamfer 0.0686 → 0.0685, median change +0.0006; 13 improved, 16 got worse, 39 were essentially unchanged (|Δ| ≤ 0.005). The same holds within organic and within manufactured. The paper only reports SigLIP for this setting (+0.006). This is the B0 result we're trying to beat.

The published visual-feedback run (n=75) looks **incomplete**. 98 of their single-shot outputs execute in our replay, and none of the missing 23 relies on scipy, skimage or shapely. The missing ones are mostly late in the alphabet (their list stops at Toilet). All 75 baselines match the published single-shot code exactly.

## Image and topology metrics on the replay
Vision encoders run on MPS from `.vision-venv` (uv, Python 3.12, torch 2.15, transformers 5.22; lockfile `harness/vision-requirements.lock.txt`):
`PYTORCH_ENABLE_MPS_FALLBACK=1 .vision-venv/bin/python external/3dcodebench/metrics/image_similarity.py --results-root runs/<replay> --model <setting> --encoder siglip2 --device mps`.
DINOv3 is gated on HF: access is granted, and the token is `HF_API_KEY` in `.env`. Export it as `HF_TOKEN` (the name huggingface_hub reads) before running `--encoder dinov3`.

| Gemini 3.5 Flash replay | Ours | Paper |
|---|---|---|
| SigLIP-2 view-paired, conditional (text→3D) | **0.827** (best-assignment 0.834) | 0.820–0.824 (averaged over the text and image tracks) |
| VF SigLIP change, paired n=75 | **+0.0071** (33 better / 22 worse; median 0) | +0.0062 (D.2) |
| **DINOv3** view-paired, conditional (text→3D) | **0.540** (best-assignment 0.560) | 0.563–0.564 averaged over the tracks. §A.6 implies DINOv3 is mainly an image-to-3D metric ("text-to-3D has no rendered reference views"), so this isn't directly comparable. The image track is presumably higher |
| VF DINOv3 change, paired n=75 | +0.0019 (33 better / 22 worse; median 0) | n/a |
| DINOv2 view-paired, conditional | 0.454 (VF 0.466) | n/a. Superseded by DINOv3 |
| SigLIP-2 text↔image, conditional | 0.184 | n/a. The reference renders score **0.185**, so this metric is **saturated** and of little use |

SigLIP on reliable categories: organic 0.841, manufactured 0.812. The ordering matches Chamfer (manufactured is worse). **DINOv3 reverses it: organic 0.515, manufactured 0.557.** So "which group is harder" depends on the metric. Report all three per group rather than picking one.

**Topology** (`harness/topology_metrics.py`) runs each script in Blender the same way the exporter does. It measures the *pre-modifier cage* (what the script modeled) as well as the evaluated mesh. Quad ratio on the evaluated mesh is meaningless: Subdivision Surface makes it about 1.0 no matter what the cage looks like, and GLBs are all triangles anyway.
Ground truth: `runs/20261106T193740Z_topology_gt/_metrics/`. Medians over the 89 reliable categories where both executed (means in brackets):

| | GT (Infinigen) | Gemini 3.5 Flash single-shot |
|---|---|---|
| cage quad ratio | 0.976 [0.78] | 0.975 [0.87] |
| loose parts | **9** [1685] | **24** [320]; organic **80** vs GT 29 |
| mesh objects | 1 [1.1] | 1 [12.9] |
| objects with subsurf | 0 | 42% (organic 100%) |
| geometry-node refs in code | 3 (organic 19) | **0** |

What this means for axis 1:
- **Quad ratio is already saturated.** Both the baseline and GT have cages that are about 98% quads, because primitives are quads. Its tail is informative (the Fish cage is 38% tris), but the median is not, so it can't be a headline metric.
- ~~Part count is the signal (2.7× GT)~~ **Corrected.** That came from pooled medians. Paired per category, the median generated/GT part ratio is 1.0 (only 42 of 89 have more parts than GT), and raw counts are dominated by legitimately repeated pieces (Fern GT has 63,801). This is what led to the part-structure analysis below.
- GT is no clean-topology target either. It is geometry-node output, applied, with open surfaces (organic closed-part fraction 0.21). Topology quality should therefore be judged in absolute terms, not as distance to GT.
- VF hardly changes topology: part counts change in 27 of 68 categories, and the median is unchanged.

### Part structure (stacked primitives): `harness/part_analysis.py`
Runs inside Blender on the evaluated meshes. Parts are connected components pooled across objects, so join and separate objects give the same result. Tolerances are fractions of the scene diagonal. Headline fields: `penetrating_part_frac` (parts in a pair where ≥2% of A's surface samples lie inside closed part B, deeper than 0.002·diag; inside test = 3-direction ray-parity vote), `buried_area_frac`, `floating_parts` / `floating_area_frac` (no other part within 0.01·diag, using edge probes so line contacts count), and `n_islands`. Context fields: `eff_parts` (1/Σp² of area shares), `n_part_types` (verts/faces/10% area-bin signature), `intersecting_part_frac` (BVH triangle overlap, which includes open parts), and `self_intersect_face_frac`. Pairwise work is limited to the 500 largest parts (`truncated` flag). The judge can reuse the per-part list (`per_part_top`: centers, buried fraction, floating) as text feedback.

Validated on `harness/part_tests/`; all 7 behave as intended:

| test | parts | penetrating | floating | islands |
|---|---|---|---|---|
| stacked_chair (cube + 4 cylinder legs + back) | 6 | 1.0 | 0 | 1 |
| joined_stacked_chair (same, `object.join`) | 6 | 1.0 | 0 | 1 |
| modeled_chair (one bmesh, extruded legs and back) | 1 | 0 | 0 | 1 |
| touching_boxes (face to face) | 2 | 0 | 0 | 1 |
| floating (sphere + distant cube) | 2 | 0 | 2 | 2 |
| urchin (sphere + 50 cones) | 51 | 1.0 | 0 | 1 |
| leaves_on_stem (40 planes edge-touching a cylinder) | 41 | 0 | 0 | 1 (eff_parts 10.5, 2 types) |

**Replay vs GT**, paired over 89 reliable categories (`harness/topology_report.py`; report in `runs/20261106T135631Z_replay_gemini-3.5-flash/text_to_3D/_metrics/topology_report.json`):

| median [mean] | GT | Gemini 3.5 Flash | #cats gen > GT / < GT |
|---|---|---|---|
| penetrating_part_frac | 0.027 [0.318] | 0.043 [0.286] | 22 / 30 |
| buried_area_frac | 0.002 [0.037] | 0.002 [0.036] | 21 / 24 |
| floating_parts | 0 [0.82] | 0 [1.54] | **12 / 4** (manufactured **10 / 1**) |
| n_islands | 1 [1.9] | 1 [3.4] | **14 / 6** |
| n_parts | 9 | 21 | 42 / 30 |

- **Overall, the baseline doesn't stack more than GT.** Infinigen's factories also build by interpenetrating parts (GT ArmChair has 50% penetrating parts, GT Fish 100%: fins inserted into the body). "LLMs stack primitives more than the reference" is **not** supported as a population claim.
- The real defect against GT is **disconnection**: floating parts and multiple islands, especially for manufactured objects.
- There are clear per-category outliers: Crab (21 parts, 100% penetrating vs GT's single part), Mattress (177 vs 1), Urchin (483 vs 1), Mussel, WallArt, AgaveMonocot.
- VF vs single (68 paired): penetration unchanged (median Δ 0; 7 better / 13 worse); floating parts and islands go down slightly (7 / 9 better vs 5 / 5 worse).
- For axis 1, judge on *absolute* part structure: a box-modeled result should push penetration and part count toward 0 and 1 without hurting Chamfer or SigLIP, and should fix floating parts. Don't frame it as "closer to GT".

## Live runs: model aliasing and quota (2026-11-06)
- **`gemini-3.5-flash` is now served by `gemini-3.6-flash`.** The response `model_version` says 3.6, and `models.list()` still shows 3.5 (`3.5-flash-05-2026`), but that pinned name returns 404. So 3.5 Flash can't be reached live. The paper comparison rests on the replay of published outputs. Live baselines are labeled **gemini-3.6-flash** (`--model gemini-3.6-flash`, same config and thinking=medium).
  It's unknown whether the 4-category `repro_g35flash_4` run (13:32 UTC) was served by 3.5 or 3.6: logs then recorded only the requested model. Patched: `core/runner.py` + `core/providers.py` now write `served_models` into every `log.json` (Gemini `model_version`, Anthropic/OpenAI `resp.model`).
- Free-tier keys allow **20 requests/day**. Upstream retries 429s silently (up to 60 tries, 300 s backoff), so a quota-limited run *hangs* instead of failing. `runs/*_b0_g35flash_20_ABORTED_free_tier_quota` (9/20 single done) was killed for this reason. Its costs are list prices that were never billed.
- Price: gemini-3.6-flash costs $0.75 / $3.75 / $0.075 cached per 1M through 2026-12-31, then double (`harness/pricing.json`, with source).
- `run_benchmark.py` now snapshots outputs after every stage (`snapshots/<stage>/`), because VF edits code, GLBs and renders in place. `harness/score_run.py <run>` scores every snapshot with the full suite (exec, Chamfer, SigLIP-2, DINOv3, topology and parts, cumulative cost).

## B0 live: Gemini 3.6 Flash, 20 reliable categories, single + vf2
Run `runs/20261107T002525Z_b0_g36flash_20` (categories `harness/b0_20_instances.txt`: seeded sample, 10 organic + 10 manufactured). All 40 call logs report `served_models = gemini-3.6-flash`. Scores are in `scores/` (from `harness/score_run.py`). **Cost $1.40** (single $1.06, vf2 $0.34). 495k tokens, 45% of them thinking.

| | exec | Chamfer | SigLIP-2 | DINOv3 | penetrating | floating | parts (median) |
|---|---|---|---|---|---|---|---|
| single (n=20) | 0.50 (org 0.6 / man 0.4) | 0.035 | 0.821 | 0.559 | 0.29 | 0.2 | 51.5 |
| vf2 | 0.50 | 0.031 | 0.819 | 0.565 | 0.29 | 0.1 | 30.5 |
| 3.5 replay, same 20 | 0.25 | 0.027 | 0.833 | | | | |

- VF on the 10 executed (paired): mean ΔCD −0.004, ΔSigLIP −0.002, ΔDINOv3 +0.006. Medians are all 0. Only 4 of 10 changed geometry: LeafPalmPlant CD 0.072→0.052 (parts 25→3), MushroomGrowth 0.086→0.071, FruitBlackberry 0.005→0.003, PalmTree (SigLIP +0.04). 4 stopped DONE at iteration 1 with no change, and 2 FIXes broke rendering and were reverted (GrassesMonocot, PlateBase). This is the same picture as the 3.5 replay.
- 3.6 vs 3.5 on these 20: executability 0.50 vs 0.25. The sets barely overlap (3 executed under both, 7 only under 3.6, 2 only under 3.5), so with n=20 executability is noisy. Conditional means are over different subsets and aren't comparable.
- Stacking cases: Comforter has 972 parts, 90% penetrating. NatureShelfTrinkets has 2 parts, 100% penetrating. Manufactured outputs that execute are mostly single shells (median 1.5 parts).

## Upstream Chamfer "yaw" rotates about the wrong axis → `cd_trueyaw` column
`metrics/shape_chamfer.py` loads the Y-up GLBs with trimesh and "yaw"-rotates about **Z**. That rolls the object about a horizontal axis (90° = on its side, 180° = upside down) and never tries a turntable yaw. `harness/chamfer_trueyaw.py` keeps everything else identical (loader, 8192 points, unit sphere, squared Chamfer) and rotates about **Y**, with fixed per-instance seeds (mean of 3 draws; upstream's single shared RNG stream makes values depend on instance order). Computed on the same samples, its upstream-axis number reproduces upstream (0.0677 vs 0.0675). `score_run.py` adds `cd_trueyaw` automatically.

| 3.5 replay | upstream axis | true yaw |
|---|---|---|
| single, all executed (n=97) | 0.0677 | **0.0375** |
| reliable organic (43) / manufactured (46) | 0.041 / 0.094 | 0.040 / **0.023** |
| VF paired, reliable (68) | 0.0689 → 0.0684 | 0.0305 → 0.0300 (still null) |

Upstream's best match is upside down for 32/97. Correct shapes facing another way score badly under upstream: Fork 0.584 vs 0.008, Spatula 0.293 vs 0.001, TV 0.329 vs 0.007, CellShelf 0.271 vs 0.007. A few outputs built with the wrong up axis are legitimately helped by the roll (BoulderPile, LeafPalmTree). Report both columns, with upstream's for paper comparability.

## Upstream render framing quirk (affects SigLIP-2 / DINOv3)
`core/render.py` recenters the scene by moving only **root** mesh objects (`o.parent is None`), then aims the camera at the origin. Meshes parented to an Empty never move, so their renders come out **off-center**, sometimes badly (ArmChair is pushed to the left half of the frame). **76/212 published Gemini 3.5 Flash scripts set `.parent`.** These are the *evaluation* renders that image similarity scores, so the metric penalizes a coding style that has nothing to do with geometry. We keep the evaluation renderer fixed for comparability with the paper. But if our method changes how often scripts parent (box-modeling tools might), SigLIP/DINOv3 differences would be **confounded** by framing. Option: also report image metrics with a centered eval render as a secondary column.

**Secondary column: `siglip2_centered` / `dinov3_centered`.** `harness/render_centered.py` re-renders every executed output with the identical rig (512², 64 spp), centered on the true bbox, into `snapshots_centered/<stage>/`. Upstream's `image_similarity.py` scores it unchanged. `score_run.py` adds the columns automatically. Scripts that don't parent come out pixel-identical to upstream (Fish). Replay of Gemini 3.5 Flash:

| | upstream renders | centered | Δ, parented scripts | Δ, others |
|---|---|---|---|---|
| SigLIP-2 single (n=98) | 0.8274 | 0.8294 | +0.0039 (n=36) | +0.0009 |
| DINOv3 single | 0.5397 | 0.5451 | **+0.0115** | +0.0019 |
| SigLIP-2 VF (n=75) | 0.8336 | 0.8343 | +0.0016 (n=30) | 0.0000 |
| DINOv3 VF | 0.5428 | 0.5473 | **+0.0107** | +0.0005 |

The averages move little, but individual parented scripts move a lot: FloorLamp DINOv3 +0.17, Oven +0.08/+0.12, Toilet +0.07. DINOv3 is about 3× more sensitive than SigLIP. Group ordering doesn't change. The VF delta stays ≈0 (SigLIP +0.006, DINOv3 −0.001). B0 (3.6, 20 categories) is essentially unchanged: none of its executed scripts is badly off-center.

**Starting-scene fix.** Upstream scripts start from Blender's *default* scene with objects/meshes/cameras/lights/materials/node groups deleted. The **World and "Collection" remain**, and scripts use `scene.world.use_nodes`. Our server `reset` and `topology_metrics.py` used an empty factory scene (no World), so CellShelf and BoulderPile failed only in our tools. Both now reproduce upstream's `_clear_scene`, and executability agrees everywhere (98/212, 75/75). `exec_python` now runs as `__main__` (48/212 scripts use a main guard and silently did nothing under the old name) and catches `SystemExit`.

## B1 live: error feedback (upstream multi-turn, paper protocol: ≤2 stateless retries), Gemini 3.6 Flash, same 20 categories
Run `runs/20261107T022041Z_b1_errfb_g36flash_20`. **Cost $1.44**, all served by gemini-3.6-flash.

| | B0 single | B1 attempt 0 | B1 final (≤2 retries) |
|---|---|---|---|
| executability | 10/20 | **14/20** | **19/20** (only Bowl still fails, after 3 attempts) |
| $ per executed output | $0.106 | | **$0.076** |

- **Single-shot executability is very noisy at n=20.** B0 and B1 attempt 0 use the same model, prompt and protocol, yet score 10/20 and 14/20 and agree on only 10/20 instances. Don't compare executability between methods on 20 categories without repeated samples.
- Retries rescued 5 (BushCoral, MushroomGrowth, Bed, PlateBase, Rack). An instance that needed retries cost $0.108, against $0.057 for one that worked first time. Overall, $ per executed output *drops*, because failures in B0 were paid for and wasted.
- Final executability 0.95 matches the paper (3.5 Flash 0.479 → 0.946).
- **Retries fix crashes, not geometry.** BushCoral, rescued on retry 2, executes but is **123 parts, 60 floating, 68 islands**. Conditional metrics over B1 (exec 0.95: CD 0.037, SigLIP 0.800, DINOv3 0.527) are averaged over a different, larger subset than B0's, so compare penalized means instead. Penalized SigLIP over the 20 is 0.41 for B0 vs **0.76** for B1, almost entirely from executing more often. On the 9 instances that executed in both (independent samples): CD 0.036 vs 0.027, SigLIP 0.814 vs 0.793, DINOv3 0.544 vs 0.553. That's noise-level, mixed.

## Why scripts fail (`harness/failure_breakdown.py`, on top of upstream `metrics/failure_taxonomy.py`)
Gemini 3.5 Flash replay, 114/212 ERR_EXEC: **api_drift 47%** (upstream B5-API), **api_invented 42%** (nonexistent ops/nodes/attrs/kwargs/enums, which upstream lumps into OTHER), bmesh_state 6%, python_logic 4%. By where it fails: geometry 44%, **material 41%**, other 14%. Materials are stripped before scoring, so ≈22% of all outputs are lost to code that can't affect the score. Gemini 3.6 Flash B0 (10/20 fail): 6 invented, 1 drift, 1 bmesh, 2 logic. Priorities are in `TODO.md`.

## Feedback renderer (axis 2): `harness/blender_server/tools/render.py`
`render_views(out_dir, shading, views, overlays, aovs, resolution, samples, layout, framing)`. Every condition leaves the scene unchanged (smoke-tested).
- `cycles_default` is now a port of upstream's rig: fixed 1200/400/600 W area lights, extent = longest bbox side, gray default material, dark world, transparent film. The old version scaled energy by diag², which caused the overexposure. With `framing="upstream"` it is **pixel-identical** to upstream's renders (ArmChair and Fish, all 4 views: alpha IoU 1.0, mean |ΔRGB| ≤ 0.01). The default `framing="centered"` fixes the quirk above.
- views `turntable4 | ortho3 | turntable4+ortho3`. Shading `cycles_default | clay | matcap | flat_contrast | part_ids`. Overlays `wireframe` (evaluated mesh) and `cage_wireframe` (pre-modifier cage). AOVs `normal` (camera space), `depth` (normalized, near = bright) and `silhouette` (unlit material override, Standard view transform). `layout="contact_sheet"` writes a labeled grid.
- `part_ids` colors each connected part, ranked by area the same way as `part_analysis`, and writes `part_legend.json` with per-part floating / penetration flags. On the ArmChair replay it flags two chair buttons floating off the back cushion.
- Pillow was added to `.blender-venv` (contact sheets). No generated or GT script imports PIL, so executability is unaffected.
- Cost: Workbench conditions take ≈0.1–0.3 s per view at 512²; Cycles 64 spp ≈1 s per view on this machine.

## Running
```
external/3dcodebench/.venv/bin/python harness/run_benchmark.py --name <name> \
    --config external/3dcodebench/configs/claude_sonnet_4_6.yaml --model claude-sonnet-5-5 \
    --instances <...> --stages single vf3
```
Every run writes `runs/<UTC>_<name>/` containing the manifest (versions, git state, redacted config), stdout/stderr, per-stage instance logs, `usage.csv` and `summary.json` (tokens and $). Prices: `harness/pricing.json`.
