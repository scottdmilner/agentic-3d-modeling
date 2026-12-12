#!/usr/bin/env python3
"""Paper figure: primitive modeling vs box modeling, plus the box-modeling operations (illustrative, no run data).

    harness/bin/blender5 -b --factory-startup --python report/final/box_modeling_fig_blender.py   # renders
    .vision-venv/bin/python report/final/make_box_modeling_fig.py                                 # composes

Part counts in panels (a)/(b) come from harness/part_analysis.py run on the two chairs (meta.json).
Each before/after pair (and the two chairs) shares one camera and one crop, so they are at the same scale.
Output: report/final/figs/fig_box_modeling.{pdf,png}
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
from PIL import Image

HERE = Path(__file__).resolve().parent
SRC = HERE / "figs" / "box_modeling"
OUT = HERE / "figs" / "fig_box_modeling"
META = json.loads((SRC / "meta.json").read_text())
RED = "#b0281a"

plt.rcParams.update({"font.family": "serif", "font.size": 8, "pdf.fonttype": 42})


def load_pair(names, pad=10):
    """Crop renders that share a camera to the union of their alpha bboxes (same crop -> same scale)."""
    ims = [Image.open(SRC / f"{n}.png").convert("RGBA") for n in names]
    bbs = [im.getbbox() for im in ims]
    w, h = ims[0].size
    box = (max(0, min(b[0] for b in bbs) - pad), max(0, min(b[1] for b in bbs) - pad),
           min(w, max(b[2] for b in bbs) + pad), min(h, max(b[3] for b in bbs) + pad))
    to_px = lambda xy: (xy[0] * w - box[0], xy[1] * h - box[1])  # noqa: E731
    return [im.crop(box) for im in ims], to_px


def place(rect, im):
    ax = fig.add_axes(rect)
    ax.imshow(im)
    ax.set_axis_off()
    return ax


def part_line(k):
    p = META["parts"][k]
    pl = lambda n, s: f"{n} {s}{'' if n == 1 else 's'}"  # noqa: E731
    return f"{pl(p['n_parts'], 'part')} · {pl(p['n_penetration_pairs'], 'penetrating pair')} · {pl(p['n_islands'], 'island')}"


FW, FH = 5.5, 3.7
fig = plt.figure(figsize=(FW, FH))

# ---- top row: the same chair, two ways
(prim, boxc), to_px = load_pair(["prim_chair", "box_chair"])
TOP_Y, TOP_H = 0.44, 0.49
axa = place([0.04, TOP_Y, 0.44, TOP_H], prim)
axb = place([0.54, TOP_Y, 0.44, TOP_H], boxc)
fig.text(0.26, 0.965, "(a) Primitive modeling", ha="center", fontsize=9, fontweight="bold")
fig.text(0.76, 0.965, "(b) Box modeling", ha="center", fontsize=9, fontweight="bold")
anc = META["anchors"]["prim_chair"]
for key, text, xyt in (("floating", "backrest not\nattached", (0.075, 0.70)),
                       ("penetrating", "legs pierce\nthe seat", (0.075, 0.52))):
    axa.annotate(text, to_px(anc[key]), xytext=xyt, textcoords="figure fraction", fontsize=7, ha="center",
                 va="center", color=RED,
                 arrowprops=dict(arrowstyle="-|>", color=RED, lw=0.7, shrinkA=1, shrinkB=1, mutation_scale=6))
fig.text(0.26, TOP_Y - 0.01, "cubes and cylinders, scaled and placed\n" + part_line("prim_chair"),
         ha="center", va="top", fontsize=7)
fig.text(0.76, TOP_Y - 0.01, "one box → extrude 4 legs → extrude back\n" + part_line("box_chair"),
         ha="center", va="top", fontsize=7)
fig.add_artist(plt.Line2D([0.03, 0.97], [0.315, 0.315], color="#bbb", lw=0.5))

# ---- bottom row: operations, before -> after
ops = [("extrude", "Extrude"), ("inset", "Inset"), ("sweep", "Sweep"), ("union", "Union")]
BOT_Y, BOT_H, CELL = 0.035, 0.175, 0.25
fig.text(0.5, 0.275, "(c) Box-modeling operations, before → after", ha="center", fontsize=9, fontweight="bold")
for i, (k, title) in enumerate(ops):
    (b, a), _ = load_pair([f"op_{k}_before", f"op_{k}_after"])
    x0 = i * CELL
    place([x0 + 0.005, BOT_Y, 0.105, BOT_H], b)
    place([x0 + 0.135, BOT_Y, 0.105, BOT_H], a)
    fig.text(x0 + 0.125, BOT_Y + BOT_H + 0.005, title, ha="center", va="bottom", fontsize=8, style="italic")
    fig.text(x0 + 0.1225, BOT_Y + BOT_H / 2, "→", ha="center", va="center", fontsize=10, color="#444")
fig.text(0.5, 0.0, "orange = faces selected (before) / created (after). Sweep: path + profile radii → tube. "
         "Union: overlapping parts (x-ray) → one closed mesh.", ha="center", va="bottom", fontsize=6.3,
         color="#333")

for ext in ("pdf", "png"):
    fig.savefig(f"{OUT}.{ext}", dpi=300, bbox_inches="tight", pad_inches=0.02)
print("wrote", f"{OUT}.pdf", f"{OUT}.png")
