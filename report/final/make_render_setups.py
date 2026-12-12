"""Small example of the two judge render setups ablated on slide 9, for one object (Bed), round 1.

    .vision-venv/bin/python report/final/make_render_setups.py   ->   report/final/figs/render_setups.png

Both arms judge the identical iter0 script (both start from L1_212's iter0), so only the render style differs.
  Default renders:  runs/20261209T055554Z_L1nofacts_init_g36flash_212/loop/Bed_seed0/feedback_iter1/r*/cycles_default_az*.png
  Clay + part ids:  runs/20261209T094136Z_R1nofacts_init_g36flash_212_s1/loop/Bed_seed0/feedback_iter1/r*/{clay,part_ids}_az045.png
These are the exact images the judge received (it also gets the other turntable views, and clay gets 3 ortho views).
"""
import glob
from pathlib import Path

from PIL import Image, ImageDraw

import make_gallery as g

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figs"
INST = "Bed_seed0"
T, LAB, GAP = 420, 58, 12


def one(run, name):
    hits = sorted(glob.glob(str(ROOT / "runs" / run / "loop" / INST / "feedback_iter1" / "r*" / f"{name}.png")))
    return Image.open(hits[0]).convert("RGB")


def main():
    rows = [("Default renders", [one("20261209T055554Z_L1nofacts_init_g36flash_212", "cycles_default_az045"),
                                 one("20261209T055554Z_L1nofacts_init_g36flash_212", "cycles_default_az315")]),
            ("Clay + part colors", [one("20261209T094136Z_R1nofacts_init_g36flash_212_s1", "clay_az045"),
                                    one("20261209T094136Z_R1nofacts_init_g36flash_212_s1", "part_ids_az045")])]
    W = 2 * T + GAP
    H = 2 * (LAB + T) + GAP
    fig = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(fig)
    for r, (label, ims) in enumerate(rows):
        y = r * (LAB + T + GAP)
        d.text((4, y + 8), label, fill=(20, 20, 20), font=g.font(40, True))
        for c, im in enumerate(ims):
            fig.paste(im.resize((T, T), Image.LANCZOS), (c * (T + GAP), y + LAB))
    fig.save(OUT / "render_setups.png")
    print(fig.size)


if __name__ == "__main__":
    main()
