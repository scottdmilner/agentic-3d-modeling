"""Feedback renders for the judge (axis 2). Every call leaves the scene exactly as it found it.

render_views(out_dir, shading, views, overlays, aovs, resolution, samples, layout)

  views     turntable4        4 perspective views at azimuth 45/135/225/315 (= 3DCodeBench Image_0X5)
            ortho3            orthographic front (-Y), side (+X), top (+Z), each framed tightly
            turntable4+ortho3
  shading   cycles_default    *exact* copy of 3DCodeBench core/render.py's rig: fixed 1200/400/600 W area
                              lights, dark world, gray default material for unmaterialed meshes,
                              transparent film. The axis-2 baseline (= what upstream VF shows the model)
            clay              Workbench studio light + cavity (creases / panel lines)
            matcap            Workbench matcap
            flat_contrast     Workbench flat + object outlines
            part_ids          each connected part (pooled across objects, ranked by area like
                              part_analysis) gets a distinct color; writes part_legend.json with
                              floating / penetration flags. Pairs with part-level text feedback
  overlays  wireframe         evaluated-mesh edges drawn over the chosen shading
            cage_wireframe    pre-modifier cage edges (what the script modeled)
  aovs      normal            camera-space normals as RGB (n*0.5+0.5), unlit
            depth             normalized view depth, near = bright
            silhouette        white object on black
  layout    separate | contact_sheet (also writes one labeled grid image per call)
  framing   centered (default) | upstream: reproduce core/render.py's recentering quirk (only root
            meshes are moved, so meshes parented to an Empty render off-center; 76/212 published
            Gemini 3.5 Flash scripts parent). Use upstream only to replicate B0 feedback exactly.
"""

import colorsys
import json
import math
import os
import sys

import bpy
from mathutils import Vector

from . import tool

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))  # harness/
import part_analysis  # noqa: E402

_RIG_TAG = "_fb_rig"   # every object/datablock we add carries this, so cleanup is exact
TURNTABLE4 = (45, 135, 225, 315)
SHADINGS = ("cycles_default", "clay", "matcap", "flat_contrast", "part_ids")
OVERLAYS = ("wireframe", "cage_wireframe")
AOVS = ("normal", "depth", "silhouette")
MAX_PART_COLORS = 64
PART_REST_COLOR = (0.35, 0.35, 0.35, 1.0)


# ---------------------------------------------------------------- scene state

def _user_meshes():
    return [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.get(_RIG_TAG)]


def _bounds(meshes):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


class _SceneGuard:
    """Snapshot the scene settings we touch, restore them and delete everything tagged on exit."""

    ATTRS = ["render.engine", "render.resolution_x", "render.resolution_y", "render.resolution_percentage",
             "render.film_transparent", "render.filepath", "render.image_settings.file_format",
             "render.image_settings.color_mode", "view_settings.view_transform", "view_settings.look",
             "display.shading.light", "display.shading.color_type", "display.shading.single_color",
             "display.shading.show_cavity", "display.shading.cavity_type", "display.shading.show_object_outline",
             "display.shading.studio_light", "cycles.samples", "cycles.use_denoising", "cycles.device",
             "cycles.pixel_filter_width"]

    def __enter__(self):
        sc = bpy.context.scene
        self.saved = {}
        for a in self.ATTRS:
            try:
                self.saved[a] = _getattr_path(sc, a)
            except AttributeError:
                pass
        self.camera, self.world = sc.camera, sc.world
        self.override = bpy.context.view_layer.material_override
        self.hidden = {o.name: o.hide_render for o in _user_meshes()}
        self.added_mats = []   # (mesh data, material) appended to unmaterialed meshes
        return self

    def __exit__(self, *exc):
        sc = bpy.context.scene
        for a, v in self.saved.items():
            try:
                _setattr_path(sc, a, v)
            except (AttributeError, TypeError, ValueError):
                pass
        sc.camera, sc.world = self.camera, self.world
        bpy.context.view_layer.material_override = self.override
        for name, h in self.hidden.items():
            if name in bpy.data.objects:
                bpy.data.objects[name].hide_render = h
        for me, mat in self.added_mats:
            idx = me.materials.find(mat.name)
            if idx >= 0:
                me.materials.pop(index=idx)
        for o in [o for o in bpy.data.objects if o.get(_RIG_TAG)]:
            bpy.data.objects.remove(o, do_unlink=True)
        for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.worlds):
            for d in [d for d in coll if d.get(_RIG_TAG)]:
                coll.remove(d)


def _getattr_path(obj, path):
    for p in path.split("."):
        obj = getattr(obj, p)
    return obj


def _setattr_path(obj, path, value):
    *head, last = path.split(".")
    for p in head:
        obj = getattr(obj, p)
    setattr(obj, last, value)


def _tag(datablock):
    datablock[_RIG_TAG] = True
    return datablock


def _add_obj(name, data):
    o = _tag(bpy.data.objects.new(name, data))
    bpy.context.scene.collection.objects.link(o)
    return o


def _emission_material(name, color=(1, 1, 1, 1)):
    mat = _tag(bpy.data.materials.new(name))
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    em.inputs["Color"].default_value = color
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat, nt, em


# ---------------------------------------------------------------- cameras

def _camera_views(views, lo, hi, center=None):
    """[(name, location, target, ortho_scale or None)]; turntable math = upstream core/render.py."""
    center = (lo + hi) / 2 if center is None else center
    size = hi - lo
    extent = max(size) or 1.0
    out = []
    if "turntable4" in views:
        r, h = extent * 1.8, extent * 0.6
        for az in TURNTABLE4:
            a = math.radians(az)
            out.append((f"az{az:03d}", center + Vector((r * math.cos(a), r * math.sin(a), h)), center, None))
    if "ortho3" in views:
        d = extent * 3
        pad = 1.12
        out += [("front", center + Vector((0, -d, 0)), center, max(size.x, size.z) * pad or 1.0),
                ("side", center + Vector((d, 0, 0)), center, max(size.y, size.z) * pad or 1.0),
                ("top", center + Vector((0, 0, d)), center, max(size.x, size.y) * pad or 1.0)]
    if not out:
        raise ValueError(f"unknown views {views!r}")
    return out, extent


def _aim(cam, loc, target, ortho_scale, extent):
    cam.location = loc
    up = "Y"
    if abs((target - loc).normalized().z) > 0.999:   # top view: avoid degenerate track
        cam.rotation_euler = (0, 0, 0)
    else:
        cam.rotation_euler = (target - loc).to_track_quat("-Z", up).to_euler()
    cam.data.type = "ORTHO" if ortho_scale else "PERSP"
    if ortho_scale:
        cam.data.ortho_scale = ortho_scale
    cam.data.clip_start = extent * 0.01
    cam.data.clip_end = extent * 25


# ---------------------------------------------------------------- shading setups

def _setup_cycles_default(guard, meshes, center, extent, samples):
    """Verbatim port of 3DCodeBench core/render.py _setup_scene (minus recentering, which we do
    by offsetting the rig instead of moving the user's objects)."""
    sc = bpy.context.scene
    w = _tag(bpy.data.worlds.new("fb_world"))
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    bg, out = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
    bg.inputs[0].default_value = (0.012, 0.013, 0.021, 1)
    bg.inputs[1].default_value = 1.0
    nt.links.new(bg.outputs[0], out.inputs[0])
    sc.world = w
    cam_r, cam_h = extent * 1.8, extent * 0.6
    for name, loc, energy, sz in (("Key", (cam_r * 0.9, -cam_r * 0.7, cam_h * 1.7), 1200, 0.9),
                                  ("Fill", (-cam_r * 0.6, -cam_r * 0.4, cam_h), 400, 1.2),
                                  ("Rim", (0, cam_r * 0.9, cam_h * 1.3), 600, 0.7)):
        data = _tag(bpy.data.lights.new(f"fb_{name}", "AREA"))
        data.energy, data.size = energy, extent * sz
        lt = _add_obj(f"fb_{name}", data)
        lt.location = center + Vector(loc)
        lt.rotation_euler = (center - lt.location).to_track_quat("-Z", "Y").to_euler()
    mat = _tag(bpy.data.materials.new("fb_eval_default"))
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.72, 0.72, 0.75, 1)
        bsdf.inputs["Roughness"].default_value = 0.65
    for o in meshes:
        if not o.data.materials:
            o.data.materials.append(mat)
            guard.added_mats.append((o.data, mat))
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"


def _setup_workbench(shading):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    sh = sc.display.shading
    sh.color_type = "SINGLE"
    sh.single_color = (0.8, 0.8, 0.8)
    sh.show_cavity = False
    sh.show_object_outline = False
    if shading == "clay":
        sh.light = "STUDIO"
        sh.show_cavity = True
        sh.cavity_type = "BOTH"
    elif shading == "matcap":
        sh.light = "MATCAP"
    elif shading == "flat_contrast":
        sh.light = "FLAT"
        sh.show_object_outline = True
    elif shading == "part_ids":
        sh.light = "FLAT"
        sh.color_type = "OBJECT"
        sh.show_object_outline = True


def _part_color(rank):
    h = (rank * 0.618033988749895) % 1.0
    s, v = (0.75, 0.95) if rank % 2 == 0 else (0.55, 0.75)
    return (*colorsys.hsv_to_rgb(h, s, v), 1.0)


def _setup_part_ids(meshes, out_dir):
    """Replace the user's meshes (hidden) with one temp object per connected part."""
    dg = bpy.context.evaluated_depsgraph_get()
    parts = [p for o in meshes for p in part_analysis._parts_from_object(o, dg)]
    parts.sort(key=lambda p: -p["area"])
    total = sum(p["area"] for p in parts) or 1.0
    for o in meshes:
        o.hide_render = True
    rest_verts, rest_polys = [], []
    for rank, p in enumerate(parts):
        if rank < MAX_PART_COLORS:
            me = _tag(bpy.data.meshes.new(f"fb_part{rank}"))
            me.from_pydata([tuple(v) for v in p["verts"]], [], p["polys"])
            ob = _add_obj(f"fb_part{rank}", me)
            ob.color = _part_color(rank)
        else:
            off = len(rest_verts)
            rest_verts += [tuple(v) for v in p["verts"]]
            rest_polys += [[i + off for i in poly] for poly in p["polys"]]
    if rest_polys:
        me = _tag(bpy.data.meshes.new("fb_part_rest"))
        me.from_pydata(rest_verts, [], rest_polys)
        _add_obj("fb_part_rest", me).color = PART_REST_COLOR
    analysis = part_analysis.analyze_parts(meshes, top_k=MAX_PART_COLORS)
    flags = {pp["rank"]: pp for pp in analysis.get("per_part_top", [])}
    legend = {"n_parts": len(parts), "colored": min(len(parts), MAX_PART_COLORS),
              "rest_color": "#595959" if rest_polys else None,
              "summary": {k: v for k, v in analysis.items() if k != "per_part_top"}, "parts": []}
    for rank, p in enumerate(parts[:MAX_PART_COLORS]):
        c = _part_color(rank)
        f = flags.get(rank, {})
        legend["parts"].append({
            "id": rank, "color": "#%02x%02x%02x" % tuple(int(x * 255) for x in c[:3]), "object": p["obj"],
            "area_share": round(p["area"] / total, 4), "faces": p["nfaces"], "closed": p["closed"],
            "center": [round(x, 4) for x in (p["lo"] + p["hi"]) / 2],
            "size": [round(x, 4) for x in (p["hi"] - p["lo"])],
            "floating": f.get("floating"), "buried_frac": f.get("buried_frac"),
            "penetrates": f.get("penetrates")})
    path = os.path.join(out_dir, "part_legend.json")
    with open(path, "w") as fh:
        json.dump(legend, fh, indent=1)
    return path


def _add_wire_overlay(meshes, extent, cage, engine):
    dg = bpy.context.evaluated_depsgraph_get()
    mat = None
    if engine == "CYCLES":
        mat, _, _ = _emission_material("fb_wire", (0.02, 0.02, 0.02, 1))
    for o in meshes:
        src = o if cage else o.evaluated_get(dg)
        me = _tag(bpy.data.meshes.new_from_object(src) if not cage else o.data.copy())
        _tag(me)
        ob = _add_obj(f"fb_wire_{o.name}", me)
        ob.matrix_world = o.matrix_world.copy()
        ob.modifiers.clear()
        wm = ob.modifiers.new("fb_wire", "WIREFRAME")
        wm.thickness = extent * 0.0025
        wm.use_relative_offset = False
        wm.use_even_offset = True
        wm.use_replace = True
        ob.color = (0.05, 0.05, 0.05, 1)
        me.materials.clear()
        if mat:
            me.materials.append(mat)
    if engine == "BLENDER_WORKBENCH":
        sh = bpy.context.scene.display.shading
        if sh.color_type == "SINGLE":   # user meshes stay light gray, wires dark
            sh.color_type = "OBJECT"
            for o in meshes:
                o["_fb_prev_color"] = list(o.color)
                o.color = (*sh.single_color, 1)


def _restore_obj_colors(meshes):
    for o in meshes:
        if "_fb_prev_color" in o:
            o.color = o["_fb_prev_color"]
            del o["_fb_prev_color"]


def _setup_aov(kind, samples):
    """Unlit material override rendered with Cycles + Standard view transform (no tone mapping)."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = max(4, min(samples, 16))
    sc.cycles.use_denoising = False
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    w = _tag(bpy.data.worlds.new("fb_aov_world"))
    w.use_nodes = True
    bgn = w.node_tree.nodes.get("Background")
    bgn.inputs["Color"].default_value = (0, 0, 0, 1)
    sc.world = w
    mat, nt, em = _emission_material(f"fb_aov_{kind}")
    depth_node = None
    if kind == "normal":
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        vt = nt.nodes.new("ShaderNodeVectorTransform")
        vt.vector_type, vt.convert_from, vt.convert_to = "NORMAL", "WORLD", "CAMERA"
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY_ADD"
        mul.inputs[1].default_value = (0.5, 0.5, -0.5)   # Blender camera looks down -Z: facing = blue
        mul.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(geo.outputs["Normal"], vt.inputs["Vector"])
        nt.links.new(vt.outputs["Vector"], mul.inputs[0])
        nt.links.new(mul.outputs["Vector"], em.inputs["Color"])
    elif kind == "depth":
        cd = nt.nodes.new("ShaderNodeCameraData")
        depth_node = nt.nodes.new("ShaderNodeMapRange")
        depth_node.inputs["To Min"].default_value = 1.0     # near = bright
        depth_node.inputs["To Max"].default_value = 0.1
        depth_node.clamp = True
        nt.links.new(cd.outputs["View Z Depth"], depth_node.inputs["Value"])
        nt.links.new(depth_node.outputs["Result"], em.inputs["Color"])
    elif kind == "silhouette":
        pass  # plain white emission
    else:
        raise ValueError(f"unknown aov {kind!r}")
    bpy.context.view_layer.material_override = mat
    return depth_node


def _depth_range(cam_loc, lo, hi):
    corners = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    ds = [(c - cam_loc).length for c in corners]
    return min(ds), max(ds)


# ---------------------------------------------------------------- contact sheet

def _contact_sheet(paths, labels, out_path, cols=4):
    from PIL import Image, ImageDraw
    ims = [Image.open(p).convert("RGB") for p in paths]
    w, h = ims[0].size
    rows = math.ceil(len(ims) / cols)
    cols = min(cols, len(ims))
    pad = 22
    sheet = Image.new("RGB", (cols * w, rows * (h + pad)), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)
    for i, (im, lab) in enumerate(zip(ims, labels)):
        x, y = (i % cols) * w, (i // cols) * (h + pad)
        sheet.paste(im.resize((w, h)), (x, y + pad))
        draw.text((x + 6, y + 5), lab, fill=(230, 230, 230))
    sheet.save(out_path)
    return out_path


# ---------------------------------------------------------------- tool

@tool
def render_views(out_dir, shading="cycles_default", views="turntable4", overlays=(), aovs=(),
                 resolution=512, samples=64, layout="separate", framing="centered"):
    """Render feedback images; returns paths (+ part legend / contact sheet). Scene is left unchanged."""
    if shading not in SHADINGS:
        raise ValueError(f"shading must be one of {SHADINGS}")
    bad = [x for x in overlays if x not in OVERLAYS] + [x for x in aovs if x not in AOVS]
    if bad:
        raise ValueError(f"unknown overlays/aovs {bad}; overlays {OVERLAYS}, aovs {AOVS}")
    if layout not in ("separate", "contact_sheet"):
        raise ValueError("layout must be 'separate' or 'contact_sheet'")
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    meshes = _user_meshes()
    if not meshes:
        raise RuntimeError("no mesh objects to render")
    if framing not in ("centered", "upstream"):
        raise ValueError("framing must be 'centered' or 'upstream'")
    lo, hi = _bounds(meshes)
    center = (lo + hi) / 2
    moved = []
    if framing == "upstream":
        # Reproduce core/render.py exactly: it recenters by moving only *root* meshes, then aims at the
        # origin. Meshes parented to an Empty never move, so those renders come out off-center.
        for o in meshes:
            if o.parent is None:
                moved.append((o, o.location.copy()))
                o.location = o.location - center
        bpy.context.view_layer.update()
        lo, hi = _bounds(meshes)
        center = Vector((0, 0, 0))
    cams, extent = _camera_views(views, lo, hi, center if framing == "upstream" else None)
    tag = "+".join([shading, *overlays])
    result = {"framing": framing, "shading": shading, "views": views, "overlays": list(overlays), "aovs": list(aovs),
              "paths": [], "labels": [], "aov_paths": {}, "legend": None, "contact_sheet": None}

    def shoot(prefix, depth_node=None):
        sc = bpy.context.scene
        cam = _add_obj("fb_cam", _tag(bpy.data.cameras.new("fb_cam")))
        cam.data.lens = 50
        sc.camera = cam
        sc.render.resolution_x = sc.render.resolution_y = resolution
        sc.render.resolution_percentage = 100
        sc.render.image_settings.file_format = "PNG"
        paths = []
        for name, loc, target, oscale in cams:
            _aim(cam, loc, target, oscale, extent)
            if depth_node is not None:
                near, far = _depth_range(loc, lo, hi)
                depth_node.inputs["From Min"].default_value = near
                depth_node.inputs["From Max"].default_value = far
            sc.render.filepath = os.path.join(out_dir, f"{prefix}_{name}.png")
            bpy.ops.render.render(write_still=True)
            paths.append(sc.render.filepath)
        bpy.data.objects.remove(cam, do_unlink=True)
        return paths, [f"{prefix} {c[0]}" for c in cams]

    try:
        with _SceneGuard() as guard:
            if shading == "cycles_default":
                _setup_cycles_default(guard, meshes, center, extent, samples)
            else:
                _setup_workbench(shading)
            if shading == "part_ids":
                result["legend"] = _setup_part_ids(meshes, out_dir)
            for ov in overlays:
                _add_wire_overlay(meshes, extent, cage=(ov == "cage_wireframe"),
                                  engine=bpy.context.scene.render.engine)
            p, labels = shoot(tag)
            result["paths"] += p
            result["labels"] += labels
        _restore_obj_colors(meshes)
        for kind in aovs:
            with _SceneGuard():
                depth_node = _setup_aov(kind, samples)
                p, labels = shoot(f"aov_{kind}", depth_node)
                result["aov_paths"][kind] = p
                result["labels"] += labels
    finally:
        _restore_obj_colors(meshes)
        for o, loc in moved:
            o.location = loc
        bpy.context.view_layer.update()

    if layout == "contact_sheet":
        allp = result["paths"] + [x for k in aovs for x in result["aov_paths"][k]]
        cols = len(cams) if len(cams) <= 4 else 4
        result["contact_sheet"] = _contact_sheet(allp, result["labels"], os.path.join(out_dir, f"sheet_{tag}.png"),
                                                 cols=cols)
    return result
