"""System diagram, horizontal layout for the paper (full text width). Vertical version for slides:
make_system_diagram_vertical.py.

    .vision-venv/bin/python report/final/make_system_diagram.py
      -> report/final/figs/system_diagram.{png,pdf}

Drawn at print size (coordinates in inches, 7 pt text), so it can be included at \\textwidth without
shrinking the fonts much. Hand-drawn schematic, no run data; content mirrors harness/loop/run_loop.py
and configs/L1_default.yaml.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = Path(__file__).resolve().parent / "figs"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7, "pdf.fonttype": 42})

INK = "#2b2b2b"
C = {  # fill, edge
    "io":   ("#eef1f5", "#6b7a8f"),
    "llm":  ("#e3ecfa", "#3b6fc4"),
    "env":  ("#e6f4ea", "#2f8a4c"),
    "fb":   ("#fdf1e0", "#c7811d"),
    "eval": ("#f3e8f7", "#8a4fa6"),
    "opt":  ("#ffffff", "#8a8a8a"),
}
LOOP1, LOOP2 = "#c0392b", "#3b6fc4"
W, H = 7.4, 2.55
LW = 0.9

fig = plt.figure(figsize=(W, H))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis("off")


def box(x, y, w, h, title, body, kind, dashed=False):
    fc, ec = C[kind]
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.0,rounding_size=0.05",
                                fc=fc, ec=ec, lw=LW, ls=(0, (3, 2)) if dashed else "-", zorder=2))
    n = body.count("\n") + 1 if body else 0
    top = y + (n * 0.115 + 0.13) / 2          # center the title + body block vertically
    ax.text(x, top, title, ha="center", va="top", weight="bold", color=INK, fontsize=7.4, zorder=3)
    if body:
        ax.text(x, top - 0.15, body, ha="center", va="top", color="#444", fontsize=6.4,
                linespacing=1.2, zorder=3)
    return dict(x=x, y=y, l=x - w / 2, r=x + w / 2, t=y + h / 2, b=y - h / 2)


def line(pts, color=INK, lw=LW, ls="-", head=True):
    for (x0, y0), (x1, y1) in zip(pts[:-2] if head else pts[:-1], pts[1:-1] if head else pts[1:]):
        ax.plot([x0, x1], [y0, y1], color=color, lw=lw, ls=ls, solid_capstyle="projecting", zorder=1)
    if head:
        ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=7, color=color,
                                     lw=lw, ls=ls, shrinkA=0, shrinkB=0.5, zorder=1))


def label(x, y, s, color="#555", ha="center", va="center", size=6.2, **kw):
    ax.text(x, y, s, ha=ha, va=va, color=color, fontsize=size, zorder=4, linespacing=1.2,
            bbox=dict(fc="white", ec="none", pad=0.6), **kw)


Y = 1.3  # main row
task = box(0.48, 1.78, 0.86, 0.5, "Task", "3DCodeBench\ntext prompt", "io")
opt = box(0.48, 0.78, 0.86, 0.56, "Axis 1 (opt.)", "API reference\nT3 helpers", "opt", dashed=True)
cre = box(1.62, Y, 0.96, 0.74, "Creator", "Gemini 3.6 Flash\nwrites Blender 5.0\nPython script", "llm")
bl = box(2.88, Y, 0.96, 0.74, "Blender server", "reset → exec →\nevaluate meshes", "env")
ren = box(4.2, 1.83, 1.14, 0.58, "Feedback renderer", "axis 2: shading,\nviews, part ids", "fb")
prt = box(4.2, 0.77, 1.14, 0.58, "Part report", "own-output facts:\nfloating parts,\nislands, bbox", "fb")
jdg = box(5.48, Y, 0.92, 0.74, "Judge", "separate VLM call\n{done, scores,\nissues}", "llm")
evl = box(6.86, Y, 1.04, 0.74, "Evaluation", "offline, fixed renders:\nChamfer, SigLIP-2,\nDINOv3, exec, parts", "eval")
gt = box(6.86, 0.34, 1.04, 0.5, "Ground truth", "3DCodeBench\nmeshes", "io")

# inputs
line([(task["r"], task["y"]), (task["r"] + 0.09, task["y"]), (task["r"] + 0.09, Y + 0.18), (cre["l"], Y + 0.18)])
line([(opt["r"], opt["y"]), (opt["r"] + 0.09, opt["y"]), (opt["r"] + 0.09, Y - 0.18), (cre["l"], Y - 0.18)],
     color="#8a8a8a", ls=(0, (3, 2)))

# creator -> blender
line([(cre["r"], Y), (bl["l"], Y)])
label((cre["r"] + bl["l"]) / 2, Y + 0.09, "script", va="bottom")

# blender -> fork -> renderer / part report
xf = bl["r"] + 0.12
line([(bl["r"], Y), (xf, Y)], head=False)
line([(xf, prt["y"]), (xf, ren["y"])], head=False)
line([(xf, ren["y"]), (ren["l"], ren["y"])])
line([(xf, prt["y"]), (prt["l"], prt["y"])])
label(xf + 0.06, Y, "runs OK\n(iter0)", ha="left", color=INK, weight="bold", size=6.2)

# renderer / part report -> judge
xj = ren["r"] + 0.12
line([(ren["r"], ren["y"]), (xj, ren["y"])], head=False)
line([(prt["r"], prt["y"]), (xj, prt["y"])], head=False)
line([(xj, prt["y"]), (xj, ren["y"])], head=False)
line([(xj, Y), (jdg["l"], Y)])
label(ren["r"] + 0.02, ren["y"] + 0.1, "renders", ha="left", size=5.8)
label(prt["r"] + 0.02, prt["y"] - 0.1, "facts", ha="left", size=5.8)

# judge -> evaluation, GT -> evaluation
line([(jdg["r"], Y), (evl["l"], Y)])
label((jdg["r"] + evl["l"]) / 2, Y + 0.08, "final\nscript", va="bottom", size=5.8)
label((jdg["r"] + evl["l"]) / 2, Y - 0.08, "+ every\nstage", va="top", size=5.8)
line([(gt["x"], gt["t"]), (evl["x"], evl["b"])])

# loop 1: error feedback (below)
y1 = 0.56
line([(bl["x"], bl["b"]), (bl["x"], y1), (cre["x"], y1), (cre["x"], cre["b"])], color=LOOP1, lw=1.2)
label((cre["x"] + bl["x"]) / 2, y1 - 0.05, va="top", s="Loop 1: error feedback\ntraceback, ≤2 retries (B1)", color=LOOP1,
      weight="bold", size=6.2)

# loop 2: judge critique (above)
y2 = 2.3
line([(jdg["x"], jdg["t"]), (jdg["x"], y2), (cre["x"], y2), (cre["x"], cre["t"])], color=LOOP2, lw=1.2)
label((cre["x"] + jdg["x"]) / 2, y2 + 0.04, va="bottom", s="Loop 2: judge critique  ·  issues + facts → revise prompt  ·  ≤3 rounds (L1)",
      color=LOOP2, weight="bold", size=6.2)
label(jdg["x"] + 0.06, (jdg["t"] + y2) / 2, "failed revision →\nkeep last good (do-no-harm)", ha="left", color=LOOP2,
      style="italic", size=5.6)

OUT.mkdir(parents=True, exist_ok=True)
for ext in ("png", "pdf"):
    fig.savefig(OUT / f"system_diagram.{ext}", dpi=300, facecolor="white")
print("wrote", OUT / "system_diagram.png")
