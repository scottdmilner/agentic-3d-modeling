"""Validation fixtures for harness/mesh_flow.py: meshes with known topology, checked against expected values.

    harness/bin/blender5 --background --factory-startup --python harness/tests/flow_fixtures.py

Exits 1 if any check fails. Each fixture starts from an empty scene.
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mesh_flow import _analyze  # noqa: E402


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def obj_from_bm(bm, name="m"):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def cube(size=1.0, loc=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    bmesh.ops.translate(bm, verts=bm.verts, vec=loc)
    return bm


def fx_cube():
    return [obj_from_bm(cube())]


def fx_subdiv_cube():
    bm = cube()
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=3, use_grid_fill=True)
    return [obj_from_bm(bm)]


def fx_quad_sphere():
    bm = cube()
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=5, use_grid_fill=True)
    for v in bm.verts:
        v.co = v.co.normalized()
    return [obj_from_bm(bm)]


def fx_uv_sphere():
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    return [obj_from_bm(bm)]


def fx_tri_cube():
    bm = cube()
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=3, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return [obj_from_bm(bm)]


def fx_cyl_ngon():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32, radius1=1, radius2=1, depth=2)
    return [obj_from_bm(bm)]


def fx_cyl_fan():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=32, radius1=1, radius2=1, depth=2)
    return [obj_from_bm(bm)]


def fx_torus():
    bpy.ops.mesh.primitive_torus_add(major_segments=24, minor_segments=12)
    return [bpy.context.active_object]


def fx_grid():
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=1.0)
    return [obj_from_bm(bm)]


def fx_unwelded_cube():
    """Cube built from 6 separate quads with duplicated corner vertices (welding should join them)."""
    bm = cube()
    bmesh.ops.split_edges(bm, edges=bm.edges)
    return [obj_from_bm(bm)]


def fx_stacked_table():
    """Box top + 4 separate box legs: 5 parts."""
    obs = [obj_from_bm(cube(1.0))]
    obs[0].scale = (2, 1, 0.1)
    for x in (-0.9, 0.9):
        for y in (-0.4, 0.4):
            o = obj_from_bm(cube(1.0))
            o.scale, o.location = (0.1, 0.1, 1.0), (x, y, -0.55)
            obs.append(o)
    return obs


def fx_extruded_table():
    """One box with 4 legs extruded from the underside: 1 part, all quads."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=5, y_segments=3, size=1.0)
    for v in bm.verts:
        v.co.x *= 2
    ext = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    top = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top, vec=(0, 0, 0.1))
    bm.faces.ensure_lookup_table()
    bottoms = [f for f in bm.faces if f.normal.z < -0.9]
    corners = sorted(bottoms, key=lambda f: -abs(f.calc_center_median().x) - abs(f.calc_center_median().y))[:4]
    for f in corners:
        r = bmesh.ops.extrude_discrete_faces(bm, faces=[f])
        bmesh.ops.translate(bm, verts=list(r["faces"][0].verts), vec=(0, 0, -1.0))
    bm.normal_update()
    return [obj_from_bm(bm)]


def fx_cube_subsurf():
    o = obj_from_bm(cube())
    o.modifiers.new("ss", "SUBSURF").levels = 2
    return [o]


def fx_half_cube_mirror():
    """Open half box (x <= 0) + Mirror X with merge: should evaluate to a closed 10-face box."""
    bm = cube()
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_outer=True)
    o = obj_from_bm(bm)
    m = o.modifiers.new("mir", "MIRROR")
    m.use_clip = True
    m.use_mirror_merge = True
    return [o]


CHECKS = []


def check(name, cond, detail):
    CHECKS.append((name, bool(cond), detail))


results = {}
for name, fx in [(n, f) for n, f in list(globals().items()) if n.startswith("fx_")]:
    clear()
    obs = fx()
    bpy.context.view_layer.update()
    results[name[3:]] = r = _analyze(obs)
    print(f"{name[3:]:16s} " + " ".join(f"{k}={(round(v, 3) if isinstance(v, float) else v)}" for k, v in r.items()
                                      if k not in ("status",)))

R = results
b = lambda r: (r["betti0"], r["betti1"], r["betti2"])  # noqa: E731
check("cube betti", b(R["cube"]) == (1, 0, 1), b(R["cube"]))
check("cube: no high valence, no bad terminations", R["cube"]["high_valence_frac"] == 0 and R["cube"]["loop_bad_term_per100"] == 0, "")
check("subdiv cube: closed loops dominate", R["subdiv_cube"]["closed_loop_edge_frac"] > 0.5, R["subdiv_cube"]["closed_loop_edge_frac"])
check("quad sphere beats UV sphere on high valence", R["quad_sphere"]["high_valence_frac"] < R["uv_sphere"]["high_valence_frac"],
      (R["quad_sphere"]["high_valence_frac"], R["uv_sphere"]["high_valence_frac"]))
check("quad sphere beats UV sphere on bad terminations", R["quad_sphere"]["loop_bad_term_per100"] < R["uv_sphere"]["loop_bad_term_per100"], "")
check("triangulated cube is worse than quad cube (valence)", R["tri_cube"]["high_valence_frac"] > R["subdiv_cube"]["high_valence_frac"], "")
check("triangulated cube is worse than quad cube (loops)", R["tri_cube"]["loop_bad_term_per100"] > 50 > R["subdiv_cube"]["loop_bad_term_per100"], "")
check("tri-fan caps have high valence, n-gon caps don't", R["cyl_fan"]["high_valence_frac"] > 0 == R["cyl_ngon"]["high_valence_frac"],
      (R["cyl_fan"]["high_valence_frac"], R["cyl_ngon"]["high_valence_frac"]))
check("n-gon caps terminate loops badly", R["cyl_ngon"]["loop_bad_term_per100"] > 0, R["cyl_ngon"]["loop_bad_term_per100"])
check("torus betti (1,2,1)", b(R["torus"]) == (1, 2, 1), b(R["torus"]))
check("torus: all loops closed, all regular", R["torus"]["closed_loop_edge_frac"] > 0.99 and R["torus"]["irregular_vertex_frac"] == 0, "")
check("torus: smooth flow", R["torus"]["loop_turn_deg"] < 20, R["torus"]["loop_turn_deg"])
check("open grid betti (1,0,0)", b(R["grid"]) == (1, 0, 0), b(R["grid"]))
check("open grid: regular and clean", R["grid"]["irregular_vertex_frac"] == 0 and R["grid"]["clean_loop_edge_frac"] > 0.99, "")
check("unwelded cube welds to betti (1,0,1)", b(R["unwelded_cube"]) == (1, 0, 1), b(R["unwelded_cube"]))
check("unwelded cube: valence as for a welded cube", R["unwelded_cube"]["irregular_vertex_frac"] == 1.0, R["unwelded_cube"]["irregular_vertex_frac"])
check("stacked table has 5 parts", R["stacked_table"]["betti0"] == 5, R["stacked_table"]["betti0"])
check("extruded table is one closed part", b(R["extruded_table"]) == (1, 0, 1), b(R["extruded_table"]))
check("subsurf is switched off (same as cube)", R["cube_subsurf"]["modeled_faces"] == 6, R["cube_subsurf"]["modeled_faces"])
check("mirror modifier stays on (full cube)", R["half_cube_mirror"]["modeled_faces"] == 10 and b(R["half_cube_mirror"]) == (1, 0, 1),
      (R["half_cube_mirror"]["modeled_faces"], b(R["half_cube_mirror"])))

fails = [c for c in CHECKS if not c[1]]
for n, ok, d in CHECKS:
    print(("PASS " if ok else "FAIL ") + n + ("" if ok else f"  -> {d}"))
print(f"{len(CHECKS) - len(fails)}/{len(CHECKS)} checks passed")
sys.exit(1 if fails else 0)
