# Artifacts

Links to the evidence behind the report. Every number in the report traces to a run ID listed here.

| Artifact | Link | Contents |
|---|---|---|
| Code (this repo) | https://github.com/scottdmilner/agentic-3d-modeling | Harness, loop, scoring, analysis, report scripts; per-run `summary.json` + `scores/` |
| Presentation slides | https://docs.google.com/presentation/d/1ZVJEuQyceO5aRR9pZZKWjeSGw6LdllTAnFVmg70hqYo/view | Final demo deck (Google Slides) |
| Full run outputs | [`cs329z_runs_no_glb.zip`](https://drive.google.com/file/d/1_ylA4BeJvzOulE_xrkcNEUwTzggTSVc_/view?usp=sharing) (Google Drive, Stanford login, 16.5 GB) | Every `runs/<id>/`: creator prompts and responses, scripts per stage, judge verdicts, feedback renders, eval renders, scores, `usage.csv`. Leaves out the `.glb` meshes (~50 GB), which `harness/score_run.py` rebuilds from the stage scripts |
| Interactive gallery: "Shapes across runs" | https://claude.ai/artifact/8qVTv2rDwa8Fw749gVYix7?sk=IZRqkOQ_i0X1frVxFtKO9Q | The 60 topology-ladder objects side by side: ground truth, then one column per condition, all starting from the same first running script. Filter by group, switch view angle, shaded or wireframe renders, with Chamfer, bad loop ends and floating parts under each cell |
| Static gallery | `report/final/gallery/` (in this repo) | Side-by-side panels used in the report and slides |

## Runs in the main results table

See `report/final/tables/main_results.md` for which stage of each run is used.

| Condition | Run ID(s) |
|---|---|
| B0, B1, L1 (sample 1) | `20261209T020459Z_L1_g36flash_212` |
| L1 (sample 2) | `20261209T080027Z_L1_init_g36flash_212_s2` |
| L1−facts | `20261209T055554Z_L1nofacts_init_g36flash_212`, `20261209T080027Z_L1nofacts_init_g36flash_212_s2` |
| R1−facts | `20261209T094136Z_R1nofacts_init_g36flash_212_s1`, `20261209T094136Z_R1nofacts_init_g36flash_212_s2` |
| B0+apiref, B1+apiref | `20261209T140746Z_B1apiref_g36flash_212` |
| B0+T3, B1+T3 | `20261209T163105Z_B1T3_g36flash_212` |
| SC (upstream-style self-critique) | `20261211T194453Z_SC_upstream_init_g36flash_212_or` |

Runs whose name ends in `_ABORTED_<reason>` stopped early. They are kept for the record and not used in any result.
