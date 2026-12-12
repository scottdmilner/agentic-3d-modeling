"""Tiles for the "How we measure" slide. Run with .vision-venv/bin/python after fixture_dump_blender.py.

  figs/metric_quadflow.png  triangle-fan vs quad-capped cylinder, fan pole marked, metric values from harness/mesh_flow.py
  figs/metric_chamfer.png   2-D schematic of Chamfer distance (illustration, not data; labeled as such)
  figs/metric_floating.png  Bed after error retries (B1 = L1_212 iter0; gallery panel 4: 35 of 116 parts float)
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = Path(__file__).resolve().parent
FIGS = HERE / "figs"
BLUE, ORANGE, TEXT, TEXT2 = "#257de0", "#f47230", "#191919", "#666666"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
                     "font.size": 15, "text.color": TEXT, "figure.facecolor": "white", "savefig.facecolor": "white"})


def quadflow():
    """Two tall cylinders with the same silhouette: triangle-fan caps vs quad-grid caps (fixtures from
    fixture_dump_blender.py; values from harness/mesh_flow.py). Tall shapes side by side fill the square slide tile."""
    fx = json.load(open(FIGS / "fixtures.json"))
    fig = plt.figure(figsize=(5, 5), dpi=300)
    view = np.array([0.55, -1.0, 0.9]); view = view / np.linalg.norm(view)
    for k, (name, title) in enumerate([("tall_cyl_fan", "Triangle fan"), ("tall_cyl_quadcap", "Clean quads")]):
        ax = fig.add_subplot(1, 2, k + 1, projection="3d", computed_zorder=False)
        d = fx[name]
        V = np.array(d["verts"])
        polys = []
        for f in d["faces"]:
            P = V[f]
            n = np.zeros(3)                                   # Newell normal, oriented outward (convex shape)
            for i in range(len(P)):
                a_, b_ = P[i], P[(i + 1) % len(P)]
                n += [(a_[1] - b_[1]) * (a_[2] + b_[2]), (a_[2] - b_[2]) * (a_[0] + b_[0]), (a_[0] - b_[0]) * (a_[1] + b_[1])]
            if np.dot(n, P.mean(0)) < 0:
                n = -n
            if np.dot(n, view) > 0:                            # camera-facing faces only: a clean wireframe
                polys.append(P)
        ax.add_collection3d(Poly3DCollection(polys, facecolor="#f4f4f4", edgecolor="#555555", linewidths=0.6, zorder=1))
        edges = {tuple(sorted((f[i], f[(i + 1) % len(f)]))) for f in d["faces"] for i in range(len(f))}
        val = np.bincount(np.array(list(edges)).ravel(), minlength=len(V))
        poles = [i for i in d["bad_verts"] if val[i] >= 6 and V[i][2] > 0]   # the visible (top) fan centre
        if poles:
            ax.scatter(*(V[poles] + [0, 0, 0.03]).T, s=140, color=ORANGE, edgecolor="white", linewidth=1.5,
                       depthshade=False, zorder=10)
        ax.view_init(elev=32, azim=-60)
        ax.set_box_aspect((1, 1, 1.2))
        ax.set_xlim(-1, 1); ax.set_ylim(-1, 1); ax.set_zlim(-1.2, 1.2)
        ax.set_axis_off()
        ax.set_title(title, fontsize=17, pad=0)
        ax.text2D(0.5, -0.09, f"{d['metrics']['loop_bad_term_per100']:.0f}", transform=ax.transAxes, ha="center",
                  fontsize=30, fontweight="bold", color=TEXT)
    fig.text(0.5, 0.04, "bad loop ends per 100 edges", ha="center", fontsize=15, color=TEXT2)
    fig.subplots_adjust(left=-0.06, right=1.06, top=0.9, bottom=0.17, wspace=-0.12)
    fig.savefig(FIGS / "metric_quadflow.png")
    plt.close(fig)


def chamfer():
    rng = np.random.default_rng(0)
    t = np.linspace(0, 2 * np.pi, 28, endpoint=False)
    ref = np.c_[1.0 * np.cos(t), 0.6 * np.sin(t)]                       # "reference" outline
    s = np.linspace(0, 2 * np.pi, 22, endpoint=False)
    gen = np.c_[0.85 * np.cos(s) + 0.12, 0.72 * np.sin(s)] + rng.normal(0, 0.02, (len(s), 2))   # "ours"
    fig, ax = plt.subplots(figsize=(5, 5), dpi=300)
    for p in gen:
        q = ref[np.argmin(((ref - p) ** 2).sum(1))]
        ax.plot([p[0], q[0]], [p[1], q[1]], color=TEXT2, lw=1.2, zorder=1)
    ax.scatter(*ref.T, s=60, color=BLUE, label="reference", zorder=3, edgecolor="white", linewidth=1)
    ax.scatter(*gen.T, s=60, color=ORANGE, label="our object", zorder=3, edgecolor="white", linewidth=1)
    ax.set_aspect("equal"); ax.set_axis_off()
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.25), ncol=2, fontsize=16)
    # Chamfer = mean nearest-point distance, both directions, at the best turntable rotation
    fig.text(0.5, 0.05, "schematic", ha="center", fontsize=13, color=TEXT2, style="italic")
    fig.subplots_adjust(left=0.03, right=0.97, top=0.8, bottom=0.12)
    fig.savefig(FIGS / "metric_chamfer.png")
    plt.close(fig)


def floating():
    # the same render gallery panel 4 shows (Bed, B1 = L1_212 iter0, centered eval view Image_035): 35/116 parts float
    from PIL import Image
    src = HERE.parents[1] / "runs/20261209T020459Z_L1_g36flash_212/snapshots_centered/iter0/Bed_seed0/renders/Image_035.png"
    im = Image.open(src)
    im.save(FIGS / "metric_floating.png")
    print("floating tile from", src, im.size)


if __name__ == "__main__":
    quadflow()
    chamfer()
    floating()
