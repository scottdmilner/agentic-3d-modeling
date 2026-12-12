"""Slide 5 figure: two clusters of benchmark reference objects, organic vs manufactured.

    .vision-venv/bin/python report/final/make_category_clusters.py   ->   report/final/figs/category_clusters.png

Picks: the hand-picked CURATED lists below (recognizable at thumbnail size, all reliable). Fallback rule
(CURATED = None): reliable categories only (harness/categories.csv), one per category family (last CamelCase
word, as in make_gallery.family), sorted by name, then N evenly spaced picks per group. Thumbnails are the 3DCodeBench
reference renders (external/3dcodebench/data/<inst>/images/Image_005.png), background keyed out and cropped to the
object, on one dark gradient card per group. The chosen instances are printed and written next to the PNG.
"""
import csv
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw

import make_gallery as g
from make_problem_tiles import gradient, key_black

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figs"
N, COLS = 8, 4          # thumbnails per group, laid out 4 x 2
T, GAP, PAD, HEAD = 230, 14, 28, 96


def family(inst):
    w = re.findall(r"[A-Z][a-z]*", inst.replace("_seed0", ""))
    return w[-1] if w else inst


# Hand-picked for recognizability at thumbnail size (the rule-based picks below include a bare twig and a pine
# needle); all are reliable categories. Set CURATED = None to fall back to the deterministic rule.
CURATED = {"organic": ["AgaveMonocot_seed0", "Crab_seed0", "Flower_seed0", "Tree_seed0",
                       "Jellyfish_seed0", "CauliflowerCoral_seed0", "FruitPineapple_seed0", "Fish_seed0"],
           "manufactured": ["ArmChair_seed0", "Bed_seed0", "DeskLamp_seed0", "Wineglass_seed0",
                            "Sink_seed0", "Pallet_seed0", "Shirt_seed0", "Toilet_seed0"]}


def picks(group):
    if CURATED:
        return CURATED[group], None
    rows = [r for r in csv.DictReader(open(ROOT / "harness" / "categories.csv"))
            if r["group"] == group and r["reliable"] == "True"]
    seen, uniq = set(), []
    for r in sorted(rows, key=lambda r: r["instance"]):
        if family(r["instance"]) not in seen:
            seen.add(family(r["instance"])); uniq.append(r["instance"])
    step = len(uniq) / N
    return [uniq[int(i * step)] for i in range(N)], len(rows)


def thumb(inst):
    im = key_black(Image.open(ROOT / g.CONFIG["gt_dir"] / inst / "images" / "Image_005.png"))
    im = im.crop(im.getbbox())
    s = min((T - 16) / im.width, (T - 16) / im.height)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def card(group, label):
    insts, n_total = picks(group)
    rows = (N + COLS - 1) // COLS
    w, h = 2 * PAD + COLS * T + (COLS - 1) * GAP, HEAD + PAD + rows * T + (rows - 1) * GAP
    c = gradient(w, h)
    d = ImageDraw.Draw(c)
    total = sum(1 for r in csv.DictReader(open(ROOT / "harness" / "categories.csv")) if r["group"] == group)
    d.text((PAD, 26), f"{label} ({total})", fill=(240, 240, 240), font=g.font(54, True))
    for k, inst in enumerate(insts):
        t = thumb(inst)
        x = PAD + (k % COLS) * (T + GAP) + (T - t.width) // 2
        y = HEAD + (k // COLS) * (T + GAP) + (T - t.height) // 2
        c.paste(t, (x, y), t)
    return c, insts


def main():
    a, ia = card("organic", "Organic")
    b, ib = card("manufactured", "Manufactured")
    gap = 40
    fig = Image.new("RGB", (a.width + gap + b.width, max(a.height, b.height)), "white")
    fig.paste(a, (0, 0)); fig.paste(b, (a.width + gap, 0))
    fig.save(OUT / "category_clusters.png")
    (OUT / "category_clusters.json").write_text(json.dumps({"organic": ia, "manufactured": ib}, indent=1))
    print(fig.size, "organic:", ia, "manufactured:", ib)


if __name__ == "__main__":
    main()
