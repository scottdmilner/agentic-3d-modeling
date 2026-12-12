"""Renders for the primitive-vs-box-modeling figure (run inside Blender; make_box_modeling_fig.py drives it).

    harness/bin/blender5 -b --factory-startup --python report/final/box_modeling_fig_blender.py

Illustrative only: no run data. Every box-modeled shape is built with the T3 helpers the agent gets
(harness/loop/helpers/t3_helpers.py, exec'd unchanged), and the primitive chair with the bpy.ops primitive calls
agents typically write. Workbench clay, mesh edges drawn as a wireframe overlay; orange = faces selected for /
created by the operation (detected by comparing face centers before and after the helper call).
Writes report/final/figs/box_modeling/*.png and meta.json (part_analysis numbers + 2D label anchors).
"""
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "report" / "final" / "figs" / "box_modeling"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "harness"))
import part_analysis  # noqa: E402

H = {}
exec(compile((ROOT / "harness/loop/helpers/t3_helpers.py").read_text(), "t3_helpers.py", "exec"), H)
box, lathe, sweep = H["box"], H["lathe"], H["sweep"]
extrude_faces, inset_faces, union = H["extrude_faces"], H["inset_faces"], H["union"]

GRAY = (0.80, 0.80, 0.78, 1)
ACCENT = (1.00, 0.50, 0.12, 1)
WIRE = (0.06, 0.06, 0.06, 1)
PART_COLORS = [(0.36, 0.60, 0.85, 1), (0.90, 0.45, 0.40, 1), (0.45, 0.75, 0.50, 1), (0.95, 0.75, 0.30, 1),
               (0.65, 0.50, 0.80, 1), (0.40, 0.75, 0.78, 1), (0.85, 0.55, 0.70, 1), (0.60, 0.60, 0.60, 1)]
RES = 900
META = {}


def mat(name, color):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = color
    return m


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for c in list(bpy.data.curves):
        bpy.data.curves.remove(c)


def centers(obj):
    mw = obj.matrix_world
    return {tuple(round(x, 4) for x in (mw @ p.center)) for p in obj.data.polygons}


def paint(obj, color=GRAY, accent_if=None):
    """Material slot 0 = color, slot 1 = accent; faces where accent_if(world_center, world_normal) go orange."""
    me = obj.data
    me.materials.clear()
    me.materials.append(mat(f"c{color}", color))
    me.materials.append(mat("accent", ACCENT))
    mw = obj.matrix_world
    nm = mw.to_3x3().inverted().transposed()
    for p in me.polygons:
        c = mw @ p.center
        p.material_index = 1 if accent_if and accent_if(c, (nm @ p.normal).normalized()) else 0


def mark_new(obj, before):
    paint(obj, accent_if=lambda c, n: tuple(round(x, 4) for x in c) not in before)


def mark_selected(obj, direction, select=None):
    d = Vector(direction).normalized()
    paint(obj, accent_if=lambda c, n: n.dot(d) > 0.9 and (select is None or select(c)))


def wire_overlay(extent):
    for o in [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.get("_wire")]:
        me = o.data.copy()
        me.materials.clear()
        me.materials.append(mat("wire", WIRE))
        w = bpy.data.objects.new(f"wire_{o.name}", me)
        w["_wire"] = True
        bpy.context.scene.collection.objects.link(w)
        w.matrix_world = o.matrix_world.copy()
        m = w.modifiers.new("w", "WIREFRAME")
        m.thickness, m.use_relative_offset, m.use_even_offset, m.use_replace = extent * 0.004, False, True, True


def bounds():
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects
           if o.type in ("MESH", "CURVE") and not o.get("_wire") for c in o.evaluated_get(dg).bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def frame(az=-35, el=24, pad=1.12):
    lo, hi = bounds()
    return {"center": tuple((lo + hi) / 2), "radius": (hi - lo).length / 2 * pad, "az": az, "el": el}


def render(name, fr, xray=False, wire=True, anchors=None):
    sc = bpy.context.scene
    center, r = Vector(fr["center"]), fr["radius"]
    if wire:
        wire_overlay(r)
    cd = bpy.data.cameras.new("cam")
    cd.lens = 50
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    az, el = math.radians(fr["az"]), math.radians(fr["el"])
    # azimuth measured from the front (-Y) toward +X
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    fov = 2 * math.atan(cd.sensor_width / 2 / cd.lens)
    cam.location = center + d * (r / math.sin(fov / 2))
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.display.render_aa = "16"
    sc.view_settings.view_transform = "Standard"
    sh = sc.display.shading
    sh.light, sh.studio_light = "STUDIO", "Default"
    sh.color_type = "MATERIAL"
    sh.show_cavity, sh.cavity_type = True, "WORLD"
    sh.show_shadows = False
    sh.show_object_outline = False
    sh.show_xray, sh.xray_alpha = xray, 0.55
    sh.show_specular_highlight = False
    sc.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    if anchors:
        bpy.context.view_layer.update()
        META.setdefault("anchors", {})[name] = {
            k: [round(v.x, 4), round(1 - v.y, 4)] for k, v in
            ((k, world_to_camera_view(sc, cam, Vector(p))) for k, p in anchors.items())}
    bpy.data.objects.remove(cam, do_unlink=True)
    for o in [o for o in sc.objects if o.get("_wire")]:
        bpy.data.objects.remove(o, do_unlink=True)


def parts(name):
    a = part_analysis.analyze_parts([o for o in bpy.context.scene.objects if o.type == "MESH"])
    META.setdefault("parts", {})[name] = {k: a.get(k) for k in
                                          ("n_parts", "floating_parts", "n_penetration_pairs", "n_islands")}


# ------------------------------------------------------------------ (a) primitive chair, agent style
def prim_chair():
    clear()
    objs = []

    def cube(loc, scl):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, scale=scl)
        objs.append(bpy.context.object)

    def cyl(loc, r, h):
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=h, location=loc)
        objs.append(bpy.context.object)

    cube((0, 0, 0.47), (0.50, 0.46, 0.06))                       # seat
    for x in (-0.21, 0.21):
        for y in (-0.19, 0.19):
            cyl((x, y, 0.25), 0.028, 0.50)                       # legs: tops buried in / poking through the seat
    cube((0, 0.205, 0.83), (0.48, 0.05, 0.30))                   # backrest, hovering above the seat
    cyl((-0.20, 0.205, 0.66), 0.022, 0.20)                       # back posts, sunk into the backrest
    cyl((0.20, 0.205, 0.66), 0.022, 0.20)
    bpy.context.view_layer.update()
    for i, o in enumerate(objs):
        paint(o, PART_COLORS[i % len(PART_COLORS)])
    parts("prim_chair")
    fr = frame()
    render("prim_chair", fr, anchors={"floating": (-0.20, 0.205, 0.53), "penetrating": (-0.21, -0.19, 0.50),
                                      "buried": (0.20, 0.205, 0.70)})
    return fr


# ------------------------------------------------------------------ (b) the same chair, box-modeled from one box
def box_chair(fr):
    clear()
    seat = box((0.50, 0.46, 0.06), (0, 0, 0.47), segments=(5, 5, 1), name="Chair")
    # legs: the four bottom corner faces, extruded down individually and tapered
    extrude_faces(seat, (0, 0, -1), 0.44, select=lambda c: abs(c.x) > 0.19 and abs(c.y) > 0.17,
                  individual=True, scale=0.75)
    # back: the rear row of top faces extruded up as one region
    extrude_faces(seat, (0, 0, 1), 0.44, select=lambda c: c.y > 0.17)
    paint(seat)
    parts("box_chair")
    render("box_chair", fr)


# ------------------------------------------------------------------ operations: before / after pairs
def op_extrude():
    clear()
    sel = lambda c: c.y > 0.15  # noqa: E731
    o = box((0.9, 0.6, 0.12), (0, 0, 0), segments=(4, 4, 1))
    before = centers(o)
    extrude_faces(o, (0, 0, 1), 0.55, select=sel)
    mark_new(o, before)
    fr = frame()
    render("op_extrude_after", fr)
    clear()
    o = box((0.9, 0.6, 0.12), (0, 0, 0), segments=(4, 4, 1))
    mark_selected(o, (0, 0, 1), sel)
    render("op_extrude_before", fr)


def op_inset():
    clear()
    o = box((0.8, 0.8, 0.45), (0, 0, 0), segments=(1, 1, 1))
    before = centers(o)
    inset_faces(o, (0, 0, 1), thickness=0.1, depth=-0.25)
    mark_new(o, before)
    fr = frame(el=38)
    render("op_inset_after", fr)
    clear()
    o = box((0.8, 0.8, 0.45), (0, 0, 0), segments=(1, 1, 1))
    mark_selected(o, (0, 0, 1))
    render("op_inset_before", fr)


SWEEP_PTS = [(-0.5, 0, 0), (-0.32, 0, 0.32), (-0.05, 0, 0.5), (0.25, 0, 0.42), (0.45, 0, 0.18), (0.55, 0, -0.05)]
SWEEP_R = [0.10, 0.09, 0.08, 0.065, 0.05, 0.035]


def op_sweep():
    clear()
    o = sweep(SWEEP_PTS, radii=SWEEP_R, segments=12)
    paint(o, accent_if=lambda c, n: True)
    fr = frame(az=-20, el=18)
    render("op_sweep_after", fr)
    clear()
    cu = bpy.data.curves.new("path", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(len(SWEEP_PTS) - 1)
    for p, xyz in zip(sp.points, SWEEP_PTS):
        p.co = (*xyz, 1)
    cu.bevel_depth = 0.008
    po = bpy.data.objects.new("path", cu)
    bpy.context.scene.collection.objects.link(po)
    cu.materials.append(mat("wire", WIRE))
    for i, (xyz, r) in enumerate(zip(SWEEP_PTS, SWEEP_R)):   # profile radius at each point, as a ring
        t = (Vector(SWEEP_PTS[min(i + 1, len(SWEEP_PTS) - 1)]) - Vector(SWEEP_PTS[max(i - 1, 0)])).normalized()
        bpy.ops.mesh.primitive_torus_add(location=xyz, major_radius=r, minor_radius=0.006,
                                         major_segments=32, minor_segments=6)
        ring = bpy.context.object
        ring.rotation_euler = t.to_track_quat("Z", "Y").to_euler()
        paint(ring, ACCENT)
    render("op_sweep_before", fr, wire=False)


def mug_parts():
    body = lathe([(0.22, 0.0), (0.24, 0.30), (0.24, 0.62)], segments=24, location=(0, 0, 0), name="Body")
    handle = sweep([(0.18, 0, 0.50), (0.36, 0, 0.52), (0.42, 0, 0.32), (0.36, 0, 0.14), (0.18, 0, 0.12)],
                   radius=0.035, segments=10, name="Handle")
    return body, handle


def op_union():
    clear()
    body, handle = mug_parts()
    paint(body)
    paint(handle, PART_COLORS[0])
    fr = frame(az=-25, el=18)
    render("op_union_before", fr, xray=True)
    clear()
    body, handle = mug_parts()
    m = union([body, handle], name="Mug")
    paint(m)   # one closed mesh: a single color
    render("op_union_after", fr)


def main():
    fr = prim_chair()
    box_chair(fr)
    op_extrude()
    op_inset()
    op_sweep()
    op_union()
    (OUT / "meta.json").write_text(json.dumps(META, indent=1))
    print("META", json.dumps(META))


main()
