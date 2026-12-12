"""System diagram: creator / Blender / judge loops and offline evaluation (approved box-drawing draft 2026-12-11).

    .vision-venv/bin/python report/final/make_system_diagram_vertical.py
      -> report/final/figs/system_diagram_vertical.{png,pdf}

Hand-drawn schematic, no run data. Content mirrors harness/loop/run_loop.py and configs/L1_default.yaml.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = Path(__file__).resolve().parent / "figs"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})

INK = "#2b2b2b"
C = {  # fill, edge
    "io":    ("#eef1f5", "#6b7a8f"),
    "llm":   ("#e3ecfa", "#3b6fc4"),
    "env":   ("#e6f4ea", "#2f8a4c"),
    "fb":    ("#fdf1e0", "#c7811d"),
    "eval":  ("#f3e8f7", "#8a4fa6"),
    "opt":   ("#ffffff", "#8a8a8a"),
}
LOOP1, LOOP2 = "#c0392b", "#3b6fc4"

fig, ax = plt.subplots(figsize=(8.6, 10.4))
ax.set_xlim(0, 10)
ax.set_ylim(-1.05, 12.5)
ax.axis("off")


def box(x, y, w, h, title, body, kind, dashed=False):
    fc, ec = C[kind]
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=fc, ec=ec, lw=1.6, ls=(0, (4, 3)) if dashed else "-", zorder=2))
    if body:
        ax.text(x, y + h / 2 - 0.2, title, ha="center", va="top", weight="bold", color=INK, zorder=3)
        ax.text(x, y + h / 2 - 0.5, body, ha="center", va="top", color="#444", fontsize=8.6,
                linespacing=1.35, zorder=3)
    else:
        ax.text(x, y, title, ha="center", va="center", weight="bold", color=INK, zorder=3)
    return dict(x=x, y=y, w=w, h=h, l=x - w / 2, r=x + w / 2, t=y + h / 2, b=y - h / 2)


def arrow(pts, color=INK, lw=1.5, ls="-"):
    """Polyline with an arrowhead on the last segment."""
    for (x0, y0), (x1, y1) in zip(pts[:-2], pts[1:-1]):
        ax.plot([x0, x1], [y0, y1], color=color, lw=lw, ls=ls, solid_capstyle="round", zorder=1)
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=13, color=color,
                                 lw=lw, ls=ls, shrinkA=0, shrinkB=1, zorder=1))


def label(x, y, s, color="#555", ha="center", size=8.4, **kw):
    ax.text(x, y, s, ha=ha, va="center", color=color, fontsize=size, zorder=4,
            bbox=dict(fc="white", ec="none", pad=1.2), **kw)


# --- boxes -----------------------------------------------------------------------------------------
task = box(4.6, 12.05, 4.3, 0.65, "3DCodeBench task (text prompt)", None, "io")
opt = box(1.25, 10.25, 2.1, 1.25, "Axis 1 (optional)", "API reference\nT3 modeling helpers", "opt", dashed=True)
cre = box(4.6, 10.25, 3.0, 1.35, "Creator", "Gemini 3.6 Flash\nwrites a Blender 5.0\nPython script", "llm")
bl = box(4.6, 8.1, 3.0, 1.15, "Blender server", "reset → exec script →\nevaluate meshes", "env")
ren = box(2.55, 5.75, 3.0, 1.35, "Feedback renderer", "axis 2: Cycles / clay,\nturntable / ortho / part ids", "fb")
prt = box(6.65, 5.75, 3.0, 1.35, "Part report", "measured own-output facts:\nfloating parts, islands, bbox", "fb")
jdg = box(4.6, 3.55, 3.0, 1.35, "Judge", "separate VLM call\nJSON {done, scores, issues}", "llm")
fin = box(4.6, 1.8, 3.0, 1.1, "Final script", "+ every stage saved\n(attempt0, iter0 … iterN)", "io")
evl = box(4.6, -0.2, 3.0, 1.45, "Evaluation (offline)", "fixed 3DCodeBench renders\nChamfer, SigLIP-2 / DINOv3,\nexec, parts, topology", "eval")
gt = box(8.4, -0.2, 2.4, 0.95, "Ground truth", "3DCodeBench meshes", "io")

# --- main flow -------------------------------------------------------------------------------------
arrow([(task["x"], task["b"]), (cre["x"], cre["t"])])
arrow([(opt["r"], opt["y"]), (cre["l"], cre["y"])], color="#8a8a8a", ls=(0, (4, 3)))
arrow([(cre["x"], cre["b"]), (bl["x"], bl["t"])])
label(cre["x"], (cre["b"] + bl["t"]) / 2, "script")

ymid = (bl["b"] + ren["t"]) / 2
ax.plot([bl["x"], bl["x"]], [bl["b"], ymid], color=INK, lw=1.5, zorder=1)
ax.plot([ren["x"], prt["x"]], [ymid, ymid], color=INK, lw=1.5, zorder=1)
arrow([(ren["x"], ymid), (ren["x"], ren["t"])])
arrow([(prt["x"], ymid), (prt["x"], prt["t"])])
label(bl["x"], ymid + 0.32, "runs OK  (iter0)", color=INK, size=8.6, weight="bold")

ymid2 = (ren["b"] + jdg["t"]) / 2
ax.plot([ren["x"], ren["x"]], [ren["b"], ymid2], color=INK, lw=1.5, zorder=1)
ax.plot([prt["x"], prt["x"]], [prt["b"], ymid2], color=INK, lw=1.5, zorder=1)
ax.plot([ren["x"], prt["x"]], [ymid2, ymid2], color=INK, lw=1.5, zorder=1)
arrow([(jdg["x"], ymid2), (jdg["x"], jdg["t"])])
label(ren["x"] + 0.1, (ren["b"] + ymid2) / 2, "contact sheet(s)", ha="left", size=8.0)
label(prt["x"] + 0.1, (prt["b"] + ymid2) / 2, "facts", ha="left", size=8.0)

arrow([(jdg["x"], jdg["b"]), (fin["x"], fin["t"])])
label(jdg["x"], (jdg["b"] + fin["t"]) / 2, "done / rounds or budget used up", size=8.0)
arrow([(fin["x"], fin["b"]), (evl["x"], evl["t"])])
arrow([(gt["l"], gt["y"]), (evl["r"], evl["y"])])

# --- loop 1: error feedback ------------------------------------------------------------------------
x1 = 7.0
arrow([(bl["r"], bl["y"]), (x1, bl["y"]), (x1, cre["y"] - 0.3), (cre["r"], cre["y"] - 0.3)], color=LOOP1, lw=1.8)
ax.text(x1 + 0.15, 9.35, "Loop 1: error feedback\ntraceback, ≤2 retries\n(B1)", color=LOOP1,
        fontsize=8.6, va="center", ha="left", weight="bold", linespacing=1.3)

# --- loop 2: judge critique ------------------------------------------------------------------------
x2 = 9.55
arrow([(jdg["r"], jdg["y"]), (x2, jdg["y"]), (x2, cre["y"] + 0.3), (cre["r"], cre["y"] + 0.3)], color=LOOP2, lw=1.8)
ax.text(x2 - 0.12, 2.95, "Loop 2: judge critique\nissues + facts → revise prompt\n≤3 rounds (L1)", color=LOOP2,
        fontsize=8.6, va="center", ha="right", weight="bold", linespacing=1.3)
ax.text(x2 - 0.12, 2.1, "failed revision → keep last\ngood script (do-no-harm)", color=LOOP2,
        fontsize=7.8, va="center", ha="right", style="italic", linespacing=1.3)

OUT.mkdir(parents=True, exist_ok=True)
for ext in ("png", "pdf"):
    fig.savefig(OUT / f"system_diagram_vertical.{ext}", dpi=220, bbox_inches="tight", facecolor="white")
print("wrote", OUT / "system_diagram_vertical.png")
