"""Build harness/categories.csv: one row per 3DCodeBench category with
group (organic / manufactured), coarse type, and oracle reliability.

Oracle = ground-truth factory run through our pipeline vs the downloaded
reference (harness/oracle_check.py). A category is `reliable` only if the
oracle executes and its yaw-min Chamfer <= ORACLE_CD_MAX; otherwise the
reference doesn't match the eval script and model scores there are noise.

    python harness/build_category_table.py runs/<full_oracle_run> [runs/<rerun> ...]
Later runs override earlier ones per category.
"""

import csv
import json
import re
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
CATS = PROJECT / "external" / "3dcodebench" / "benchmark" / "categories"
ORACLE_CD_MAX = 0.02  # ~p90 of the oracle distribution (median 0.0005)

FAUNA = set("Beetle Bird Carnivore Chameleon Clam Conch Crab Dragonfly Fish FlyingBird Herbivore "
            "Jellyfish Lobster Mussel Nautilus Scallop Snake SpinyLobster Urchin Volute".split())
ROCKS = set("BlenderRock Boulder BoulderPile GlowingRocks Raindrop".split())
TEXTILE = set("Blanket BoxComforter Comforter Pants Pillow Rug Shirt Towel Mattress".split())
ARCH_EXTRA = set("Pillar Window DoorCasing LiteDoor LouverDoor PanelDoor KitchenSpace".split())
NOT_PLANTS = {"PlantContainer", "LargePlantContainer", "PlantPot", "FruitContainer", "NatureShelfTrinkets"}
PLANT_RE = re.compile(r"Monocot|Leaf|Tree|Cactus|Fruit|Mushroom|Plant|Flower|Fern|Moss|Lichen|Grass|Bush|"
                      r"Branch|Dandelion|Pine|Seaweed|Succulent|Twig|Kelp|Reed|Wheat|Agave|Banana|Maize|"
                      r"Taro|Tussock|Veratrum")


def classify(cat):
    if "Coral" in cat:
        return "organic", "coral"
    if cat in FAUNA:
        return "organic", "fauna"
    if PLANT_RE.search(cat) and cat not in NOT_PLANTS:
        return "organic", "plant_fungus"
    if cat in ROCKS:
        return "organic", "rock_natural"   # natural forms; arguably neither, kept with organic
    if cat in TEXTILE:
        return "manufactured", "soft_goods"
    if "Staircase" in cat or cat in ARCH_EXTRA:
        return "manufactured", "architectural"
    return "manufactured", "object"


def main():
    oracle = {}
    for run in sys.argv[1:]:
        m = Path(run) / "outputs" / "oracle"
        for r in json.loads((m / "_metrics" / "shape_chamfer.json").read_text())["per_instance"]:
            rl = m / r["instance"] / "renders" / "render_log.json"
            err = ""
            if rl.exists():
                e = (json.loads(rl.read_text()).get("error") or "").strip().splitlines()
                err = e[-1][:160] if e else ""
            oracle[r["instance"]] = {"status": r["status"], "cd": r["cd_yawmin"], "err": err, "run": Path(run).name}

    rows = []
    for d in sorted(p for p in CATS.iterdir() if p.is_dir()):
        inst, cat = d.name, d.name.removesuffix("_seed0")
        group, kind = classify(cat)
        o = oracle.get(inst, {"status": "NOT_RUN", "cd": None, "err": "", "run": ""})
        reliable = o["status"] == "OK" and o["cd"] is not None and o["cd"] <= ORACLE_CD_MAX
        reason = "" if reliable else (f"oracle {o['status']}" + (f": {o['err']}" if o["err"] else "")
                                      if o["status"] != "OK" else f"oracle CD {o['cd']:.4f} > {ORACLE_CD_MAX}")
        rows.append({"instance": inst, "category": cat, "group": group, "type": kind,
                     "oracle_status": o["status"], "oracle_cd_yawmin": o["cd"], "reliable": reliable,
                     "unreliable_reason": reason, "oracle_run": o["run"]})

    out = PROJECT / "harness" / "categories.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    for g in ("organic", "manufactured"):
        gr = [r for r in rows if r["group"] == g]
        print(f"{g:13s} total={len(gr):3d} reliable={sum(r['reliable'] for r in gr):3d}")
    print("unreliable:")
    for r in rows:
        if not r["reliable"]:
            print(f"  {r['category']:22s} {r['group']:12s} {r['unreliable_reason']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
