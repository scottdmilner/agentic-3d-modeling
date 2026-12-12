"""Build 3DCodeBench's metric reference tree from a 3DCodeData download.

The eval scripts (3DCodeBench/<Cat>_seed0) are identical, apart from comments,
to 3DCodeData/<Cat>_000/<Cat>_000_geo.py, so their geometry GLB and the 4
turntable renders serve as ground truth.

Produces, under <bench>/data/<Cat>_seed0/:
    glb/<Cat>_seed0.glb                 (metrics/shape_chamfer.py, shape_uni3d.py)
    images/Image_0{05,15,25,35}.png     (metrics/image_similarity.py, image_to_3d task)
    prompt_*.txt                        (tasks/coding_agent/*.sh read data/<inst>/)
and copies images/ into benchmark/categories/<inst>/ for the image_to_3d runner.

Download first (see README):
    hf download YipengGao/3DCode --repo-type dataset --local-dir DL \
        --include "3DCodeData/<Cat>_000/<Cat>_000_geo.glb" "3DCodeData/<Cat>_000/renders/*" ...
Usage:
    python setup_3dcodebench_refs.py --download DL/3DCodeData --bench external/3dcodebench
"""

import argparse
import shutil
from pathlib import Path

from PIL import Image

VIEWS = ("Image_005", "Image_015", "Image_025", "Image_035")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", type=Path, required=True, help=".../3DCodeData")
    ap.add_argument("--bench", type=Path, required=True, help="3dcodebench repo root")
    ap.add_argument("--move", action="store_true", help="move GLBs instead of copying")
    a = ap.parse_args()

    cats = sorted(p for p in (a.bench / "benchmark" / "categories").iterdir() if p.is_dir())
    problems = []
    for cat_dir in cats:
        inst = cat_dir.name                       # ArmChair_seed0
        stem = inst.removesuffix("_seed0") + "_000"
        src = a.download / stem
        dst = a.bench / "data" / inst
        (dst / "glb").mkdir(parents=True, exist_ok=True)
        (dst / "images").mkdir(parents=True, exist_ok=True)

        glb = src / f"{stem}_geo.glb"
        if not glb.exists():
            problems.append(f"{inst}: missing {glb.name}")
        else:
            (shutil.move if a.move else shutil.copy2)(glb, dst / "glb" / f"{inst}.glb")

        for v in VIEWS:
            webp = src / "renders" / f"{v}.webp"
            if not webp.exists():
                problems.append(f"{inst}: missing renders/{v}.webp")
                continue
            Image.open(webp).convert("RGB").save(dst / "images" / f"{v}.png")
        shutil.copytree(dst / "images", cat_dir / "images", dirs_exist_ok=True)

        for txt in cat_dir.glob("prompt_*.txt"):
            shutil.copy2(txt, dst / txt.name)

    print(f"{len(cats)} instances processed, {len(problems)} problems")
    for p in problems:
        print("  ", p)


if __name__ == "__main__":
    main()
