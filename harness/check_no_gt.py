"""Per-run check of the invariant "nothing derived from the ground truth enters the loop" (loop_design.md §2.5).
Local only, no API calls.

    python3 harness/check_no_gt.py runs/<loop run> [--json-out path]     # exit 1 on any FAIL

What it checks, using only what the run logged:
  A. task input    The first creator prompt of every instance is exactly the benchmark's text prompt
                   (text-to-3D: core/inputs.py load_user_content returns prompt_<type>.txt only).
  B. prompt text   No logged creator/judge prompt (loop/<inst>/*.prompt.txt) mentions GT artifacts: the GT
                   data or category dirs, 3DCodeData, GT GLB names, GT reference image names (Image_0xx),
                   or the GT factory script name.                                           -> FAIL
  C. images        Every image label in a prompt is one of our feedback renders (<shading>_<views>), and
                   no image file under loop/<inst>/ is byte-identical to a GT reference render.  -> FAIL
  D. executed code No script the creator ran (loop/<inst>/*.py, snapshots/*/<inst>/<inst>.py) references
                   GT paths or reads files from the benchmark/data dirs. The creator's code runs in our
                   Blender server with filesystem access, so this is the one way the model itself could
                   reach GT data.                                                            -> FAIL
  E. GT content    Distinctive lines of the instance's GT factory script (>= 60 chars, or >= 30 chars with a
                   literal of >= 3 decimals; imports skipped) appearing verbatim in a prompt.        -> WARN only:
                   common Blender idioms can match by coincidence; inspect the listed examples.
Writes runs/<id>/scores/no_gt_check.json (or --json-out) and prints a PASS/FAIL summary.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BENCH = PROJECT / "external" / "3dcodebench"
CATS = BENCH / "benchmark" / "categories"
DATA = BENCH / "data"
SHADINGS = ("cycles_default", "clay", "matcap", "flat_contrast", "part_ids")

# B/D: textual references to GT artifacts
GT_PATTERNS = [
    (r"3DCodeData", "3DCodeData"),
    (r"benchmark/categories", "GT category dir"),
    (r"3dcodebench/data|/data/[A-Za-z]+_seed\d", "GT data dir"),
    (r"Image_0(05|15|25|35)", "GT reference image name"),
    (r"_geo\.(py|glb)", "GT geometry file"),
    (r"YipengGao|huggingface\.co/datasets", "GT dataset"),
]
# D only: file access that could reach those dirs (combined with a GT path pattern above, or a .glb read)
FILE_ACCESS = re.compile(r"\bopen\(|os\.listdir|glob\.glob|Path\(|import_scene\.gltf|wm\.append|wm\.link|"
                         r"bpy\.data\.libraries\.load|\.read_bytes\(|\.read_text\(")
IMG_LABEL = re.compile(r"<image ([^>]+)>")


def sha(p):
    return hashlib.sha1(p.read_bytes()).hexdigest()


def distinctive_lines(gt_script):
    out = []
    for ln in gt_script.splitlines():
        s = ln.strip()
        if not s or s.startswith(("#", "import ", "from ")):
            continue
        if len(s) >= 60 or (len(s) >= 30 and re.search(r"\d\.\d{3,}", s)):
            out.append(s)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--json-out", type=Path)
    a = ap.parse_args()
    run = a.run.resolve()
    man = json.loads((run / "manifest.json").read_text())
    insts = man["instances"]
    prompt_type = None
    res = {"run": run.name, "fail": [], "warn": [], "checked": {}}

    gt_img_hashes = {}
    for inst in insts:
        for d in (CATS / inst / "images", DATA / inst / "images"):
            if d.is_dir():
                for p in d.iterdir():
                    if p.suffix.lower() in (".png", ".webp", ".jpg", ".jpeg"):
                        gt_img_hashes[sha(p)] = str(p.relative_to(PROJECT))

    n_prompts = n_images = n_scripts = 0
    for inst in insts:
        ld = run / "loop" / inst
        if not ld.is_dir():
            res["fail"].append({"inst": inst, "check": "A", "msg": "no loop dir"})
            continue
        prompts = sorted(ld.glob("*.prompt.txt"))
        n_prompts += len(prompts)

        # A. task input
        first = ld / "iter0.a0.p0.prompt.txt"
        if first.exists():
            txt = first.read_text().strip()
            cands = {t: (CATS / inst / f"prompt_{t}.txt").read_text().strip()
                     for t in ("description", "instruction") if (CATS / inst / f"prompt_{t}.txt").exists()}
            match = [t for t, c in cands.items() if txt == c]
            if not match:
                res["fail"].append({"inst": inst, "check": "A", "msg": "first creator prompt != benchmark text prompt"})
            else:
                prompt_type = prompt_type or match[0]
        elif not (ld / "iter0.from_source.py").exists():
            res["fail"].append({"inst": inst, "check": "A", "msg": "no first creator prompt logged"})
        # (--init-from runs have no iter0 prompt here; check the source run separately)

        gt_lines = []
        gt_script = CATS / inst / f"{inst}.py"
        if gt_script.exists():
            gt_lines = distinctive_lines(gt_script.read_text())

        for p in prompts:
            txt = p.read_text()
            # B. GT artifact references
            for pat, what in GT_PATTERNS:
                m = re.search(pat, txt)
                if m:
                    res["fail"].append({"inst": inst, "check": "B", "file": p.name, "msg": f"{what}: {m.group(0)!r}"})
            if f"{inst}.py" in txt and "Factory" in txt:
                res["warn"].append({"inst": inst, "check": "B", "file": p.name, "msg": "mentions GT factory script"})
            # C. image labels
            for lab in IMG_LABEL.findall(txt):
                if not lab.startswith(SHADINGS):
                    res["fail"].append({"inst": inst, "check": "C", "file": p.name, "msg": f"image label {lab!r}"})
            # E. GT script content
            hits = [ln for ln in gt_lines if ln in txt]
            if hits:
                res["warn"].append({"inst": inst, "check": "E", "file": p.name, "n_lines": len(hits),
                                    "examples": hits[:3]})

        # C. image bytes
        for img in ld.rglob("*"):
            if img.suffix.lower() in (".png", ".webp", ".jpg", ".jpeg"):
                n_images += 1
                h = sha(img)
                if h in gt_img_hashes:
                    res["fail"].append({"inst": inst, "check": "C", "file": str(img.relative_to(run)),
                                        "msg": f"identical to GT image {gt_img_hashes[h]}"})

        # D. executed code
        scripts = list(ld.glob("*.py")) + list((run / "snapshots").glob(f"*/{inst}/{inst}.py"))
        seen = set()
        for s in scripts:
            code = s.read_text()
            h = hashlib.sha1(code.encode()).hexdigest()
            if h in seen:
                continue
            seen.add(h)
            n_scripts += 1
            for pat, what in GT_PATTERNS:
                m = re.search(pat, code)
                if m:
                    res["fail"].append({"inst": inst, "check": "D", "file": str(s.relative_to(run)),
                                        "msg": f"script references {what}: {m.group(0)!r}"})
            if FILE_ACCESS.search(code) and re.search(r"\.glb\b|3dcodebench|/data/", code):
                res["fail"].append({"inst": inst, "check": "D", "file": str(s.relative_to(run)),
                                    "msg": "script reads files and mentions .glb / benchmark paths"})

    res["checked"] = {"instances": len(insts), "prompts": n_prompts, "images": n_images,
                      "unique_scripts": n_scripts, "gt_reference_images_hashed": len(gt_img_hashes),
                      "prompt_type": prompt_type, "init_from": (man.get("init_from") or {}).get("run")}
    res["status"] = "FAIL" if res["fail"] else "PASS"
    dst = a.json_out or (run / "scores" / "no_gt_check.json")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(res, indent=1))
    c = res["checked"]
    print(f"{run.name}: {res['status']}  ({c['instances']} instances, {c['prompts']} prompts, {c['images']} images, "
          f"{c['unique_scripts']} unique scripts, {c['gt_reference_images_hashed']} GT images hashed)")
    if c["init_from"]:
        print(f"  note: iter0 came from {c['init_from']} (--init-from); check that run too")
    for f in res["fail"][:20]:
        print("  FAIL", f)
    if res["warn"]:
        print(f"  {len(res['warn'])} warnings (check E = GT script lines in prompts; inspect):")
        for w in res["warn"][:5]:
            print("  WARN", w)
    print(f"wrote {dst}")
    sys.exit(1 if res["fail"] else 0)


if __name__ == "__main__":
    main()
