"""Oracle sanity check: treat each ground-truth factory as a 'model output',
run it through 3DCodeBench's own export + render + Chamfer pipeline under the
pinned Blender, and compare against the downloaded references. Chamfer should be ~0.
No API calls. Outputs land in runs/<UTC>_oracle_check/.

    python harness/oracle_check.py ArmChair_seed0 Crab_seed0 ...
"""

import datetime as dt
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BENCH = PROJECT / "external" / "3dcodebench"
sys.path.insert(0, str(BENCH))
from core import runner  # noqa: E402

BLENDER = str(PROJECT / "harness" / "bin" / "blender5")  # pinned 5.0.0 + .blender-venv on PYTHONPATH
DEFAULT = ["ArmChair_seed0", "CoffeeTable_seed0", "SpiralStaircase_seed0", "Bottle_seed0",
           "Crab_seed0", "Fish_seed0", "BrainCoral_seed0", "Mushroom_seed0"]


def main():
    insts = sys.argv[1:] or DEFAULT
    run_dir = PROJECT / "runs" / f"{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}_oracle_check"
    model_dir = run_dir / "outputs" / "oracle"
    for inst in insts:
        d = model_dir / inst
        d.mkdir(parents=True)
        shutil.copy2(BENCH / "benchmark" / "categories" / inst / f"{inst}.py", d / f"{inst}.py")

    def work(inst):
        d = model_dir / inst
        runner._export_glb_for_instance(d, inst, BLENDER, 600)
        runner._render_views_for_instance(d, inst, BLENDER, 64, 512, "CYCLES", 600)
        el = json.loads((d / "glb" / "export_log.json").read_text())
        rl = json.loads((d / "renders" / "render_log.json").read_text())
        return inst, el.get("status"), rl.get("status"), rl.get("n_meshes")

    with ThreadPoolExecutor(4) as ex:
        for inst, es, rs, nm in ex.map(work, insts):
            print(f"{inst:28s} export={es}  render={rs}  meshes={nm}")

    out = run_dir / "chamfer.jsonl"
    cmd = [str(BENCH / ".venv/bin/python"), str(BENCH / "metrics/shape_chamfer.py"),
           "--model", "oracle", "--results-root", str(run_dir / "outputs"),
           "--data-root", str(BENCH / "data")]
    r = subprocess.run(cmd + ["--help"], capture_output=True, text=True)
    if "--out" in r.stdout:
        cmd += ["--out", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=BENCH)
    (run_dir / "chamfer_stdout.log").write_text(r.stdout + "\n" + r.stderr)
    print(r.stdout[-3000:], r.stderr[-2000:])
    print(f"saved to {run_dir}")


if __name__ == "__main__":
    main()
