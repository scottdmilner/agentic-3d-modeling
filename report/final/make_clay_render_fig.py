"""Paper figure: judge feedback renders with the agent's own materials vs. clay vs. part-id colors.

    .vision-venv/bin/python report/final/make_clay_render_fig.py
        -> report/final/figs/fig_clay_renders.{pdf,png}

One row per object (currently only SideTable), round 1 (feedback_iter1), view az045. Both arms judge the identical iter0
script (both start from L1_212's iter0 via --init-from), so only the render style differs.
  Default:  runs/20261209T055554Z_L1nofacts_init_g36flash_212/loop/<inst>/feedback_iter1/r0/cycles_default_az045.png
  Clay:     runs/20261209T094136Z_R1nofacts_init_g36flash_212_s1/loop/<inst>/feedback_iter1/r*/clay_az045.png
  Part ids: runs/20261209T094136Z_R1nofacts_init_g36flash_212_s1/loop/<inst>/feedback_iter1/r*/part_ids_az045.png
Objects were picked by scanning every L1-facts iter1 default render for flat, single-tone object
pixels (luminance > 0.94 on ~100% of object pixels): Sink, SideTable, Cup, BasketBase, ... are
pure white silhouettes. No run has a comparably pure black one (closest: Balloon, 67% < 0.04).
The default render is transparent; it is composited onto black, exactly as in the judge's contact sheet.
"""
import glob
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figs"
DEFAULT_RUN = "20261209T055554Z_L1nofacts_init_g36flash_212"
CLAY_RUN = "20261209T094136Z_R1nofacts_init_g36flash_212_s1"
ROWS = [("SideTable_seed0", "Side table")]
COLS = ["Agent's materials (L1)", "Clay (R1)", "Part-ID colors (R1)"]
PAD = 24


def load(run, inst, name):
    hits = sorted(glob.glob(str(ROOT / "runs" / run / "loop" / inst / "feedback_iter1" / "r*" / f"{name}.png")))
    assert hits, (run, inst, name)
    im = Image.open(hits[0]).convert("RGBA")
    bg = Image.new("RGBA", im.size, (0, 0, 0, 255))
    return np.asarray(Image.alpha_composite(bg, im).convert("RGB")), np.asarray(im)[..., 3] > 0


def row_images(inst):
    d, mask = load(DEFAULT_RUN, inst, "cycles_default_az045")
    c, _ = load(CLAY_RUN, inst, "clay_az045")
    p, _ = load(CLAY_RUN, inst, "part_ids_az045")
    # Same camera in all three, so crop all to the object's bounding box (from the default alpha).
    ys, xs = np.where(mask)
    h, w = mask.shape
    y0, y1 = max(ys.min() - PAD, 0), min(ys.max() + PAD, h)
    x0, x1 = max(xs.min() - PAD, 0), min(xs.max() + PAD, w)
    side = max(y1 - y0, x1 - x0)
    cy, cx = (y0 + y1) // 2, (x0 + x1) // 2
    y0, x0 = int(np.clip(cy - side // 2, 0, h - side)), int(np.clip(cx - side // 2, 0, w - side))
    return [im[y0:y0 + side, x0:x0 + side] for im in (d, c, p)]


def main():
    plt.rcParams.update({"font.family": "serif", "font.size": 9})
    fig, axes = plt.subplots(len(ROWS), 3, figsize=(5.5, 1.8 * len(ROWS) + 0.25),
                             gridspec_kw={"wspace": 0.03, "hspace": 0.03}, squeeze=False)
    for r, (inst, label) in enumerate(ROWS):
        for c, im in enumerate(row_images(inst)):
            ax = axes[r, c]
            ax.imshow(im)
            ax.set_xticks([]); ax.set_yticks([])
            for s in ax.spines.values():
                s.set_visible(False)
            if r == 0:
                ax.set_title(COLS[c], fontsize=9)
            if c == 0 and len(ROWS) > 1:
                ax.set_ylabel(label, fontsize=9)
    OUT.mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_clay_renders.{ext}", dpi=300, bbox_inches="tight", pad_inches=0.02)
    print(OUT / "fig_clay_renders.pdf")


if __name__ == "__main__":
    main()
