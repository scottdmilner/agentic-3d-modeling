"""Three tiles for slide 2 ("Code-written 3D objects fail in three ways"), sized to the slide's boxes (1.59:1).

    .vision-venv/bin/python report/final/make_problem_tiles.py

Reads existing renders and logs only (via make_gallery's loaders). Fixed picks, all from L1_212
(runs/20261209T020459Z_L1_g36flash_212), stated here so the tiles are reproducible:
  problem_crash.png  Bed, first attempt: the real exception from loop_results.json
  problem_shape.png  Bird after error retries (cd_trueyaw 0.166, the largest among panel 2's picks) next to its reference,
                     both at eval view Image_005 (azimuth 45: a 3/4 view of the reference; Image_035 shows it head-on)
  problem_built.png  Bed after error retries (35 of 116 parts floating) | ArmChair after retries, mesh edges (stacked boxes)
Output: report/final/figs/problem_*.png
"""
from pathlib import Path

from PIL import Image, ImageDraw

import make_gallery as g

W, H = 1590, 1000
BG = (0, 0, 0)
OUT = Path(__file__).resolve().parent / "figs"


def fit(im, w, h, bg=BG):
    im = im.convert("RGBA")
    s = min(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    tile = Image.new("RGB", (w, h), bg)
    tile.paste(im, ((w - im.width) // 2, (h - im.height) // 2), im)
    return tile


def key_black(im, thresh=14):
    """RGB render on black -> RGBA: only the black region connected to the image border becomes transparent,
    so dark pixels inside the object survive (flood fill from the corners)."""
    from PIL import ImageDraw as D
    if im.mode == "RGBA":
        return im
    rgb = im.convert("RGB")
    probe = rgb.copy()
    for c in [(0, 0), (rgb.width - 1, 0), (0, rgb.height - 1), (rgb.width - 1, rgb.height - 1)]:
        D.floodfill(probe, c, (255, 0, 255), thresh=thresh)
    mask = Image.new("L", rgb.size, 255)
    px, mp = probe.load(), mask.load()
    for y in range(rgb.height):
        for x in range(rgb.width):
            if px[x, y] == (255, 0, 255):
                mp[x, y] = 0
    out = rgb.convert("RGBA"); out.putalpha(mask)
    return out


def gradient(w, h, top=(78, 84, 94), bottom=(24, 26, 30)):
    g_ = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / (h - 1)
        g_.putpixel((0, y), tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return g_.resize((w, h))


def label(img, x, y, text, color=(235, 235, 235), size=72):
    # tiles show ~3 in wide on the slide, so labels are large
    d = ImageDraw.Draw(img)
    d.text((x, y), text, fill=color, font=g.font(size, True))


def main():
    g.resolve_runs(); g.load_metrics(); g.load_errors()
    run = g.RUNS["L1_212"]
    # 1. crash
    head, detail, _ = g.failure("L1_212", "attempt0", "Bed_seed0")
    t = Image.new("RGB", (W, H), (238, 232, 232))
    d = ImageDraw.Draw(t)
    # the tile is ~3 in wide on the slide, so the text fills it: big type, 50 px margins, block centered
    m_ = 50
    fh, fd, fc = g.font(132, True), g.font(96), g.font(72)
    blocks = [(g.wrap(d, head, fh, W - 2 * m_, 2), fh, (150, 30, 30), 1.15),
              (g.wrap(d, detail, fd, W - 2 * m_, 3), fd, (40, 40, 40), 1.2),
              (["Bed, first attempt"], fc, (110, 110, 110), 1.2)]
    gap = 50
    total = sum(len(ls) * f.size * lh for ls, f, _, lh in blocks) + gap * (len(blocks) - 1)
    y = (H - total) / 2
    for ls, f, col, lh in blocks:
        for line in ls:
            d.text((m_, y), line, fill=col, font=f); y += f.size * lh
        y += gap
    t.save(OUT / "problem_crash.png")
    # 2. wrong shape: reference | generated
    gt = Image.open(g.ROOT / g.CONFIG["gt_dir"] / "Bird_seed0" / "images" / "Image_005.png")
    gen = Image.open(run / "snapshots_centered" / "iter0" / "Bird_seed0" / "renders" / "Image_005.png")
    # composited on one vertical gradient (the reference PNG has no alpha: its black background is keyed out)
    t = gradient(W, H)
    for im, x0 in ((key_black(gt), 0), (key_black(gen), W // 2)):
        im = im.crop(im.getbbox())                      # trim empty margins so both objects fill their half
        s_ = min((W // 2 - 80) / im.width, (H - 200) / im.height)
        im = im.resize((round(im.width * s_), round(im.height * s_)), Image.LANCZOS)
        t.paste(im, (x0 + (W // 2 - im.width) // 2, 140 + (H - 140 - im.height) // 2), im)
    label(t, 40, 30, "Reference"); label(t, W // 2 + 40, 30, "Generated (runs)")
    t.save(OUT / "problem_shape.png")
    # 3. badly built: floating parts | stacked primitives
    bed = Image.open(run / "snapshots_centered" / "iter0" / "Bed_seed0" / "renders" / "Image_035.png")
    arm = Image.open(g.OUT / "_wire" / run.name / "iter0" / "ArmChair_seed0.png")
    t = Image.new("RGB", (W, H), BG)
    t.paste(fit(bed, W // 2 - 10, H), (0, 0)); t.paste(fit(arm, W // 2 - 10, H, bg=(64, 64, 64)), (W // 2 + 10, 0))
    label(t, 30, 24, "35 of 116 float", size=64); label(t, W // 2 + 40, 24, "Stacked boxes", size=64)
    t.save(OUT / "problem_built.png")
    print("wrote", [p.name for p in sorted(OUT.glob("problem_*.png"))], "| crash:", head, "-", detail)


if __name__ == "__main__":
    main()
