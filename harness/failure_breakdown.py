"""Finer failure breakdown on top of upstream metrics/failure_taxonomy.py (local, no API calls).

For every ERR_EXEC instance:
  upstream_cat   B5-API | BMSH | CTX | OTHER         (upstream's categorize(), unchanged)
  kind           api_drift   = upstream B5-API (real 4.x API removed or renamed in 5.0)
                 api_invented = nonexistent operator / node type / attribute / kwarg / enum / socket
                                that upstream files under OTHER
                 bmesh_state  = upstream BMSH
                 context      = upstream CTX
                 python_logic = everything else (type/index/value errors in the model's own code)
  domain         which part of the script failed, from the failing source line and the error text:
                 material (shader nodes, BSDF sockets, materials), geometry (bmesh, mesh data,
                 modifiers, primitives, geometry nodes), scene (camera, light, world, render
                 settings), other.
                 The benchmark strips materials before scoring, so a material-domain failure throws
                 away geometry that may well have been fine.

    python harness/failure_breakdown.py runs/<replay>/text_to_3D [more result dirs...]
Writes <dir>/_metrics/failure_breakdown.{json,csv}.
"""

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "external" / "3dcodebench"))
from metrics.failure_taxonomy import categorize, fingerprint  # noqa: E402

INVENTED = re.compile(
    r"doesn't exist|undefined|has no attribute|is invalid for this operator|unrecognized|"
    r"cannot import name|not found in \(|enum \".*\" not found|key \".*\" not found|"
    r"unexpected keyword|got an unexpected|no attribute named|not a valid", re.I)
MATERIAL = re.compile(r"Shader|BSDF|material|node_tree|nodes\.new|Emission|ColorRamp|ValToRGB|Specular|"
                      r"Subsurface|Sheen|Clearcoat|Transmission|socket|links\.new|inputs\[|outputs\[|texture", re.I)
SCENE = re.compile(r"\bcamera\b|\blight\b|\bworld\b|render\.|\.cycles\.|eevee|\bsun\b|light_add|camera_add",
                   re.I)
GEOMETRY = re.compile(r"bmesh|bm\.|\.verts|\.faces|\.edges|from_pydata|primitive_|modifiers|mesh|extrude|"
                      r"subdivide|bevel|spin|GeometryNode|vertices|polygons", re.I)
FRAME = re.compile(r'File "([^"]+)", line (\d+)')


def failing_line(err, script):
    """Source text of the deepest frame inside the generated script (not bpy internals)."""
    src = script.read_text().splitlines()
    line = None
    for f, ln in FRAME.findall(err or ""):
        if Path(f).name == script.name or f.endswith(script.name) or f in ("<string>", "<agent>"):
            line = int(ln)
    if line and 0 < line <= len(src):
        return src[line - 1].strip()
    return ""


def domain(fp, code_line):
    text = f"{fp}  {code_line}"
    if MATERIAL.search(text):
        return "material"
    if SCENE.search(code_line):
        return "scene"
    if GEOMETRY.search(text):
        return "geometry"
    return "other"


def main():
    for root in map(Path, sys.argv[1:]):
        rows = []
        for inst in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_")):
            log = inst / "renders" / "render_log.json"
            if not log.exists():
                continue
            rec = json.loads(log.read_text())
            if rec.get("status") != "ERR_EXEC":
                continue
            err = rec.get("error") or ""
            fp = fingerprint(err)
            up = categorize(fp)
            kind = {"B5-API": "api_drift", "BMSH": "bmesh_state", "CTX": "context"}.get(up)
            if kind is None:
                kind = "api_invented" if INVENTED.search(fp) else "python_logic"
            script = inst / f"{inst.name}.py"
            cl = failing_line(err, script) if script.exists() else ""
            rows.append({"instance": inst.name, "upstream_cat": up, "kind": kind, "domain": domain(fp, cl),
                         "fingerprint": fp, "failing_line": cl[:200]})
        n_all = sum(1 for p in root.iterdir() if p.is_dir() and not p.name.startswith("_"))
        kinds, doms = Counter(r["kind"] for r in rows), Counter(r["domain"] for r in rows)
        cross = Counter((r["kind"], r["domain"]) for r in rows)
        summary = {"root": str(root), "n_instances": n_all, "n_err_exec": len(rows),
                   "kind": dict(kinds.most_common()), "domain": dict(doms.most_common()),
                   "kind_x_domain": {f"{k}|{d}": v for (k, d), v in cross.most_common()},
                   "top_fingerprints": Counter(r["fingerprint"] for r in rows).most_common(15)}
        m = root / "_metrics"
        m.mkdir(exist_ok=True)
        (m / "failure_breakdown.json").write_text(json.dumps({"summary": summary, "per_instance": rows}, indent=2))
        if rows:
            with open(m / "failure_breakdown.csv", "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
        print(f"\n== {root}  ERR_EXEC {len(rows)}/{n_all}")
        for k, v in kinds.most_common():
            print(f"  kind   {k:14s} {v:4d}  ({v / len(rows):.0%})")
        for k, v in doms.most_common():
            print(f"  domain {k:14s} {v:4d}  ({v / len(rows):.0%})")


if __name__ == "__main__":
    main()
