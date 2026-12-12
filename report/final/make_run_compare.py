#!/usr/bin/env python3
"""Side-by-side render comparison of the ladder-60 objects across the 2026-12-11 runs.

Usage (needs Pillow; .vision-venv has it):
    nice .vision-venv/bin/python report/final/make_run_compare.py

Reads only existing files under runs/ and external/3dcodebench/data/ (never renders, never
writes under runs/). Writes report/final/gallery/run_compare/:
    strips/<instance>_<view>.jpg   one row per object and view, one cell per column below
    strips/<instance>_wire.jpg     same row as wireframes (clay + modeled-mesh edges, az315); GT cell stays shaded
    data.json                      columns, objects, per-cell metrics (cd_trueyaw, loop_bad_term_per100)
The page (run_compare.html next to it) loads data.json and the strips.

Wireframes come from report/final/render_wire.py. This script writes the missing ones to
report/final/gallery/_wire/run_compare_jobs.json (one job per unique script, by sha256, reusing tiles
already rendered for make_gallery.py); render them, then rerun this script:
    python3 report/final/render_wire.py --workers 4 --jobs report/final/gallery/_wire/run_compare_jobs.json

All non-GT columns start from the same iter0 script (L1_212's, via --init-from), so differences
are only the feedback phase. Eval renders are 3DCodeBench's fixed setup; model renders are RGBA
and are composited onto black to match the GT images (which have a black background baked in).
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "report" / "final" / "gallery" / "run_compare"
CELL = 300
WIRE = ROOT / "report" / "final" / "gallery" / "_wire"
VIEWS = ["Image_005", "Image_015", "Image_025", "Image_035"]

L1 = "runs/20261209T020459Z_L1_g36flash_212"
TOPO = "runs/20261211T194453Z_L1nofacts_topo_init_g36flash_ladder60_or"
# (key, title, detail, run dir or None for GT, stage, metrics run, metrics stage)
COLUMNS = [
    ("gt", "Ground truth", "3DCodeBench reference", None, None, None, None),
    ("start", "Shared start", "after error retries (iter0)", L1, "iter0", TOPO, "iter0"),
    ("l1", "Judge + part facts", "L1, 3 rounds, direct API", L1, "iter3", L1, "iter3"),
    ("nofacts", "Judge, no facts", "L1−facts, 3 rounds", "runs/20261211T194453Z_L1nofacts_init_g36flash_212_or", "iter3", None, None),
    ("selfcrit", "3DCodeBench self-critique", "same model critiques itself, 2 rounds", "runs/20261211T194453Z_SC_upstream_init_g36flash_212_or", "iter2", None, None),
    ("judgetopo", "Judge + topology facts", "#7, 3 rounds, no keep rule", TOPO, "iter3", None, None),
    ("repair", "Topology repair", "rung 4, keep only if loop ends drop", "runs/20261209T192057Z_B1topofacts_or_ladder60_init", "iter2", None, None),
]


def read_rows(run: str, fname: str) -> dict[tuple[str, str], dict]:
    p = ROOT / run / "scores" / fname
    if not p.exists():
        return {}
    return {(r["stage"], r["instance"]): r for r in csv.DictReader(open(p))}


def num(r: dict | None, k: str):
    try:
        v = float(r[k])
        return None if v != v else round(v, 4)
    except (TypeError, KeyError, ValueError):
        return None


def main() -> None:
    insts = sorted({p.name for p in (ROOT / TOPO / "snapshots" / "iter0").iterdir() if p.is_dir() and p.name.endswith("_seed0")})
    cats = {r["instance"]: r for r in csv.DictReader(open(ROOT / "harness" / "categories.csv"))}
    for c in COLUMNS[1:]:
        if not (ROOT / c[3]).exists():
            raise SystemExit(f"missing run {c[3]} (pull it from the worker first)")
    metrics = {}
    for key, _, _, run, stage, mrun, mstage in COLUMNS[1:]:
        mrun, mstage = mrun or run, mstage or stage
        metrics[key] = (read_rows(mrun, "per_instance.csv"), read_rows(mrun, "per_instance_extra.csv"), mstage)

    (OUT / "strips").mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    # wireframes: one tile per unique script; any existing tile for the same script is reused
    by_hash: dict[str, list[Path]] = {}
    script_of: dict[tuple[str, str], str] = {}
    for key, _, _, run, stage, _, _ in COLUMNS[1:]:
        for inst in insts:
            d = ROOT / run / "snapshots" / stage / inst
            if not (d / "renders" / "Image_035.png").exists():
                continue
            h = hashlib.sha256((d / f"{inst}.py").read_bytes()).hexdigest()
            script_of[(key, inst)] = h
            by_hash.setdefault(h, []).append((d / f"{inst}.py", WIRE / Path(run).name / stage / f"{inst}.png"))
    wire_tile = {h: next((o for _, o in v if o.exists()), None) for h, v in by_hash.items()}
    jobs = [{"script": str(v[0][0].relative_to(ROOT)), "out": str(v[0][1])} for h, v in by_hash.items() if wire_tile[h] is None]
    (WIRE / "run_compare_jobs.json").write_text(json.dumps(jobs, indent=1))
    if jobs:
        print(f"[todo] {len(jobs)} wireframe tiles missing -> {WIRE / 'run_compare_jobs.json'}; run render_wire.py --jobs, then rerun")

    objs = []
    n_wire_missing = 0
    for inst in insts:
        cells = []
        for key, _, _, run, stage, _, _ in COLUMNS:
            if run is None:
                cells.append({"ran": True})
                continue
            base, extra, mstage = metrics[key]
            r = base.get((mstage, inst))
            ok = (ROOT / run / "snapshots" / stage / inst / "renders" / "Image_035.png").exists()
            cells.append({"ran": ok, "cd": num(r, "cd_trueyaw") if ok else None,
                          "loops": num(extra.get((mstage, inst)), "loop_bad_term_per100") if ok else None,
                          "floating": num(r, "floating_parts") if ok else None})
        for v in VIEWS:
            strip = Image.new("RGB", (CELL * len(COLUMNS), CELL), (0, 0, 0))
            for i, (key, _, _, run, stage, _, _) in enumerate(COLUMNS):
                p = (ROOT / "external/3dcodebench/data" / inst / "images" / f"{v}.png") if run is None \
                    else (ROOT / run / "snapshots" / stage / inst / "renders" / f"{v}.png")
                if p.exists():
                    im = Image.open(p).convert("RGBA").resize((CELL, CELL), Image.LANCZOS)
                    strip.paste(im, (i * CELL, 0), im)
                else:
                    d = ImageDraw.Draw(strip)
                    d.text((i * CELL + CELL / 2, CELL / 2), "did not run", fill=(150, 150, 150), font=font, anchor="mm")
            strip.save(OUT / "strips" / f"{inst}_{v}.jpg", quality=80, optimize=True)
        strip = Image.new("RGB", (CELL * len(COLUMNS), CELL), (0, 0, 0))
        d = ImageDraw.Draw(strip)
        for i, (key, _, _, run, stage, _, _) in enumerate(COLUMNS):
            if run is None:
                p = ROOT / "external/3dcodebench/data" / inst / "images" / "Image_035.png"
            else:
                h = script_of.get((key, inst))
                p = wire_tile.get(h) if h else None
                if h and p is None:
                    n_wire_missing += 1
            if p is not None and p.exists():
                im = Image.open(p).convert("RGBA").resize((CELL, CELL), Image.LANCZOS)
                strip.paste(im, (i * CELL, 0), im)
            else:
                msg = "did not run" if not script_of.get((key, inst)) else "wireframe not rendered"
                d.text((i * CELL + CELL / 2, CELL / 2), msg, fill=(150, 150, 150), font=font, anchor="mm")
        strip.save(OUT / "strips" / f"{inst}_wire.jpg", quality=85, optimize=True)
        c = cats.get(inst, {})
        objs.append({"id": inst, "name": c.get("category", inst.replace("_seed0", "")),
                     "group": c.get("group", ""), "reliable": c.get("reliable") == "True", "cells": cells})
    data = {"columns": [{"key": k, "title": t, "detail": d, "run": r and Path(r).name, "stage": s}
                        for k, t, d, r, s, _, _ in COLUMNS],
            "views": VIEWS, "objects": objs}
    (OUT / "data.json").write_text(json.dumps(data, separators=(",", ":")))
    print(f"wrote {len(objs)} objects x {len(VIEWS)} views + wireframes to {OUT}; {n_wire_missing} wireframe cells missing")


if __name__ == "__main__":
    main()
