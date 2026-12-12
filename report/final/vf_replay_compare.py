"""Indirect harness comparison for the slides: 3DCodeBench's visual self-critique (replay of the authors'
published Gemini 3.5 Flash outputs, 2 rounds) scored with OUR metrics (cd_trueyaw, floating_parts) and the same
paired sign test we use, next to our judge loop's within-arm effect (L1, 2 samples, iter0 -> final).

NOT a matched comparison: different model (3.5 Flash outputs vs 3.6 Flash), different start (their critique starts
from the single attempt, ours after error retries), different instance sets. Local only, no API calls.

    python3 report/final/vf_replay_compare.py   ->   runs/_analysis/vf_replay_compare.json
"""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPLAY = ROOT / "runs" / "20261106T135631Z_replay_gemini-3.5-flash"
STAGES = {"single": "text_to_3D", "vf2": "text_to_3D_visual_feedback_v0"}
reliable = {r["instance"] for r in csv.DictReader(open(ROOT / "harness" / "categories.csv")) if r["reliable"] == "True"}


def sign_p(b, w):
    n, k = b + w, min(b, w)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def load(stage):
    m = REPLAY / STAGES[stage] / "_metrics"
    cd = {r["instance"]: r["cd_trueyaw"] for r in json.load(open(m / "shape_chamfer_trueyaw.json"))["per_instance"]
          if r.get("status") == "OK" and r.get("cd_trueyaw") is not None}
    fl = {r["instance"]: float(r["floating_parts"]) for r in csv.DictReader(open(m / "topology.csv"))
          if r.get("status") == "OK" and r.get("floating_parts") not in ("", None)}
    return {"cd_trueyaw": cd, "floating_parts": fl}


A, B = load("single"), load("vf2")
out = {"source_run": REPLAY.name, "note": __doc__.strip().splitlines()[0], "results": {}}
for subset in ["all", "reliable"]:
    for m in ["cd_trueyaw", "floating_parts"]:
        insts = sorted(set(A[m]) & set(B[m]))
        if subset == "reliable":
            insts = [i for i in insts if i in reliable]
        d = [B[m][i] - A[m][i] for i in insts]
        better, worse = sum(x < 0 for x in d), sum(x > 0 for x in d)
        out["results"][f"{subset}|{m}"] = {
            "n": len(d), "better": better, "worse": worse, "ties": len(d) - better - worse,
            "mean_before": round(sum(A[m][i] for i in insts) / len(insts), 5),
            "mean_after": round(sum(B[m][i] for i in insts) / len(insts), 5),
            "p_sign": round(sign_p(better, worse), 4)}

fa = json.load(open(ROOT / "runs" / "_analysis" / "facts_ablation_s1s2.json"))
w = fa["within_arm_iter0_to_final"]["A"]
out["ours_L1_within_arm"] = {"runs": fa["A"], "stage": "iter0 -> iter3",
                             "cd_trueyaw": {k: w["primary"]["cd_trueyaw"][k] for k in ("n", "B_better", "B_worse", "ties", "mean_delta", "mean_delta_ci95", "p_sign")},
                             "floating_parts": {k: w["secondary"]["floating_parts"][k] for k in ("n", "B_better", "B_worse", "ties", "mean_delta", "mean_delta_ci95", "p_sign")}}
dst = ROOT / "runs" / "_analysis" / "vf_replay_compare.json"
dst.write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
