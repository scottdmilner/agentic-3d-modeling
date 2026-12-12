"""Dump the Blender API inventory that harness/validate_script.py checks against (run inside Blender, once).

    BLENDER5_THREADS=2 harness/bin/blender5 --background --factory-startup --python harness/blender_api_dump.py \
        -- harness/blender_api_inventory_5.0.0.json

Records, from live introspection of THIS Blender (no docs):
  ops          bpy.ops.<module>.<op> -> {kwargs: [...], enums: {kwarg: [items]}} (static enum items only)
  bmesh_ops    bmesh.ops.<op> -> kwargs parsed from the op's docstring signature (None if not parseable)
  node_types   every bpy.types.Node subclass bl_idname -> {inputs, outputs (names + identifiers), default_name, tree}
               sockets come from creating the node in a temp tree of a matching type
  modifier_types, constraint_types   enum identifiers
  modifier_props   per modifier type: RNA property/function names and static enum items
  attr_names   union of RNA property/function identifiers of every bpy.types struct, dir() of bpy/bmesh/mathutils
               classes, and dir() of common modules (for the optional attribute check)
  module_attrs dir() of modules a script imports (bpy, bmesh, mathutils(.*), math, random, numpy, ...)
"""
import inspect
import json
import re
import sys

import bmesh
import bpy
import mathutils

out_path = sys.argv[sys.argv.index("--") + 1]
inv = {"blender_version": bpy.app.version_string, "ops": {}, "bmesh_ops": {}, "node_types": {},
       "modifier_types": [], "constraint_types": [], "attr_names": [], "module_attrs": {}}

# --- bpy.ops
for mod in dir(bpy.ops):
    if mod.startswith("_"):
        continue
    m = getattr(bpy.ops, mod)
    for opname in dir(m):
        if opname.startswith("_"):
            continue
        try:
            rna = getattr(m, opname).get_rna_type()
        except Exception:  # noqa: BLE001
            inv["ops"][f"{mod}.{opname}"] = {"kwargs": None, "enums": {}}
            continue
        kw, enums = [], {}
        for p in rna.properties:
            if p.identifier == "rna_type":
                continue
            kw.append(p.identifier)
            if p.type == "ENUM":
                items = [e.identifier for e in p.enum_items]
                if items:
                    enums[p.identifier] = items
        inv["ops"][f"{mod}.{opname}"] = {"kwargs": kw, "enums": enums}

# --- bmesh.ops (kwargs from the docstring's first line, e.g. "subdivide_edges(bm, edges, edge_percents, ...)")
for opname in dir(bmesh.ops):
    if opname.startswith("_"):
        continue
    doc = getattr(bmesh.ops, opname).__doc__ or ""
    kws = None
    i = doc.find(f"{opname}(")
    if i >= 0:   # balanced-paren parse: defaults such as vec=Vector() contain parentheses
        i += len(opname) + 1
        depth, args, cur = 0, [], ""
        for ch in doc[i:]:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                if depth == 0:
                    break
                depth -= 1
            if ch == "," and depth == 0:
                args.append(cur)
                cur = ""
            else:
                cur += ch
        args.append(cur)
        kws = [a.split("=")[0].strip() for a in args if a.strip()]
    inv["bmesh_ops"][opname] = kws

# --- node types + sockets
trees = {}
for tt in ("ShaderNodeTree", "GeometryNodeTree", "CompositorNodeTree", "TextureNodeTree"):
    try:
        trees[tt] = bpy.data.node_groups.new(f"_dump_{tt}", tt)
    except Exception:  # noqa: BLE001
        pass
prefix_tree = {"ShaderNode": ["ShaderNodeTree"], "GeometryNode": ["GeometryNodeTree"],
               "FunctionNode": ["GeometryNodeTree"], "CompositorNode": ["CompositorNodeTree"],
               "TextureNode": ["TextureNodeTree"], "Node": list(trees)}
for name in dir(bpy.types):
    cls = getattr(bpy.types, name)
    if not (inspect.isclass(cls) and issubclass(cls, bpy.types.Node)):
        continue
    idname = getattr(cls, "bl_idname", name) or name
    rec = {"inputs": None, "outputs": None, "default_name": None, "tree": None}
    cands = next((v for k, v in prefix_tree.items() if idname.startswith(k) and k != "Node"), prefix_tree["Node"])
    for tt in cands:
        tree = trees.get(tt)
        if tree is None:
            continue
        try:
            n = tree.nodes.new(idname)
        except Exception:  # noqa: BLE001
            continue
        rec = {"inputs": sorted({s.name for s in n.inputs} | {s.identifier for s in n.inputs}),
               "outputs": sorted({s.name for s in n.outputs} | {s.identifier for s in n.outputs}),
               "default_name": n.name, "tree": tt}
        tree.nodes.remove(n)
        break
    inv["node_types"][idname] = rec

# --- enums
inv["modifier_types"] = [e.identifier for e in bpy.types.Modifier.bl_rna.properties["type"].enum_items]
inv["constraint_types"] = [e.identifier for e in bpy.types.Constraint.bl_rna.properties["type"].enum_items]

# --- per-modifier-type RNA properties and static enum items (for `mod = obj.modifiers.new(..., type="X")`)
inv["modifier_props"] = {}
_me = bpy.data.meshes.new("_dump_mesh")
_ob = bpy.data.objects.new("_dump_obj", _me)
for mt in inv["modifier_types"]:
    try:
        md = _ob.modifiers.new("m", mt)
    except Exception:  # noqa: BLE001  (types that need another object type, e.g. grease pencil)
        continue
    if md is None:
        continue
    props, enums = [], {}
    for p in md.bl_rna.properties:
        props.append(p.identifier)
        if p.type == "ENUM" and not p.is_enum_flag:
            items = [e.identifier for e in p.enum_items]
            if items:
                enums[p.identifier] = items
    props += [f.identifier for f in md.bl_rna.functions] + dir(md)
    inv["modifier_props"][mt] = {"props": sorted(set(props)), "enums": enums}
    _ob.modifiers.remove(md)
bpy.data.objects.remove(_ob)
bpy.data.meshes.remove(_me)

# --- attribute names (for the optional, looser attribute check)
names = set()
for name in dir(bpy.types):
    cls = getattr(bpy.types, name)
    names.update(dir(cls))
    rna = getattr(cls, "bl_rna", None)
    if rna is not None:
        names.update(p.identifier for p in rna.properties)
        names.update(f.identifier for f in rna.functions)
for modobj in (bmesh.types, mathutils, mathutils.geometry, mathutils.noise, mathutils.bvhtree, mathutils.kdtree):
    for name in dir(modobj):
        names.add(name)
        obj = getattr(modobj, name)
        if inspect.isclass(obj):
            names.update(dir(obj))
for t in (list, dict, set, tuple, str, int, float, bool, bytes, frozenset, type(None), object, range, slice,
          complex, type, Exception):
    names.update(dir(t))
import random as _random  # noqa: E402
import numpy as _np  # noqa: E402
for obj in (_random.Random, _np.ndarray, _np.random.Generator, _np.generic, type(_np.float64(0))):
    names.update(dir(obj))
inv["attr_names"] = sorted(names)

# --- module attributes
import importlib  # noqa: E402
for modname in ("bpy", "bpy.ops", "bpy.data", "bpy.context", "bpy.types", "bpy.props", "bpy.utils", "bpy.app",
                "bmesh", "bmesh.ops", "bmesh.types", "bmesh.utils", "bmesh.geometry", "mathutils",
                "mathutils.geometry", "mathutils.noise", "mathutils.bvhtree", "mathutils.kdtree", "math", "random",
                "itertools", "collections", "functools", "numpy", "numpy.random", "numpy.linalg", "colorsys",
                "typing", "dataclasses", "enum", "time", "copy", "operator", "statistics"):
    try:
        if modname in ("bpy.data", "bpy.context"):
            obj = getattr(bpy, modname.split(".")[1])
        else:
            obj = importlib.import_module(modname)
        inv["module_attrs"][modname] = sorted(dir(obj))
    except Exception:  # noqa: BLE001
        pass

for tree in trees.values():
    bpy.data.node_groups.remove(tree)
with open(out_path, "w") as f:
    json.dump(inv, f, indent=0, sort_keys=True)
print(f"API_DUMP_OK {bpy.app.version_string}: {len(inv['ops'])} ops, {len(inv['bmesh_ops'])} bmesh ops, "
      f"{len(inv['node_types'])} node types, {len(inv['attr_names'])} attr names -> {out_path}")
