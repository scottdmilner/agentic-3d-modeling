"""Figures for the midway report, built only from saved run artifacts.
    .vision-venv/bin/python report/midway/make_figs.py
"""
import csv
import json
import statistics as st
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

P = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figs"
OUT.mkdir(exist_ok=True)
REPLAY = P / "runs/20261106T135631Z_replay_gemini-3.5-flash"
SCR = Path("/private/tmp/claude-501/-Users-milner-Documents-VSCode-CS329Z-project/"
           "d038a12a-6656-4b49-aa1b-f5c748e6fe87/scratchpad")
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"   # validated categorical slots 1-3
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

plt.rcParams.update({"font.size": 8, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
cats = {r["instance"]: r for r in csv.DictReader(open(P / "harness/categories.csv"))}


def chamfer_alignment():
    rows = [r for r in json.load(open(REPLAY / "text_to_3D/_metrics/shape_chamfer_trueyaw.json"))["per_instance"]
            if r["status"] == "OK" and cats[r["instance"]]["reliable"] == "True"]
    groups = [("Organic", [r for r in rows if cats[r["instance"]]["group"] == "organic"]),
              ("Manufactured", [r for r in rows if cats[r["instance"]]["group"] == "manufactured"]),
              ("All reliable", rows)]
    series = [("Original \"yaw\" (rolls about Z)", "cd_upstream_axis", BLUE),
              ("True turntable yaw (Y)", "cd_trueyaw", ORANGE),
              ("Best of 24 rotations", "cd_rot24", AQUA)]
    fig, ax = plt.subplots(figsize=(3.4, 2.0), dpi=300)
    w = 0.26
    for k, (lab, key, col) in enumerate(series):
        xs = [g + (k - 1) * (w + 0.02) for g in range(len(groups))]
        vals = [st.mean(r[key] for r in rs) for _, rs in groups]
        bars = ax.bar(xs, vals, w, color=col, label=lab, edgecolor="white", linewidth=0.6)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.0015, f"{v:.3f}", ha="center", va="bottom",
                    fontsize=5.5, color=INK)
    ax.set_xticks(range(len(groups)), [f"{g}\n(n={len(rs)})" for g, rs in groups])
    ax.set_ylabel("Mean Chamfer (lower = better)")
    ax.yaxis.grid(True, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=6, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=1)
    ax.set_ylim(0, 0.105)
    fig.tight_layout()
    fig.savefig(OUT / "chamfer_alignment.pdf"); fig.savefig(SCR / "prev_chamfer.png")
    plt.close(fig)


def failures():
    d = json.load(open(REPLAY / "text_to_3D/_metrics/failure_breakdown.json"))["summary"]
    kind_lab = {"api_drift": "API drift (4.x API\nremoved in 5.0)", "api_invented": "Invented API",
                "bmesh_state": "bmesh state", "python_logic": "Python / logic", "context": "Op context"}
    dom_lab = {"geometry": "Geometry code", "material": "Material / shader code", "other": "Other",
               "scene": "Scene / camera"}
    fig, axs = plt.subplots(1, 2, figsize=(6.8, 1.6), dpi=300)
    for ax, (title, dd, labs) in zip(axs, [("Error kind (114 failed scripts)", d["kind"], kind_lab),
                                           ("Where the script failed", d["domain"], dom_lab)]):
        items = sorted(dd.items(), key=lambda kv: kv[1])
        n = sum(dd.values())
        ax.barh([labs.get(k, k) for k, _ in items], [v for _, v in items], color=BLUE, height=0.6)
        for i, (_, v) in enumerate(items):
            ax.text(v + 1, i, f"{v} ({v / n:.0%})", va="center", fontsize=6.5, color=INK)
        ax.set_title(title, fontsize=7.5, color=INK, loc="left")
        ax.set_xlim(0, max(dd.values()) * 1.35)
        ax.xaxis.grid(True, color=GRID, linewidth=0.5)
        ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(OUT / "failures.pdf"); fig.savefig(SCR / "prev_failures.png")
    plt.close(fig)


def autocrop(im, pad=0.08, tol=18):
    """Crop to the object: pixels differing from the corner (background) color, padded, kept square."""
    import numpy as np
    a = np.asarray(im).astype(int)
    bg = a[2, 2]
    mask = np.abs(a - bg).sum(-1) > tol
    if not mask.any():
        return im
    ys, xs = np.where(mask)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    side = int(max(x1 - x0, y1 - y0) * (1 + 2 * pad)) + 2
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    box = (cx - side // 2, cy - side // 2, cx - side // 2 + side, cy - side // 2 + side)
    out = Image.new("RGB", (side, side), tuple(int(c) for c in bg))
    out.paste(im.crop((max(box[0], 0), max(box[1], 0), min(box[2], im.width), min(box[3], im.height))),
              (max(-box[0], 0), max(-box[1], 0)))
    return out


def failures_kind():
    """Single-panel version (error kind) sized to sit beside the Chamfer chart."""
    d = json.load(open(REPLAY / "text_to_3D/_metrics/failure_breakdown.json"))["summary"]["kind"]
    lab = {"api_drift": "API drift\n(removed in 5.0)", "api_invented": "Invented API", "bmesh_state": "bmesh state",
           "python_logic": "Python / logic", "context": "Op context"}
    items = sorted(d.items(), key=lambda kv: kv[1])
    n = sum(d.values())
    fig, ax = plt.subplots(figsize=(3.4, 2.0), dpi=300)
    ax.barh([lab.get(k, k) for k, _ in items], [v for _, v in items], color=BLUE, height=0.6)
    for i, (_, v) in enumerate(items):
        ax.text(v + 1, i, f"{v} ({v / n:.0%})", va="center", fontsize=7, color=INK)
    ax.set_xlabel(f"Failed scripts (of {n})")
    ax.set_xlim(0, max(d.values()) * 1.4)
    ax.xaxis.grid(True, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(OUT / "failures_kind.pdf")
    fig.savefig(SCR / "prev_failures_kind.png")
    plt.close(fig)


def tile(paths_labels, out, cols, size=360, label_h=26, no_crop=(), font_size=17):
    font = ImageFont.load_default(size=font_size)
    rows = (len(paths_labels) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * size, rows * (size + label_h)), "white")
    d = ImageDraw.Draw(sheet)
    for i, (p, lab) in enumerate(paths_labels):
        im = Image.open(p)
        if im.mode == "RGBA":   # transparent film -> neutral gray, like the upstream eval look
            bg = Image.new("RGBA", im.size, (128, 128, 128, 255))
            im = Image.alpha_composite(bg, im)
        im = im.convert("RGB")
        im = (im if i in no_crop else autocrop(im)).resize((size, size))
        x, y = (i % cols) * size, (i // cols) * (size + label_h)
        sheet.paste(im, (x, y + label_h))
        d.text((x + 6, y + 4), lab, fill=(20, 20, 20), font=font)
    sheet.save(out, quality=92)


def renders():
    a = SCR / "rcheck/ArmChair_seed0"
    tile([(REPLAY / "text_to_3D/ArmChair_seed0/renders/Image_005.png", "(a) benchmark eval render"),
          (a / "cycles_default_az045.png", "(b) same rig, centered"),
          (a / "clay+wireframe_az045.png", "(c) clay + wireframe"),
          (a / "clay+cage_wireframe_front.png", "(d) cage wireframe, ortho"),
          (a / "part_ids_az045.png", "(e) part ids"),
          (a / "aov_normal_front.png", "(f) normals, ortho"),
          (a / "aov_depth_front.png", "(g) depth, ortho"),
          (a / "matcap_side.png", "(h) matcap, ortho side")],
         OUT / "renders.jpg", cols=4, no_crop=(0, 1), label_h=36, font_size=26)   # (a)/(b) show framing: keep the full frame


def loop_example():
    r = P / "runs/20261107T024215Z_L1_smoke2/loop/LeafPalmPlant_seed0"

    def first(k):
        return sorted((r / f"feedback_iter{k}").rglob("cycles_default_az*.png"))
    b, a_ = first(1), first(2)
    tile([(b[0], "iter 0"), (a_[0], "iter 1, after one judge round")], OUT / "loop_example.jpg", cols=2)


def blackberry():
    """L1 FruitBlackberry: reference vs round 0 vs round 1, same clay rig (compare report renders)."""
    c = P / "runs/20261107T035136Z_L1_g36flash_20/compare/FruitBlackberry_seed0"
    # Heatmaps are not used: compare_report normalises each to its own max, so rounds aren't comparable.
    tile([(c / "ref/clay_az045.png", "(a) reference"),
          (c / "iter0/clay_az045.png", "(b) before judge"),
          (c / "iter1/clay_az045.png", "(c) after 1 judge round"),
          (c / "iter0/_views/overlay_side.png", "(d) overlay, before"),
          (c / "iter1/_views/overlay_side.png", "(e) overlay, after")],
         OUT / "blackberry.jpg", cols=5)


def appendix_examples():
    """More L1 before/after examples (same clay rig as the reference), one row per instance."""
    base = P / "runs/20261107T035136Z_L1_g36flash_20/compare"
    items = []
    for inst, after in (("FlyingBird_seed0", "iter1"), ("BushCoral_seed0", "iter2")):
        c = base / inst
        nm = inst.removesuffix("_seed0")
        items += [(c / "ref/clay_az045.png", f"{nm}: reference"), (c / "iter0/clay_az045.png", "before judge"),
                  (c / f"{after}/clay_az045.png", f"after {after[-1]} judge round" + ("s" if after[-1] != "1" else ""))]
    tile(items, OUT / "appendix_examples.jpg", cols=6)


if __name__ == "__main__":
    chamfer_alignment()
    failures()
    failures_kind()
    renders()
    loop_example()
    blackberry()
    appendix_examples()
    print("figures ->", OUT)
