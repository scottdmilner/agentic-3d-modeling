# Improving Tools for Agentic 3D Modeling

CS 329Z (Engineering AI Agents) final project. An LLM agent (Gemini 3.6 Flash) writes Blender 5.0 Python
that builds a 3D object from a text prompt. We test how the agent's *environment* changes the result, along two axes:

1. **Tools for building** the model: error-feedback retries, the Blender 5.0 API reference in the prompt,
   and a small box-modeling helper library (`T3`).
2. **Feedback for critique:** a separate judge VLM reviews renders of the agent's own output, with or without
   measured part facts (floating parts, islands, penetration) and different render styles. It decides when to stop.

The benchmark is [3DCodeBench](https://github.com/gaoypeng/3dcodebench), text-to-3D, all 212 categories.
**Nothing derived from the ground truth enters the loop.** `harness/check_no_gt.py` checks this for every run.

The report is in `report/final/`. Experiment design: `loop_design.md`. Benchmark findings and our fixes
(Chamfer yaw axis, eval-render centering, missing upstream prompts): `harness/3DCODEBENCH_NOTES.md`.
Links to run data and other artifacts: `ARTIFACTS.md`.

**Full run outputs** (all runs: prompts, responses, stage scripts, judge verdicts, renders, scores, costs; 16.5 GB):
[`cs329z_runs_no_glb.zip` on Google Drive](https://drive.google.com/file/d/1_ylA4BeJvzOulE_xrkcNEUwTzggTSVc_/view?usp=sharing). Requires a Stanford Google login.
The `.glb` meshes (~50 GB) aren't in the zip; `harness/score_run.py` rebuilds them from the stage scripts.
Unzip into the project root to get `runs/<id>/`, which is needed for `--init-from` and for re-scoring.

**Interactive gallery** of results across conditions: [Shapes across runs](https://claude.ai/artifact/8qVTv2rDwa8Fw749gVYix7?sk=IZRqkOQ_i0X1frVxFtKO9Q).

## Layout

| Path | What |
|---|---|
| `harness/loop/run_loop.py` | The creator/judge loop. Configs: `harness/loop/configs/*.yaml`; prompts: `harness/loop/prompts/` |
| `harness/run_benchmark.py` | Wrapper for upstream 3DCodeBench stages (`single`, `mtN` error retries, `vfN` self-critique) |
| `harness/blender_server/`, `harness/session.py` | Our JSON-RPC Blender server (execute, render, inspect mesh) and its client |
| `harness/loop/helpers/t3_helpers.py` | T3 box-modeling helpers (box, extrude, inset, lathe, sweep, …) |
| `harness/validate_script.py` | Static Blender API checker |
| `harness/score_run.py`, `score_dedup.py`, `score_extra.py` | Scoring: executability, Chamfer (`cd_trueyaw`), SigLIP-2 / DINOv3, part structure, quad-topology metrics, cost |
| `harness/part_analysis.py`, `mesh_flow.py`, `topology_metrics.py` | Part-structure and mesh-flow metrics |
| `harness/analyze_*.py` | Pre-registered paired tests → `runs/_analysis/*.json` |
| `harness/check_no_gt.py`, `gaming_audit.py` | No-ground-truth invariant check; fix-mechanism audit |
| `harness/categories.csv` | 212 instances with `group` (organic / manufactured) and `reliable` (ground truth passed our oracle check) |
| `harness/bin/blender5` | The only supported way to launch Blender (adds `.blender-venv` to its Python path) |
| `patches/3dcodebench.patch` | Our fixes to upstream 3DCodeBench @ `42c7780`, applied by `setup.sh` |
| `runs/<UTC>_<name>/` | One directory per run. This repo keeps each run's `config.yaml`, `summary.json`, `usage.csv`, `scores/` and the generated script at every stage (`snapshots/<stage>/<inst>/<inst>.py`). Full outputs (renders, GLBs, prompts, judge verdicts) are linked from `ARTIFACTS.md` |
| `report/final/` | Report, table and figure scripts (`results_table.py`, `appendix_tables.py`, `make_*.py`) |

## Install

Tested on macOS (Apple Silicon), with Blender 5.0.0, uv 0.11 and Python 3.11 / 3.12 (installed by uv).

1. **Blender 5.0.0**: install the [official build](https://download.blender.org/release/Blender5.0/) to
   `~/Applications/Blender 5.0.0.app`. If it's somewhere else, set `BLENDER5_BIN` to its executable.
   Don't install packages into Blender's bundled Python. `harness/bin/blender5` supplies the extra packages
   (scipy, scikit-image, shapely) from `.blender-venv`.
2. **uv**: see the [installation guide](https://docs.astral.sh/uv/getting-started/installation/).
3. **Setup** (about 15 minutes, ~2 GB, plus ~5 GB of vision weights on first scoring):
   ```sh
   harness/bin/setup.sh
   ```
   This script:
   - clones upstream 3DCodeBench at `42c7780` into `external/3dcodebench` and applies `patches/3dcodebench.patch`;
   - builds three isolated venvs from the lockfiles:

     | venv | Python | Used for |
     |---|---|---|
     | `.blender-venv` | 3.11.13 | Extra packages inside Blender |
     | `.vision-venv` | 3.12.13 | SigLIP-2 / DINOv3 on MPS |
     | `external/3dcodebench/.venv` | 3.12.13 | Runner: `run_loop.py`, `run_benchmark.py` |
   - downloads the 212 benchmark categories and reference meshes/renders from Hugging Face
     (`YipengGao/3DCodeBench`, ~1.5 GB) and builds the reference tree with `harness/setup_3dcodebench_refs.py`.

   `--no-data` skips the download, which is enough for the smoke test.

The harness calls a bare `python3` for scoring and helper scripts. It must be Python ≥ 3.10; the stdlib is enough.

## API keys

```sh
cp .env.example .env    # then fill in the keys
```

| Key | Needed for |
|---|---|
| `GEMINI_API_KEY` | Creator and judge through the Gemini API (`L1_default.yaml`, `B1_*.yaml`, …) |
| `OPENROUTER_API_KEY` | The same model through OpenRouter (`*_or.yaml` configs) |
| `HF_API_KEY` | Downloading SigLIP-2 / DINOv3 weights for scoring (passed to the scorer as `HF_TOKEN`) |

`.env` is read by the run scripts, is git-ignored and is never copied into run directories (only the key *names* are recorded).
Model prices are in `harness/pricing.json`. Every run writes token counts and USD cost to `usage.csv` and `summary.json`.

## Quick start

1. **Check Blender and the server.** This needs no keys and no data, and takes about 30 s:
   ```sh
   python3 harness/smoke_test.py runs/smoke
   ```
   It builds a two-part test object, renders it and checks the part analysis. It should end with `ALL PASSED`.

2. **Run our loop on two categories.** This needs `GEMINI_API_KEY` and costs about $0.25:
   ```sh
   external/3dcodebench/.venv/bin/python harness/loop/run_loop.py \
       --config harness/loop/configs/L1_default.yaml --name L1_quickstart \
       --instances Bowl_seed0 ArmChair_seed0 --workers 2
   ```
   The output goes to `runs/<UTC>_L1_quickstart/`. For each instance, `loop/<inst>/` holds every creator
   prompt and script, each judge verdict (JSON) and the feedback renders. `snapshots/<stage>/` holds the
   script at each stage:
   - `attempt0` is the first attempt;
   - `iter0` is the first script that runs, after up to two error retries;
   - `iterN` is the script after judge round N.

3. **Score it.** This is local, with no API calls (the first run downloads ~5 GB of SigLIP-2 / DINOv3 weights):
   ```sh
   python3 harness/score_dedup.py runs/<UTC>_L1_quickstart      # exec, Chamfer, SigLIP-2/DINOv3, parts, cost
   python3 harness/score_extra.py runs/<UTC>_L1_quickstart      # quad-topology / F-score metrics
   python3 harness/check_no_gt.py runs/<UTC>_L1_quickstart      # must print PASS
   ```
   Per-stage results are in `scores/per_instance.csv`, `scores/per_instance_extra.csv` and `scores/summary.json`.

Other conditions use the same command with a different config. See `loop_design.md` §4 for the full matrix.

| Condition | Config |
|---|---|
| B1: error retries only | `B1_plain_or.yaml`, or `run_benchmark.py --stages mt2` |
| L1: judge + part facts | `L1_default.yaml` |
| L1−facts: judge without facts | `L1_nofacts.yaml` |
| R1: clay + part-id renders | `R1_clay_partids.yaml` / `R1_nofacts.yaml` |
| B1+apiref: API reference in prompt | `B1_apiref.yaml` |
| B1+T3: modeling helpers | `B1_T3.yaml` |
| SC: upstream-style self-critique | `SC_upstream_or.yaml` |

The ablations start from the same first running script as L1. To do this, pass
`--init-from runs/20261209T020459Z_L1_g36flash_212` (this needs that run's full outputs from the Drive zip above).

## Reproducing the paper's numbers

**From the included scores (seconds, no API, no Blender).** This repo includes the scores, costs and scripts
for every run, plus `runs/_analysis/*.json`, so the tables can be rebuilt directly:

```sh
python3 report/final/results_table.py     # → report/final/tables/main_results.{md,tex,json}
python3 report/final/appendix_tables.py   # → report/final/tables/appendix_paired_tests.{md,tex}
```

Every row of `main_results.md` lists the run ID and stage it comes from.

**Re-running a paired test** recomputes it from the per-instance scores. For example, the facts ablation
(L1 vs L1−facts, two samples per arm):
```sh
python3 harness/analyze_ablation.py --stage iter3 \
    --a runs/20261209T020459Z_L1_g36flash_212 runs/20261209T080027Z_L1_init_g36flash_212_s2 \
    --b runs/20261209T055554Z_L1nofacts_init_g36flash_212 runs/20261209T080027Z_L1nofacts_init_g36flash_212_s2 \
    --out /tmp/facts_ablation.json
```
Each `harness/analyze_*.py` docstring gives its arguments and the pre-registered plan, with its timestamp.

**From scratch**, with new model calls and new scoring, run each condition on all 212 instances. Pass the
instance list from `harness/categories.csv` and use the configs above, then score each run as in the quick
start. Costs at 212 instances are roughly $15–30 per condition with Gemini 3.6 Flash; see each run's
`summary.json` for the exact figure. Results differ between samples, so compare with the 2-sample conditions
in the paper. When running several Blender workers in parallel, set `BLENDER5_THREADS` (≈ cores ÷ workers).
This doesn't change the output, only the speed.

Notes on the metrics:
- `cd_trueyaw` is the headline Chamfer distance. Upstream's `cd_yawmin` rotates about the wrong axis for
  Y-up GLBs, so we report it only next to `cd_trueyaw` for comparability.
- `*_centered` image metrics use re-centered evaluation renders. Upstream's renders leave parented meshes off-center.
- We report organic and manufactured categories separately, and the 191 reliable categories next to all 212.

## Tests

```sh
python3 harness/smoke_test.py runs/smoke                                # Blender server end-to-end
harness/bin/blender5 -b --factory-startup --python harness/tests/flow_fixtures.py    # mesh-flow fixtures (20/20)
harness/bin/blender5 -b --factory-startup --python harness/tests/t3_helpers_test.py  # T3 helpers (23/23)
python3 harness/tests/validate_script_test.py                           # static API checker
```

## AI use

This codebase was written largely with Claude Code (Anthropic), under the author's direction and review. The
report's prose is human-written. See the AI-use statement in the report.

## Acknowledgements

The benchmark, evaluation scripts and ground-truth data are from 3DCodeBench (Gao et al.;
[code](https://github.com/gaoypeng/3dcodebench), [data](https://huggingface.co/datasets/YipengGao/3DCodeBench)),
which builds on Infinigen. Our changes to upstream are all in `patches/3dcodebench.patch` and documented in
`harness/3DCODEBENCH_NOTES.md`.
