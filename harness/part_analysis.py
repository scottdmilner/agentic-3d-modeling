"""Part-structure analysis, run inside Blender (bpy + mathutils only).

Detects "stacked primitives": pieces that pass into each other or float, as opposed to
one continuous modeled surface or legitimately separate pieces that just touch.

A *part* is a connected component of an evaluated mesh (modifiers applied, world space),
pooled across all mesh objects, so a join or separate objects give the same result.

Main signals (all scale-invariant; tolerances are fractions of the scene bbox diagonal):
  penetrating_part_frac  share of analyzed parts in a penetration pair. A pair counts when
                         >= PEN_MIN_FRAC of A's surface samples lie inside closed part B,
                         deeper than DEPTH_TOL
  buried_area_frac       share of total surface area hidden inside other closed parts
  intersecting_part_frac share of parts whose triangles cross another part's (BVH overlap);
                         also catches open (non-closed) parts
  floating_parts         analyzed parts farther than TOUCH_TOL from every other part
  floating_area_frac     their area share (tiny debris weighs little)
  n_islands              connected groups once touching parts are linked (1 = all connected)
Context:
  eff_parts              1 / sum(p_i^2), p_i = area share; many tiny bits don't inflate it
  largest_part_share     area share of the biggest part
  n_part_types           distinct (verts, faces, ~10% area bin) signatures; repeated
                         leaves/bristles collapse to one type
  self_intersect_face_frac  faces of a single part crossing non-adjacent faces of that part

Usage (in Blender):  from part_analysis import analyze_parts; analyze_parts(mesh_objects)
"""

import math
import random

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MAX_PARTS = 500          # pairwise analysis on the largest parts by area
SAMPLES = 128            # surface samples per part for inside tests
PEN_MIN_FRAC = 0.02      # >= 2% of A's samples inside B (at 128 samples: >= 3 points)
DEPTH_TOL = 0.002        # x diag: a sample must be this far inside B to count
TOUCH_TOL = 0.01         # x diag: parts closer than this are "touching"
MAX_CANDIDATES = 64      # neighbours tested per part (largest first)
SELF_MAX_FACES = 20000   # skip self-intersection check above this
PROBE_CAP = 2048         # edge probe points per part for the touching test
RAY_DIRS = [Vector(d).normalized() for d in ((0.577, 0.578, 0.5771), (-0.62, 0.31, 0.72), (0.27, -0.83, 0.49))]


def _parts_from_object(obj, dg):
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    ev.to_mesh_clear()
    bm.transform(obj.matrix_world)
    bm.verts.index_update()
    comp = [-1] * len(bm.verts)
    n = 0
    for v in bm.verts:
        if comp[v.index] != -1:
            continue
        comp[v.index] = n
        stack = [v]
        while stack:
            cur = stack.pop()
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if comp[nb.index] == -1:
                    comp[nb.index] = n
                    stack.append(nb)
        n += 1
    parts = [{"obj": obj.name, "vmap": {}, "verts": [], "polys": [], "open": False} for _ in range(n)]
    for f in bm.faces:
        p = parts[comp[f.verts[0].index]]
        loc = []
        for v in f.verts:
            li = p["vmap"].get(v.index)
            if li is None:
                li = p["vmap"][v.index] = len(p["verts"])
                p["verts"].append(v.co.copy())
            loc.append(li)
        p["polys"].append(loc)
    for e in bm.edges:
        if e.is_boundary or not e.is_manifold:
            parts[comp[e.verts[0].index]]["open"] = True
    bm.free()
    out = []
    for p in parts:
        if not p["polys"]:
            continue  # loose verts / wire edges
        tris, areas = [], []
        for poly in p["polys"]:
            a = p["verts"][poly[0]]
            for i in range(1, len(poly) - 1):
                b, c = p["verts"][poly[i]], p["verts"][poly[i + 1]]
                tris.append((a, b, c))
                areas.append(((b - a).cross(c - a)).length / 2)
        xs, ys, zs = zip(*p["verts"])
        out.append({"obj": p["obj"], "verts": p["verts"], "polys": p["polys"], "tris": tris,
                    "tri_areas": areas, "area": sum(areas), "closed": not p["open"],
                    "nverts": len(p["verts"]), "nfaces": len(p["polys"]),
                    "lo": Vector((min(xs), min(ys), min(zs))), "hi": Vector((max(xs), max(ys), max(zs)))})
    return out


def _bbox_overlap(a, b, pad=0.0):
    return all(a["lo"][i] - pad <= b["hi"][i] and b["lo"][i] - pad <= a["hi"][i] for i in range(3))


def _in_bbox(p, part):
    return all(part["lo"][i] <= p[i] <= part["hi"][i] for i in range(3))


def _inside(tree, p, step):
    """Majority vote of ray-parity tests over 3 directions (robust to grazing hits)."""
    votes = 0
    for d in RAY_DIRS:
        loc, hits = p, 0
        for _ in range(64):
            hit = tree.ray_cast(loc, d)[0]
            if hit is None:
                break
            hits += 1
            loc = hit + d * step
        votes += hits % 2
    return votes >= 2


def _sample_surface(part, k, rng):
    if not part["tris"] or part["area"] <= 0:
        return []
    idx = rng.choices(range(len(part["tris"])), weights=part["tri_areas"], k=k)
    pts = []
    for i in idx:
        a, b, c = part["tris"][i]
        r1, r2 = rng.random(), rng.random()
        if r1 + r2 > 1:
            r1, r2 = 1 - r1, 1 - r2
        pts.append(a + (b - a) * r1 + (c - a) * r2)
    return pts


def _edge_probes(part, spacing, cap, rng):
    """Points spaced along every edge, so line contacts (a leaf edge on a stem) are found."""
    if "probes" in part:
        return part["probes"]
    edges = {tuple(sorted((poly[k], poly[(k + 1) % len(poly)]))) for poly in part["polys"] for k in range(len(poly))}
    pts = []
    for i, j in edges:
        a, b = part["verts"][i], part["verts"][j]
        m = max(1, int((b - a).length / spacing))
        pts.extend(a + (b - a) * (t / m) for t in range(m + 1))
    if len(pts) > cap:
        pts = rng.sample(pts, cap)
    part["probes"] = pts + part["samples"]
    return part["probes"]


def analyze_parts(objects=None, max_parts=MAX_PARTS, samples=SAMPLES, seed=0, top_k=30):
    objects = objects if objects is not None else [o for o in bpy.context.scene.objects if o.type == "MESH"]
    dg = bpy.context.evaluated_depsgraph_get()
    parts = [p for o in objects for p in _parts_from_object(o, dg)]
    if not parts:
        return {"n_parts": 0}
    if sum(p["area"] for p in parts) <= 0:   # collapsed geometry (all faces zero-area): nothing to analyze
        return {"n_parts": 0, "degenerate": "zero_area", "n_raw_parts": len(parts)}
    rng = random.Random(seed)
    total_area = sum(p["area"] for p in parts) or 1.0
    lo = Vector([min(p["lo"][i] for p in parts) for i in range(3)])
    hi = Vector([max(p["hi"][i] for p in parts) for i in range(3)])
    diag = (hi - lo).length or 1.0
    depth_tol, touch_tol, step = DEPTH_TOL * diag, TOUCH_TOL * diag, 1e-6 * diag

    # context metrics over *all* parts
    shares = [p["area"] / total_area for p in parts]
    sigs = {(p["nverts"], p["nfaces"], round(math.log(max(p["area"], 1e-12)) / math.log(1.1))) for p in parts}

    # pairwise analysis on the largest parts
    parts.sort(key=lambda p: -p["area"])
    kept = parts[:max_parts]
    kept_area = sum(p["area"] for p in kept) or 1.0
    for p in kept:
        p["tree"] = BVHTree.FromPolygons(p["verts"], p["polys"], epsilon=0.0)
        p["samples"] = _sample_surface(p, samples, rng)
    n = len(kept)
    touching = [set() for _ in range(n)]
    intersecting = [False] * n
    pen_pairs = set()
    buried = [0] * n            # samples of i inside some other closed part
    candidates_capped = 0

    for i, a in enumerate(kept):
        cands = [j for j in range(n) if j != i and _bbox_overlap(a, kept[j], touch_tol)]
        if len(cands) > MAX_CANDIDATES:
            candidates_capped += 1
            cands = cands[:MAX_CANDIDATES]  # kept is area-sorted -> largest neighbours first
        inside_any = [False] * len(a["samples"])
        for j in cands:
            b = kept[j]
            strict = _bbox_overlap(a, b)
            if j > i and strict and a["tree"].overlap(b["tree"]):
                intersecting[i] = intersecting[j] = True
                touching[i].add(j)
                touching[j].add(i)
            if j not in touching[i]:
                probe = _edge_probes(a, touch_tol / 2, PROBE_CAP, rng)
                if any(b["tree"].find_nearest(q, touch_tol)[0] is not None for q in probe):
                    touching[i].add(j)
                    touching[j].add(i)
            if strict and b["closed"]:
                hits = 0
                for s, q in enumerate(a["samples"]):
                    if _in_bbox(q, b) and _inside(b["tree"], q, step):
                        nearest = b["tree"].find_nearest(q)
                        if nearest[3] is not None and nearest[3] > depth_tol:
                            hits += 1
                            inside_any[s] = True
                if a["samples"] and hits / len(a["samples"]) >= PEN_MIN_FRAC:
                    pen_pairs.add((i, j))
        buried[i] = sum(inside_any)

    pen_parts = {k for pr in pen_pairs for k in pr}
    floating = [i for i in range(n) if n > 1 and not touching[i]]
    # islands = connected components of the touching graph
    island_of, islands = [-1] * n, []
    for s0 in range(n):
        if island_of[s0] != -1:
            continue
        stack, members = [s0], []
        island_of[s0] = len(islands)
        while stack:
            c = stack.pop()
            members.append(c)
            for nb in touching[c]:
                if island_of[nb] == -1:
                    island_of[nb] = len(islands)
                    stack.append(nb)
        islands.append(members)
    island_areas = sorted((sum(kept[m]["area"] for m in isl) for isl in islands), reverse=True)

    # self-intersection inside a single part (catches joined-but-unmerged shells)
    self_faces = self_total = self_checked = 0
    for p in kept:
        if p["nfaces"] > SELF_MAX_FACES:
            continue
        self_checked += 1
        self_total += p["nfaces"]
        bad = set()
        for f1, f2 in p["tree"].overlap(p["tree"]):
            if f1 != f2 and not set(p["polys"][f1]) & set(p["polys"][f2]):
                bad.update((f1, f2))
        self_faces += len(bad)

    buried_area = sum(kept[i]["area"] * buried[i] / len(kept[i]["samples"]) for i in range(n) if kept[i]["samples"])
    per_part = [{"rank": i, "obj": p["obj"], "area_share": round(p["area"] / total_area, 4),
                 "closed": p["closed"], "faces": p["nfaces"],
                 "center": [round(c, 4) for c in (p["lo"] + p["hi"]) / 2],
                 "buried_frac": round(buried[i] / len(p["samples"]), 3) if p["samples"] else None,
                 "penetrates": sorted(j for (a_, j) in pen_pairs if a_ == i),
                 "intersecting": intersecting[i], "floating": i in floating, "island": island_of[i]}
                for i, p in enumerate(kept[:top_k])]
    return {
        "n_parts": len(parts), "n_parts_analyzed": n, "truncated": len(parts) > n,
        "analyzed_area_share": round(kept_area / total_area, 4),
        "eff_parts": round(1 / sum(s * s for s in shares), 3),
        "largest_part_share": round(max(shares), 4), "n_part_types": len(sigs),
        "closed_part_frac": round(sum(p["closed"] for p in parts) / len(parts), 4),
        "penetrating_part_frac": round(len(pen_parts) / n, 4),
        "penetrating_area_frac": round(sum(kept[i]["area"] for i in pen_parts) / kept_area, 4),
        "n_penetration_pairs": len(pen_pairs),
        "buried_area_frac": round(buried_area / kept_area, 4),
        "intersecting_part_frac": round(sum(intersecting) / n, 4),
        "floating_parts": len(floating),
        "floating_area_frac": round(sum(kept[i]["area"] for i in floating) / kept_area, 4),
        "n_islands": len(islands), "largest_island_share": round(island_areas[0] / kept_area, 4),
        "self_intersect_face_frac": round(self_faces / self_total, 4) if self_total else None,
        "self_checked_parts": self_checked, "candidates_capped_parts": candidates_capped,
        "diag": round(diag, 4), "per_part_top": per_part,
    }
