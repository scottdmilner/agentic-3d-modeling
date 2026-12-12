# References & Links — Agentic 3D Modeling Project

_Last updated: 2026-11-04. Notes marked (unverified) came from partial reads or abstracts only._

## Benchmarks: Blender / code-driven 3D creation

| Benchmark | Links | Object domain | Key metrics | Notes |
|---|---|---|---|---|
| **3DCodeBench** (2026) | [arXiv](https://arxiv.org/html/2606.01057v1) · [alphaXiv](https://www.alphaxiv.org/abs/2606.01057) · [project](https://www.3dcodebench.com/) · [GitHub](https://github.com/gaoypeng/3dcodebench) · [ResearchGate](https://www.researchgate.net/publication/405684301_3DCodeBench_Benchmarking_Agentic_Procedural_3D_Modeling_Via_Code) | 212 Infinigen categories: **organic** (flora, fauna, mollusks, coral), manufactured (furniture, kitchenware), architectural fragments | Executability; SigLIP-2 / DINOv3 4-view similarity; Chamfer; Uni3D; VLM judge; human arena (Bradley–Terry Elo) | GT GLB mesh + reference script + reference views per instance. SigLIP-2 vs. human Elo Pearson r=0.964; DINOv3 Spearman ρ=0.972. Text→3D and image→3D tracks. Category list should be in the repo (not in paper text). |
| **3DHarnessBench** (2026) | [arXiv](https://arxiv.org/html/2609.06535) · [project](https://llada60.github.io/3DHarnessBench) | 100 objects sampled from 3DCodeBench (mostly organic in ablation subset: agave, bird, coral, crustacean, durian, wheat…) | Chamfer (8,192 pts, unit sphere, min over 24 rotations); Uni3D; SigLIP2/DINOv2/DINOv3; Gemini judge (6-criterion GPTEval3D-style rubric) | Varies target access: single view / multi-view / active visual / full 3D. More views and camera-pose cues help; viewport state matters. **Most relevant to Axis 2.** Release promised. |
| **BlenderWorld** (2026) | [arXiv](https://arxiv.org/html/2610.23986v1) · [project](https://blenderworld.github.io) | 223 tasks across 9 categories incl. **characters & animals**, **nature & landscapes**, architecture, products, vehicles, sci-viz | Weighted binary rubric (2,651 criteria) + 8 visual-quality dimensions (1–10), fused score, perfect rate, rollout stats | Recreation / modification / reference-based design. Uses Blender MCP + Claude Code / Codex CLI. **Natural scenes and characters score lowest** → headroom for organic modeling. Release status unclear. |
| **CodeGen-3D** (2026, cited in proposal) | [IEEE Xplore](https://ieeexplore.ieee.org/document/11355469/) · [SJSU PDF](https://scholarworks.sjsu.edu/cgi/viewcontent.cgi?article=7835&context=faculty_rsca) · [SJSU page](https://scholarworks.sjsu.edu/faculty_rsca/6835/) · [ResearchGate](https://www.researchgate.net/publication/399824365_CodeGen-3D_A_Benchmark_for_Evaluating_LLMs_in_Zero-Shot_and_Iterative_3D_Modeling_in_Blender) | 100 diverse Objaverse prompts | Failure rate; multi-view CLIP (avg/max); GPT-4o pairwise preference | Finding: CLIP and judge preferences diverge → use multiple signals. |
| **BlenderGym** (2025) | [project](https://blendergym.github.io/) · [arXiv](https://arxiv.org/html/2504.01786v1) · [Emergent Mind](https://www.emergentmind.com/topics/blendergym) · [Liner review](https://liner.com/review/blendergym-benchmarking-foundational-model-systems-for-graphics-editing) | Scene editing (not creation) | Chamfer; photometric loss; negative CLIP | Origin of many metric conventions. |
| **BenchCAD** (2026, cited in proposal) | [arXiv](https://arxiv.org/abs/2605.10865) | 17.9K **CadQuery** programs, 106 industrial part families (gears, springs, drills) | VQA, code QA, image→code, code editing (metrics not in abstract) | ⚠️ Not Blender, not furniture/buildings. Proposal text needs correcting. |
| **P3D-Bench** (2026) | [arXiv](https://arxiv.org/html/2606.11152v1) | Parametric CAD (OpenSCAD, CadQuery, Three.js) | (not yet read) | CAD-oriented; less relevant to organic. |
| **VoxelCodeBench** (2026) | [arXiv](https://arxiv.org/html/2604.02580v1) | 3D world modeling via code (voxels) | (not yet read) | |

## Repo deep-dives (checked 2026-11-04)

### 3DCodeBench — [GitHub](https://github.com/gaoypeng/3dcodebench) · [HF dataset](https://huggingface.co/datasets/YipengGao/3DCode) · [arena](https://www.3dcodebench.com/arena)
- **License:** code Apache-2.0 per GitHub metadata (README says MIT — check); factory scripts BSD-3 (from [Infinigen](https://github.com/princeton-vl/infinigen)).
- **Data (HF):** `3DCodeBench/` = 212 eval categories (factory.py + 2 prompts each). `3DCodeData/` = 212 × 60 seeds = 12,720 instances, each with full + geometry-only Blender 5.0 scripts, 2 captions, 4 WebP views, textured GLB + **white geometry-only GLB** for shape scoring. `3DCodeBench_ModelLogs/` = 81,605 generated scripts + 2,767 agent transcripts (parquet, with tokens/cost/latency) → free baselines.
- **Tasks:** `text_to_3d`, `image_to_3d`, `multi_turn` (T=3, traceback feedback), `coding_agent` (shell wrappers for Claude Code / Codex / Gemini CLI / agy).
- **Correction:** `core/runner.py` *does* have a `visual_feedback` self-critique mode (`--max-critique-iterations`): the same model critiques its own 4 renders and rewrites the full script. It looks broken as released, though: `core/visual_critique.py` reads `prompt/` (the folder is `prompts/`) and the user-template files are missing. See `loop_design.md`.
- **Metrics (standalone scripts in `metrics/`):** executability, failure taxonomy, Chamfer (10k pts, unit sphere — note: 3DHarnessBench additionally minimizes over 24 rotations), SigLIP-2/DINOv3 image similarity (N orbit views), text–image SigLIP, Uni3D, LLM judge (pairwise/absolute). Requires Blender 5.0; GPU for SigLIP/DINO/Uni3D.
- **Category breakdown (my rough classification of the 212):** plants/fungi 69, fauna 20, coral 14, rocks/natural 5 → **~108 organic**; manufactured objects 82, architectural (stairs, doors, windows, pillars) 13, soft goods/textiles 9.
- Fauna list: Beetle, Bird, Carnivore, Chameleon, Clam, Conch, Crab, Dragonfly, Fish, FlyingBird, Herbivore, Jellyfish, Lobster, Mussel, Nautilus, Scallop, Snake, SpinyLobster, Urchin, Volute.

### BlenderWorld — [GitHub](https://github.com/QwenLM/BlenderWorld) · [HF dataset](https://huggingface.co/datasets/Qwen/BlenderWorld) · [ModelScope](https://modelscope.cn/datasets/Qwen/BlenderWorld) · [site](https://blenderworld.github.io/)
- **License:** MIT (code + dataset). Not gated.
- **Data:** 223 tasks (78 text, 130 image+text, 15 video+text); 59 with spec attachments. Many prompts are in **Chinese**. Tasks are scene-scale production briefs (lighting, materials, rigging, animation, render settings), not isolated objects.
- **Categories:** Architecture & Interiors 72, Art & Animation 30, Products & Manufacturing 28, **Characters & Animals 25** (20 character/creature + 5 animal), **Nature & Landscapes 21**, Rendering & Simulation 17, Vehicles & Machinery 11, Procedural & Game Assets 10, Science & Viz 9. Per-task mapping in `taxonomy.csv` on HF.
- **No ground-truth meshes** — scoring is rubric + VLM only.
- **Evaluation:** `bw evaluate` on a submission ZIP containing `final.blend`. 8 adaptive Cycles views (1024², 64 spp) + Agent-as-Judge scene inspection (Claude Code 2.1.220). Score = 0.5 × weighted binary rubric + 0.5 × 8 dimensions (scene_fidelity, physics, style_color, realism, layout_spatial, proportion_scale, lighting_material, completeness), 1–10 each. Pins Blender 4.2.10, Linux; needs a vision Chat Completions endpoint (paper used GPT-5.6-terra).

## Agent systems / harnesses

| System | Links | Notes |
|---|---|---|
| **LL3M** (2025) | [arXiv](https://arxiv.org/html/2508.08228v1) · [project](https://threedle.github.io/ll3m) | Multi-agent (planner, retrieval/BlenderRAG, coder, critic, verifier). Shows animals/fruit. Uses bmesh, modifiers, geometry nodes. Metric: "code complexity" (# unique complex Blender ops) — a possible proxy for "beyond primitives". No geometric metrics. |
| **BlenderAgent / Vibe Blender** (Di, 2026, cited) | [CMU KiltHub](https://kilthub.cmu.edu/articles/thesis/BlenderAgent_A_Blender-Native_Agent_Framework_for_Iterative_3D_Design/33113474) | Built on Pi harness; mostly primitive blockouts. |
| **Blender MCP** (Blender Foundation, cited) | [blender.org](https://www.blender.org/lab/mcp-server/) | Baseline tool interface. |
| **aDSL** (Wang et al., 2026, cited) | [arXiv](https://arxiv.org/abs/2608.17975) | DSL for scene description/reasoning. Metrics not stated in abstract — need full paper. |
| @TomKrcha locomotive demo (cited) | [X post](https://x.com/tomkrcha/status/2095756085890310311) | Motivation example. |

## General text-to-3D evaluation (judge / human-alignment methods)

| Work | Links | Notes |
|---|---|---|
| **GPTEval3D** (2024) | [arXiv](https://arxiv.org/html/2401.04092v2) · [CVPR poster](https://cvpr.thecvf.com/virtual/2024/poster/31541) · [Emergent Mind](https://www.emergentmind.com/topics/gpteval3d-benchmark) | GPT-4V pairwise judge on 5 criteria (alignment, 3D plausibility, texture…) → Elo. Basis for 3DHarnessBench rubric. |
| **T3Bench** (2023) | [arXiv](https://arxiv.org/abs/2310.02977) · [PDF](https://arxiv.org/pdf/2310.02977) · [site](https://t3bench.com/) · [GitHub](https://github.com/THU-LYJ-Lab/T3Bench) | Prompts at 3 complexity levels; multi-view quality + GPT-4 alignment. |
| **GT23D-Bench** | [arXiv](https://arxiv.org/html/2412.09997v2) | 10 dimensions, Objaverse-based, human-correlated. |
| **3DGen-Bench** (2025) | [arXiv](https://arxiv.org/html/2503.21745v1) | Fine-tuned evaluator on human annotations. |
| Fine-grained text-to-3D quality assessment (2025) | [PDF](https://arxiv.org/pdf/2509.23841) | 12 quality dimensions, 3 annotators/mesh. |

## Mesh topology / quality metrics (for Axis 1 box-modeling claims)

| Work | Links | Notes |
|---|---|---|
| **QuadGPT** (ICLR 2026) | [arXiv](https://arxiv.org/html/2509.21420v1) · [PDF](https://arxiv.org/pdf/2509.21420) · [project](https://hitcslj.github.io/QuadGPT/) · [alphaXiv](https://www.alphaxiv.org/abs/2509.21420) · [notes](https://en.papernotes.org/ICLR2026/3d_vision/quadgpt_native_quadrilateral_mesh_generation_with_autoregressive_models/) · [ResearchGate](https://www.researchgate.net/publication/395944426_QuadGPT_Native_Quadrilateral_Mesh_Generation_with_Autoregressive_Models) | Chamfer, Hausdorff, **Quad Ratio**, fracture counts, quad rings/lines (edge flow); expert user study. |
| **QuadLink** (2026) | [arXiv](https://arxiv.org/html/2605.16813v3) | Argues Quad Ratio saturates; proposes **Edge Flow Ratio**. User study: neatness, artistry, fidelity, topology. |
| **MeshGPT** | [PDF](https://nihalsid.github.io/mesh-gpt/static/MeshGPT.pdf) | Triangle-mesh baseline; FID-based eval. |
| Mesh quality indicator survey (Sorgente et al., 2023) | [Wiley](https://onlinelibrary.wiley.com/doi/10.1111/cgf.14779) | Element-shape indicators; many don't transfer to mixed/quad meshes. |
| Quad-dominant meshing (2026) | [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0045794926000118) | Engineering FEM context; low relevance. |
