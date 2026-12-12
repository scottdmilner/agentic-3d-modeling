"""Tests for harness/loop/helpers/t3_helpers.py in Blender 5.0, through the same one-line preamble the loop uses.

    harness/bin/blender5 --background --factory-startup --python harness/tests/t3_helpers_test.py

Each case is a small "model script" run after the preamble, like a creator script. Checked with
harness/mesh_flow.py (quad topology, Betti) and harness/part_analysis.py (floating / penetrating). Exits 1 on failure.
"""

import sys
from pathlib import Path

import bpy

HARNESS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HARNESS / "loop"))
from helpers_preamble import preamble  # noqa: E402
from mesh_flow import _analyze  # noqa: E402
from part_analysis import analyze_parts  # noqa: E402

PRE = preamble(HARNESS / "loop" / "helpers" / "t3_helpers.py")

CASES = {
    "box": 'box((2, 1, 0.5), (0, 0, 0), segments=(4, 2, 1))',
    "lathe_vase": 'lathe([(0.3, 0), (0.5, 0.3), (0.35, 0.8), (0.2, 1.0), (0.25, 1.1)], segments=24)',
    "sweep_branch": 'sweep([(0, 0, 0), (0.2, 0, 0.5), (0.5, 0.2, 0.9), (0.9, 0.3, 1.1)], radii=[0.1, 0.08, 0.06, 0.03])',
    "doc_table": ('top = box((1.2, 0.7, 0.05), (0, 0, 0.75), segments=(6, 4, 1))\n'
                  'extrude_faces(top, (0, 0, -1), 0.7, select=lambda c: abs(c.x) > 0.45 and abs(c.y) > 0.22, individual=True)'),
    "inset_extrude": ('b = box((1, 1, 1), (0, 0, 0.5), segments=(1, 1, 1))\n'
                      'inset_faces(b, (0, 0, 1), 0.1)\n'
                      'extrude_faces(b, (0, 0, 1), 0.4, select=lambda c: abs(c.x) < 0.3 and abs(c.y) < 0.3, scale=0.5)'),
    "attach_drop": ('base = box((1, 1, 0.2), (0, 0, 0))\n'
                    'ball = lathe([(0.1, -0.2), (0.2, -0.1), (0.2, 0.1), (0.1, 0.2)], segments=16, location=(0.1, 0, 2.0))\n'
                    'MOVED = attach(ball, base, (0, 0, -1))'),
    "attach_backout": ('base = box((1, 1, 0.2), (0, 0, 0))\n'
                       'peg = box((0.2, 0.2, 0.6), (0, 0, 0.1))\n'   # sunk halfway into the base
                       'MOVED = attach(peg, base, (0, 0, -1))'),
    "attach_spike": ('spike = lathe([(0.05, 0), (0.05, 0.9), (0.01, 1.0)], segments=8)\n'   # thin post under a wide slab
                     'slab = box((1.0, 1.0, 0.1), (0.0, 0.0, 3.0), segments=(1, 1, 1))\n'
                     'MOVED = attach(slab, spike, (0, 0, -1))'),
    "union_two": ('a = box((1, 1, 1), (0, 0, 0))\n'
                  'b = box((0.5, 0.5, 1.5), (0.4, 0, 0.3))\n'
                  'u = union([a, b], name="U")'),
    "mirror_half": ('h = box((0.5, 1, 1), (-0.25, 0, 0), segments=(2, 2, 2))\n'
                    'import bmesh\n'
                    'bm = bmesh.new(); bm.from_mesh(h.data)\n'
                    'bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.x > 0.9], context="FACES")\n'
                    'bm.to_mesh(h.data); bm.free(); h.location.x = 0; [setattr(v, "co", v.co + __import__("mathutils").Vector((-0.25, 0, 0))) for v in h.data.vertices]\n'
                    'mirror(h, "X")'),
    "smooth_bevel": ('b = box((1, 1, 1), segments=(2, 2, 2)); bevel(b, 0.05); s = lathe([(0.2, 0), (0.3, 0.5), (0.1, 1)], location=(2, 0, 0)); smooth(s)'),
}

results, checks = {}, []
for name, body in CASES.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ns = {"__name__": "__main__"}
    try:
        exec(compile(PRE + "\n" + body + "\n", f"{name}.py", "exec"), ns)
        bpy.context.view_layer.update()
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        r = _analyze(meshes)
        pa = analyze_parts(meshes)
        r.update({k: pa.get(k) for k in ("floating_parts", "penetrating_part_frac", "n_islands")})
        r["moved"] = ns.get("MOVED")
        r["n_objects"] = len(meshes)
        if name.startswith("attach"):
            zs = {o.name: (min((o.matrix_world @ v.co).z for v in o.data.vertices),
                           max((o.matrix_world @ v.co).z for v in o.data.vertices)) for o in meshes}
            r["z_ranges"] = zs
        results[name] = r
        print(f"{name:15s} " + " ".join(f"{k}={(round(v, 3) if isinstance(v, float) else v)}" for k, v in r.items()
                                         if k in ("betti0", "betti1", "betti2", "high_valence_frac", "loop_bad_term_per100",
                                                  "modeled_faces", "floating_parts", "penetrating_part_frac", "n_islands", "moved")))
    except Exception as e:  # noqa: BLE001
        import traceback
        results[name] = {"error": f"{type(e).__name__}: {e}"}
        print(f"{name:15s} ERROR {traceback.format_exc()[-800:]}")


def check(n, cond, detail=""):
    checks.append((n, bool(cond), detail))


def ok(n):
    return "error" not in results.get(n, {"error": 1})


B = lambda r: (r["betti0"], r["betti1"], r["betti2"])  # noqa: E731
for n in CASES:
    check(f"{n} runs", ok(n), results[n].get("error", ""))
R = results
if ok("box"):
    check("box: 2*(8+2+4)=28 quads, closed, no bad loops", R["box"]["modeled_faces"] == 28 and B(R["box"]) == (1, 0, 1)
          and R["box"]["loop_bad_term_per100"] == 0, (R["box"]["modeled_faces"], B(R["box"])))
for n in ("lathe_vase", "sweep_branch"):
    if ok(n):
        check(f"{n}: closed, all-quad flow", B(R[n]) == (1, 0, 1) and R[n]["high_valence_frac"] == 0
              and R[n]["loop_bad_term_per100"] == 0, (B(R[n]), R[n]["high_valence_frac"], R[n]["loop_bad_term_per100"]))
if ok("doc_table"):
    check("doc table: one closed part, no bad loops", B(R["doc_table"]) == (1, 0, 1) and R["doc_table"]["loop_bad_term_per100"] == 0,
          (B(R["doc_table"]), R["doc_table"]["loop_bad_term_per100"]))
if ok("inset_extrude"):
    check("inset+extrude: one closed part", B(R["inset_extrude"]) == (1, 0, 1), B(R["inset_extrude"]))
for n in ("attach_drop", "attach_backout", "attach_spike"):
    if ok(n):
        check(f"{n}: no floating, no penetration", R[n]["floating_parts"] == 0 and (R[n]["penetrating_part_frac"] or 0) == 0
              and R[n]["moved"] is not None, (R[n]["floating_parts"], R[n]["penetrating_part_frac"], R[n]["moved"]))
if ok("attach_drop"):
    z = R["attach_drop"]["z_ranges"]
    check("attach_drop: ball rests on the base top (z = 0.1)", abs(min(v[0] for k, v in z.items() if k.startswith("Lathe")) - 0.1) < 1e-3, z)
if ok("attach_spike"):
    z = R["attach_spike"]["z_ranges"]
    check("attach_spike: slab rests on the spike tip (z = 1.0)", abs(min(v[0] for k, v in z.items() if k.startswith("Box")) - 1.0) < 1e-3, z)
if ok("union_two"):
    check("union: one object, one closed part", R["union_two"]["n_objects"] == 1 and B(R["union_two"]) == (1, 0, 1), B(R["union_two"]))
if ok("mirror_half"):
    check("mirror: welded into one closed part", B(R["mirror_half"]) == (1, 0, 1), B(R["mirror_half"]))

fails = [c for c in checks if not c[1]]
for n, good, d in checks:
    print(("PASS " if good else "FAIL ") + n + ("" if good else f"  -> {d}"))
print(f"{len(checks) - len(fails)}/{len(checks)} checks passed")
sys.exit(1 if fails else 0)
