"""T3 modeling helpers for Blender 5.0 (bpy, bmesh, mathutils only).

Prepended to every creator script in the B1+T3 condition as one line (see run_loop.py `helpers:`), so the saved
script stays self-contained. Documented for the model in harness/loop/prompts/t3_helpers_doc.txt; keep the two in
sync. Every helper builds quad topology and returns the bpy object it made or changed.

Nothing here reads anything but the scene the script itself built (no ground truth, no files).
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

__all__ = ["box", "extrude_faces", "inset_faces", "lathe", "sweep", "attach", "union", "mirror", "smooth", "bevel"]


# ---------------------------------------------------------------- internals
def _new_object(name, bm, location=(0, 0, 0)):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.location = Vector(location)
    bpy.context.view_layer.update()
    return obj


def _edit(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    return bm


def _commit(obj, bm):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    bpy.context.view_layer.update()


def _strip_cap(bm, ring):
    """Close a ring of an even number of vertices with quads joining opposite vertices (all quads, 4 valence-3
    poles). Falls back to one n-gon for odd rings."""
    n = len(ring)
    if n < 4 or n % 2:
        return [bm.faces.new(ring)]
    faces = []
    for i in range(n // 2 - 1):
        faces.append(bm.faces.new((ring[i], ring[i + 1], ring[n - 2 - i], ring[n - 1 - i])))
    return faces


def _local_dir(obj, direction):
    d = Vector(direction).normalized()
    return (obj.matrix_world.to_3x3().inverted() @ d).normalized()


def _select_faces(obj, bm, direction, select, tol=0.9):
    d = _local_dir(obj, direction) if direction is not None else None
    mw = obj.matrix_world
    out = []
    for f in bm.faces:
        if d is not None and f.normal.dot(d) < tol:
            continue
        if select is not None and not select(mw @ f.calc_center_median()):
            continue
        out.append(f)
    return out


def _world_verts(obj, limit=4000):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    mw = obj.matrix_world
    vs = [mw @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    if len(vs) > limit:
        step = len(vs) / limit
        vs = [vs[int(i * step)] for i in range(limit)]
    return vs


def _world_bvh(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    ev.to_mesh_clear()
    bm.transform(obj.matrix_world)
    tree = BVHTree.FromBMesh(bm)
    vs = [v.co.copy() for v in bm.verts]
    bm.free()
    return tree, vs


# ---------------------------------------------------------------- primitives built as quad meshes
def box(size=(1, 1, 1), location=(0, 0, 0), segments=(1, 1, 1), name="Box"):
    """Axis-aligned box centered at `location`, `segments` quad divisions per axis (x, y, z)."""
    sx, sy, sz = (float(s) for s in size)
    nx, ny, nz = (max(1, int(n)) for n in segments)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    for axis, n in ((0, nx), (1, ny), (2, nz)):
        if n > 1:
            edges = [e for e in bm.edges
                     if abs((e.verts[0].co - e.verts[1].co).normalized()[axis]) > 0.99]
            bmesh.ops.subdivide_edges(bm, edges=edges, cuts=n - 1, use_grid_fill=True)
    return _new_object(name, bm, location)


def lathe(profile, segments=32, location=(0, 0, 0), name="Lathe", cap_ends=True):
    """Surface of revolution around the object's local Z axis. `profile` = [(radius, z), ...] from bottom to
    top. All quads; ends with radius > 0 are closed with quad caps when cap_ends is True. A radius of 0 at an
    end makes a pointed tip (triangles there)."""
    seg = max(4, int(segments) + (int(segments) % 2))
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        r, z = float(r), float(z)
        if r <= 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z))
                          for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], a[j], b[0]))
            else:
                bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_ends:
        for ring in (rings[0], rings[-1]):
            if len(ring) > 1:
                _strip_cap(bm, ring)
    return _new_object(name, bm, location)


def sweep(points, radius=0.05, radii=None, segments=12, name="Sweep", cap_ends=True):
    """Tube along a polyline of world-space `points` [(x, y, z), ...] with a circular cross-section of
    `radius` (or per-point `radii`, for tapering). All quads, parallel-transport frames (no twisting), quad
    end caps."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        raise ValueError("sweep needs at least 2 points")
    rs = [float(r) for r in radii] if radii is not None else [float(radius)] * len(pts)
    seg = max(4, int(segments) + (int(segments) % 2))
    tangents = []
    for i in range(len(pts)):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
        tangents.append(t.normalized() if t.length > 1e-12 else Vector((0, 0, 1)))
    ref = Vector((0, 0, 1)) if abs(tangents[0].z) < 0.9 else Vector((1, 0, 0))
    n = tangents[0].cross(ref).normalized()
    bm = bmesh.new()
    rings = []
    for i, (p, t) in enumerate(zip(pts, tangents)):
        if i:
            n = (n - t * n.dot(t))
            n = n.normalized() if n.length > 1e-12 else t.orthogonal().normalized()
        b = t.cross(n)
        rings.append([bm.verts.new(p + rs[i] * (math.cos(2 * math.pi * k / seg) * n + math.sin(2 * math.pi * k / seg) * b))
                      for k in range(seg)])
    for a, c in zip(rings, rings[1:]):
        for k in range(seg):
            m = (k + 1) % seg
            bm.faces.new((a[k], a[m], c[m], c[k]))
    if cap_ends:
        _strip_cap(bm, rings[0])
        _strip_cap(bm, rings[-1])
    return _new_object(name, bm)


# ---------------------------------------------------------------- editing (box modeling)
def extrude_faces(obj, direction=(0, 0, 1), distance=1.0, select=None, scale=1.0, individual=False):
    """Extrude the faces of `obj` that face `direction` (world space; None = all faces) and, if given, whose
    world-space center passes `select(center) -> bool`. Moves them `distance` along `direction`, then scales
    the new end faces by `scale` about their center (taper). `individual=True` extrudes each face separately
    (e.g. four legs from four corner faces). Returns obj."""
    bm = _edit(obj)
    faces = _select_faces(obj, bm, direction, select)
    if not faces:
        bm.free()
        print(f"extrude_faces: no faces of {obj.name} matched")
        return obj
    d = _local_dir(obj, direction) if direction is not None else None
    groups = []
    if individual:
        res = bmesh.ops.extrude_discrete_faces(bm, faces=faces)
        groups = [[f] for f in res["faces"]]
    else:
        # like Blender's own extrude: on a closed surface the original faces are removed (otherwise they stay
        # buried inside the extrusion); on an open sheet they're kept as the other side
        closed = all(len(e.link_faces) == 2 for f in faces for e in f.edges)
        res = bmesh.ops.extrude_face_region(bm, geom=faces)
        groups = [[g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]]
        if closed:
            bmesh.ops.delete(bm, geom=faces, context="FACES_ONLY")
    s = obj.matrix_world.to_scale()
    for grp in groups:
        verts = list({v for f in grp for v in f.verts})
        step = d if d is not None else (sum((f.normal for f in grp), Vector()) / len(grp)).normalized()
        local = Vector((step.x * distance / s.x, step.y * distance / s.y, step.z * distance / s.z))
        bmesh.ops.translate(bm, vec=local, verts=verts)
        if scale != 1.0:
            c = sum((v.co for v in verts), Vector()) / len(verts)
            for v in verts:
                v.co = c + (v.co - c) * scale
    _commit(obj, bm)
    return obj


def inset_faces(obj, direction=(0, 0, 1), thickness=0.05, depth=0.0, select=None):
    """Inset the selected faces (same selection as extrude_faces) by `thickness`, optionally pushing the inner
    faces by `depth` (negative = recess). Adds a quad rim; use it before extrude_faces for panels, rims, lids."""
    bm = _edit(obj)
    faces = _select_faces(obj, bm, direction, select)
    if faces:
        bmesh.ops.inset_region(bm, faces=faces, thickness=float(thickness), depth=float(depth), use_even_offset=True)
    else:
        print(f"inset_faces: no faces of {obj.name} matched")
    _commit(obj, bm)
    return obj


# ---------------------------------------------------------------- assembly
def attach(child, parent, direction=(0, 0, -1), gap=0.0):
    """Move `child` along `direction` (world space) until its surface just touches `parent`'s surface, leaving
    `gap`. Fixes floating parts without sinking them into each other. If the two already overlap, the child is
    first backed out along -direction. Returns the distance moved, or None if the child can't reach the parent
    along that direction (then it isn't moved)."""
    bpy.context.view_layer.update()
    d = Vector(direction).normalized()
    tree, pverts = _world_bvh(parent)
    cverts = _world_verts(child)
    if not pverts or not cverts:
        return None
    start = child.matrix_world.translation.copy()
    back = max(c.dot(d) for c in cverts) - min(p.dot(d) for p in pverts)
    pre = max(0.0, back) + 1e-4
    best = None
    for c in cverts:   # child vertices travelling along d onto the parent's surface
        hit = tree.ray_cast(c - d * pre, d)
        if hit[0] is not None and (best is None or hit[3] < best):
            best = hit[3]
    ctree, _ = _world_bvh(child)
    for p in pverts[:4000]:   # parent vertices (spikes, rims) meeting the child's surface
        hit = ctree.ray_cast(p + d * pre, -d)
        if hit[0] is not None and (best is None or hit[3] < best):
            best = hit[3]
    if best is None:
        print(f"attach: {child.name} never reaches {parent.name} along {tuple(d)}; not moved")
        return None
    move = best - pre - float(gap)
    child.matrix_world.translation = start + d * move
    bpy.context.view_layer.update()
    return move


def union(objects, name=None, solver="EXACT"):
    """Boolean-union `objects` into the first one (one closed mesh, no hidden interior faces) and delete the
    rest. The first object's existing modifiers are applied. Returns the merged object."""
    objs = [o for o in objects if o is not None]
    if not objs:
        raise ValueError("union needs at least one object")
    base = objs[0]
    for other in objs[1:]:
        m = base.modifiers.new("t3_union", "BOOLEAN")
        m.operation, m.solver, m.object = "UNION", solver, other
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(base.evaluated_get(dg))
        if len(new.polygons) == 0:   # boolean failed: keep the base unchanged, join the other as a separate part
            bpy.data.meshes.remove(new)
            base.modifiers.remove(m)
            print(f"union: boolean with {other.name} failed; joined without merging")
            bm = _edit(base)
            tmp = bmesh.new()
            tmp.from_mesh(other.data)
            tmp.transform(base.matrix_world.inverted() @ other.matrix_world)
            me = bpy.data.meshes.new("_t3tmp")
            tmp.to_mesh(me)
            tmp.free()
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
            _commit(base, bm)
        else:
            base.modifiers.clear()
            old = base.data
            base.data = new
            if old.users == 0:
                bpy.data.meshes.remove(old)
        bpy.data.objects.remove(other, do_unlink=True)
        bpy.context.view_layer.update()
    if name:
        base.name = name
    return base


# ---------------------------------------------------------------- modifiers
def mirror(obj, axis="X", merge=True):
    """Mirror modifier across the object's local `axis` ('X', 'Y' or 'Z'), merging the seam: model one half."""
    m = obj.modifiers.new("Mirror", "MIRROR")
    m.use_axis = [a in axis.upper() for a in "XYZ"]
    m.use_clip = merge
    m.use_mirror_merge = merge
    return obj


def smooth(obj, levels=2, shade=True):
    """Subdivision Surface (Catmull-Clark) + smooth shading. Works best on a quad cage."""
    m = obj.modifiers.new("Subdivision", "SUBSURF")
    m.levels = m.render_levels = int(levels)
    if shade:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def bevel(obj, width=0.02, segments=2, angle_deg=30.0):
    """Bevel modifier on edges sharper than `angle_deg`: rounds hard edges of manufactured parts."""
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments = float(width), int(segments)
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle_deg)
    return obj
