"""Read-only inspection: scene summary and topology stats (axis-1 metrics + judge text feedback)."""

import bmesh
import bpy
from mathutils import Vector

from . import tool


def _world_bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    if not pts:
        return None
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return {"min": lo, "max": hi, "size": [hi[i] - lo[i] for i in range(3)]}


def _evaluated_bmesh(obj):
    """bmesh of the object *with modifiers applied*, in world space."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(obj.matrix_world)
    ev.to_mesh_clear()
    return bm


def _loose_parts(bm):
    """Count connected components (the 'floating claw' failure mode)."""
    seen, parts = set(), 0
    for v in bm.verts:
        if v.index in seen:
            continue
        parts += 1
        stack = [v]
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in seen:
                    seen.add(nb.index)
                    stack.append(nb)
    return parts


@tool
def mesh_stats(name):
    obj = bpy.data.objects[name]
    if obj.type != "MESH":
        raise ValueError(f"{name} is {obj.type}, not MESH")
    bm = _evaluated_bmesh(obj)
    bm.verts.index_update()
    n_f = len(bm.faces)
    sides = [len(f.verts) for f in bm.faces]
    stats = {
        "name": name,
        "verts": len(bm.verts), "edges": len(bm.edges), "faces": n_f,
        "tris": sum(s == 3 for s in sides), "quads": sum(s == 4 for s in sides),
        "ngons": sum(s > 4 for s in sides),
        "quad_ratio": (sum(s == 4 for s in sides) / n_f) if n_f else 0.0,
        "non_manifold_edges": sum(not e.is_manifold for e in bm.edges),
        "boundary_edges": sum(e.is_boundary for e in bm.edges),
        "loose_parts": _loose_parts(bm),
        "modifiers": [m.type for m in obj.modifiers],
    }
    bm.free()
    return stats


@tool
def scene_summary():
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    objs = []
    for o in bpy.data.objects:
        entry = {"name": o.name, "type": o.type,
                 "parent": o.parent.name if o.parent else None,
                 "location": list(o.location), "dimensions": list(o.dimensions)}
        if o.type == "MESH":
            entry["faces"] = len(o.data.polygons)
            entry["modifiers"] = [m.type for m in o.modifiers]
        objs.append(entry)
    return {"n_objects": len(objs), "n_meshes": len(meshes),
            "bbox": _world_bbox(meshes), "objects": objs}


@tool
def part_report(top_k=30):
    """Part-structure facts for the judge (harness/part_analysis.py): penetrating / floating parts,
    islands, effective part count, plus the top parts by area with centers, sizes and flags."""
    import os
    import sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
    import part_analysis
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        return {"n_parts": 0}
    rep = part_analysis.analyze_parts(meshes, top_k=top_k)
    bb = _world_bbox(meshes)
    rep["bbox_size"] = [round(x, 4) for x in bb["size"]] if bb else None
    return rep
