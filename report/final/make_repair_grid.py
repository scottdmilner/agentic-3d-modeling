"""4 x 6 grid of objects built by the topology-repair method (ladder rung 4), rendered with modeled-mesh edges.

    .vision-venv/bin/python report/final/make_repair_grid.py            # writes the wire jobs it still needs
    python3 report/final/render_wire.py                                 # renders them
    .vision-venv/bin/python report/final/make_repair_grid.py            # composes figs/repair_grid.png

Run: runs/20261209T192057Z_B1topofacts_or_ladder60_init, final stage iter2. Picks (deterministic): instances that ran at
iter2 and kept at least one repair revision (loop_results.json topology_rounds[].kept), sorted by name, then 24 evenly
spaced. Each label: object name and bad loop ends per 100 edges, start (iter0) -> final (iter2), from
scores/per_instance_extra.csv. Tiles come from render_wire.py (clay + cage_wireframe, azimuth 315).
"""
import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw

import make_gallery as g

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs" / "20261209T192057Z_B1topofacts_or_ladder60_init"
WIRE = Path(__file__).resolve().parent / "gallery" / "_wire"
OUT = Path(__file__).resolve().parent / "figs"
N, COLS, T, LAB, GAP = 24, 6, 360, 64, 10


def main():
    lr = json.load(open(RUN / "loop_results.json"))
    bt = {}
    for r in csv.DictReader(open(RUN / "scores" / "per_instance_extra.csv")):
        if r["exec_ok"] == "True" and r["loop_bad_term_per100"]:
            bt[(r["stage"], r["instance"])] = float(r["loop_bad_term_per100"])
    cands = sorted(i for i, r in lr.items()
                   if any(t.get("kept") for t in (r.get("topology_rounds") or [])) and ("iter2", i) in bt)
    step = len(cands) / N
    picks = [cands[int(k * step)] for k in range(N)]
    jobs, missing = [], []
    for i in picks:
        out = WIRE / RUN.name / "iter2" / f"{i}.png"
        if not out.exists():
            missing.append({"script": str((RUN / "snapshots" / "iter2" / i / f"{i}.py").relative_to(ROOT)), "out": str(out)})
    if missing:
        (WIRE / "jobs.json").write_text(json.dumps(missing, indent=1))
        print(f"{len(missing)} wire tiles missing -> {WIRE / 'jobs.json'}; run render_wire.py, then rerun")
        return
    rows = (N + COLS - 1) // COLS
    W, H = COLS * T + (COLS - 1) * GAP, rows * (T + LAB) + (rows - 1) * GAP
    fig = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(fig)
    fn, fm = g.font(26, True), g.font(22)
    for k, i in enumerate(picks):
        x, y = (k % COLS) * (T + GAP), (k // COLS) * (T + LAB + GAP)
        fig.paste(Image.open(WIRE / RUN.name / "iter2" / f"{i}.png").convert("RGB").resize((T, T), Image.LANCZOS), (x, y))
        name = i.replace("_seed0", "")
        a, b = bt.get(("iter0", i)), bt[("iter2", i)]
        dp = 1 if a is not None and round(a) == round(b) else 0      # a decimal when rounding would hide the drop
        sub = f"bad loop ends {a:.{dp}f} → {b:.{dp}f}" if a is not None else f"bad loop ends {b:.0f}"
        for txt, f, yy, col in ((name, fn, y + T + 4, (20, 20, 20)), (sub, fm, y + T + 34, (90, 90, 90))):
            while d.textlength(txt, font=f) > T and f.size > 14:
                f = g.font(f.size - 1, f is fn)
            d.text((x + (T - d.textlength(txt, font=f)) / 2, yy), txt, fill=col, font=f)
    fig.save(OUT / "repair_grid.png")
    (OUT / "repair_grid.json").write_text(json.dumps({"run": RUN.name, "stage": "iter2", "n_candidates": len(cands),
                                                      "picks": picks}, indent=1))
    print(fig.size, len(cands), "candidates;", picks)


if __name__ == "__main__":
    main()
