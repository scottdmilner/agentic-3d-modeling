"""Dump the quad-flow fixture meshes + their metric values for the metrics slide (make_metric_fig.py).

    harness/bin/blender5 --background --factory-startup --python report/final/fixture_dump_blender.py

Uses the fixture builders from harness/tests/flow_fixtures.py (exec'd up to its checks) and the real
metric code (harness/mesh_flow._analyze). Also marks "bad" vertices with the metric's own definition:
interior valence >= 6 / boundary >= 5, or touching a non-quad face. Writes report/final/figs/fixtures.json.
"""
import json
import sys
from pathlib import Path

import bmesh
import bpy

ROOT = Path(__file__).resolve().parents[2]
src = (ROOT / "harness" / "tests" / "flow_fixtures.py").read_text()
src = src[: src.index("results = {}")]
g = {"__file__": str(ROOT / "harness" / "tests" / "flow_fixtures.py"), "__name__": "fixtures"}
exec(compile(src, "flow_fixtures.py", "exec"), g)

def fx_tall_cyl_fan():
    """32-segment cylinder whose caps are triangle fans (every cap edge loop ends at the centre pole)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=32, radius1=1, radius2=1, depth=2.4)
    return [g["obj_from_bm"](bm)]


def fx_tall_cyl_quadcap():
    """Same silhouette, all quads: a subdivided cube whose square cross-section is mapped to a disk
    (elliptical grid mapping), so the caps are quad grids and the side has 32 segments."""
    import math
    bm = g["cube"](size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=7, use_grid_fill=True)
    for v in bm.verts:
        u, w = max(-1, min(1, v.co.x)), max(-1, min(1, v.co.y))
        v.co.x, v.co.y = u * math.sqrt(1 - w * w / 2), w * math.sqrt(1 - u * u / 2)
        v.co.z *= 1.2
    return [g["obj_from_bm"](bm)]


def fx_paper_cyl_fan():
    """Paper figure (make_topology_metric_fig.py): 24-segment cylinder, triangle-fan caps, side cut into 6 rings."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=24, radius1=1, radius2=1, depth=2.4)
    vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-6]
    bmesh.ops.subdivide_edges(bm, edges=vert_edges, cuts=5, use_grid_fill=True)
    return [g["obj_from_bm"](bm)]


def fx_paper_cyl_quad():
    """Same silhouette, all quads: 6x6-subdivided cube mapped to a disk (24 side segments, 6 rings)."""
    import math
    bm = g["cube"](size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=5, use_grid_fill=True)
    for v in bm.verts:
        u, w = max(-1, min(1, v.co.x)), max(-1, min(1, v.co.y))
        v.co.x, v.co.y = u * math.sqrt(1 - w * w / 2), w * math.sqrt(1 - u * u / 2)
        v.co.z *= 1.2
    return [g["obj_from_bm"](bm)]


g["fx_tall_cyl_fan"], g["fx_tall_cyl_quadcap"] = fx_tall_cyl_fan, fx_tall_cyl_quadcap
g["fx_paper_cyl_fan"], g["fx_paper_cyl_quad"] = fx_paper_cyl_fan, fx_paper_cyl_quad
out = {}
for name in ["uv_sphere", "quad_sphere", "stacked_table", "extruded_table", "tall_cyl_fan", "tall_cyl_quadcap",
             "paper_cyl_fan", "paper_cyl_quad"]:
    g["clear"]()
    obs = g["fx_" + name]()
    bpy.context.view_layer.update()
    metrics = g["_analyze"](obs)
    bm = bmesh.new()
    for o in obs:
        me = o.data.copy()
        me.transform(o.matrix_world)
        bm.from_mesh(me)
    verts = [list(v.co) for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bad = []
    for v in bm.verts:
        boundary = any(e.is_boundary for e in v.link_edges)
        val = len(v.link_edges)
        if (val >= (5 if boundary else 6)) or any(len(f.verts) != 4 for f in v.link_faces):
            bad.append(v.index)
    out[name] = {"verts": verts, "faces": faces, "bad_verts": bad,
                 "metrics": {k: metrics[k] for k in ("high_valence_frac", "loop_bad_term_per100", "betti0",
                                                     "clean_loop_edge_frac", "loop_pole_term_per100",
                                                     "irregular_vertex_frac")}}
    bm.free()
dst = ROOT / "report" / "final" / "figs" / "fixtures.json"
dst.write_text(json.dumps(out))
print("wrote", dst, {k: v["metrics"] for k, v in out.items()})
