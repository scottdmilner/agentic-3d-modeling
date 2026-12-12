"""Static Blender 5.0 API checker for generated scripts (AST only; no Blender at check time). Local, no API calls.

    python3 harness/validate_script.py <script.py> [--attrs] [--json]

Checks every call it can resolve against harness/blender_api_inventory_5.0.0.json (dumped from the live Blender 5.0.0
by harness/blender_api_dump.py, not from docs):
  op            bpy.ops.<module>.<op> exists
  op_kwarg      its keyword arguments exist (and static enum values, e.g. modifier_add(type=...), are valid)
  bmesh_op      bmesh.ops.<op> exists, and its keyword arguments
  node_type     nodes.new("Type") / nodes.new(type="Type") is a real node idname
  modifier_type obj.modifiers.new(name, type="X") / (name, "X") is a real modifier type (same for constraints.new)
  socket        node.inputs["Name"] / .outputs["Name"] / .get("Name") exists on that node type, when the node's type is
                resolvable from a simple assignment in the same function: n = nodes.new("Type"), or
                n = nodes["Principled BSDF"] / nodes.get("Principled BSDF") (default node names)
  modifier_attr attributes of a modifier variable (m = obj.modifiers.new(name, type="SOLIDIFY"); m.fill_rim) exist, and
                constant enum assignments are valid (m.solver = "FAST")
  module_attr   attribute of an imported module (math.foo, bmesh.utils.foo, mathutils.noise.foo, np.foo) exists
With --attrs, also the looser `attr` check: an attribute name used anywhere that is not an RNA property/function of any
bpy.types struct, not a bmesh/mathutils/builtin-type attribute, and not defined by the script itself. It catches
removed RNA properties (e.g. Mesh.use_auto_smooth) but can't tell which struct an expression has.

Findings carry a line number, a difflib did-you-mean, and `guarded` (see check_code). Static only: it can't see values built at run time, dynamic
socket availability, operator context/poll failures, or bmesh/Python logic errors.
"""
import argparse
import ast
import difflib
import json
from functools import lru_cache
from pathlib import Path

INVENTORY = Path(__file__).resolve().parent / "blender_api_inventory_5.0.0.json"


@lru_cache(maxsize=None)
def inventory(path=str(INVENTORY)):
    inv = json.loads(Path(path).read_text())
    inv["_attr_names"] = set(inv["attr_names"])
    inv["_default_names"] = {}
    for idname, rec in inv["node_types"].items():
        if rec.get("default_name"):
            inv["_default_names"].setdefault(rec["default_name"], idname)
    inv["_module_attrs"] = {k: set(v) for k, v in inv["module_attrs"].items()}
    return inv


def suggest(name, pool, n=1):
    m = difflib.get_close_matches(name, list(pool), n=n, cutoff=0.6)
    return m[0] if m else None


def dotted(node):
    """'a.b.c' for an Attribute/Name chain, else None."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def const_str(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


class Checker(ast.NodeVisitor):
    def __init__(self, inv, attrs=False):
        self.inv, self.attrs, self.findings = inv, attrs, []
        self.aliases = {}          # local name -> module path ("np" -> "numpy", "bm_ops" -> "bmesh.ops")
        self.scopes = [{}]         # var -> node idname, or ("MOD", modifier type), per function scope
        self.defined = set()       # names the script defines (functions, classes, attributes it assigns)
        self.try_depth = 0         # > 0 inside a try body that has an except handler
        self.guarded_keys = set()  # socket names the script membership-tests ("'Specular' in bsdf.inputs")
        self.socket_if_depth = 0   # > 0 inside an if/elif branch that is dead in 5.0 (branch_dead)

    def add(self, node, check, name, msg, pool=None, key=None):
        s = suggest(key or name, pool) if pool is not None else None
        guarded = self.try_depth > 0 or (check == "socket" and (key in self.guarded_keys or self.socket_if_depth > 0
                                                                 or name.startswith("get:")))
        name = name.removeprefix("get:")
        self.findings.append({"line": getattr(node, "lineno", None), "check": check, "name": name,
                              "msg": msg + (f"; did you mean {s!r}?" if s else ""), "suggestion": s,
                              "guarded": guarded})

    # --- guards: code that can't fail the script as written
    def visit_Try(self, node):
        self.try_depth += bool(node.handlers)
        for st in node.body:
            self.visit(st)
        self.try_depth -= bool(node.handlers)
        for st in [*node.handlers, *node.orelse, *node.finalbody]:
            self.visit(st)

    visit_TryStar = visit_Try

    def branch_dead(self, test):
        """True if `test` is a socket membership test that is False in Blender 5.0 ('Clearcoat' in bsdf.inputs, or
        'Coat Weight' not in bsdf.inputs): a version-switch branch for another Blender, which never runs here."""
        for n in ast.walk(test):
            if not (isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], (ast.In, ast.NotIn))):
                continue
            key, c = const_str(n.left), n.comparators[0]
            if key is None or not (isinstance(c, ast.Attribute) and c.attr in ("inputs", "outputs")):
                continue
            rec = self.inv["node_types"].get(self.node_type_of(c.value) or "")
            if not rec or rec.get(c.attr) is None:
                continue
            valid = key in rec[c.attr]
            if (not valid) if isinstance(n.ops[0], ast.In) else valid:
                return True
        return False

    def visit_If(self, node):
        """Socket keys inside a branch that is dead in 5.0 (see branch_dead) can't fail as written."""
        sock = self.branch_dead(node.test)
        self.visit(node.test)
        self.socket_if_depth += sock
        for st in node.body:
            self.visit(st)
        self.socket_if_depth -= sock
        for st in node.orelse:   # an elif is a nested If in orelse and gets its own test
            self.visit(st)

    # --- imports / scopes
    def visit_Import(self, node):
        for a in node.names:
            self.aliases[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]

    def visit_ImportFrom(self, node):
        if node.module:
            for a in node.names:
                full = f"{node.module}.{a.name}"
                if full in self.inv["_module_attrs"]:
                    self.aliases[a.asname or a.name] = full
                elif node.module in self.inv["_module_attrs"] and a.name != "*" \
                        and a.name not in self.inv["_module_attrs"][node.module]:
                    self.add(node, "module_attr", full, f"{node.module} has no attribute {a.name!r}",
                             self.inv["_module_attrs"][node.module], key=a.name)

    def visit_FunctionDef(self, node):
        self.defined.add(node.name)
        self.scopes.append({})
        self.generic_visit(node)
        self.scopes.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        self.defined.add(node.name)
        self.generic_visit(node)

    def resolve_module(self, chain):
        """'np.random.rand' -> ('numpy.random', 'rand') if the prefix is an imported module path."""
        parts = chain.split(".")
        if parts[0] not in self.aliases:
            return None
        base = self.aliases[parts[0]].split(".") + parts[1:-1]
        for cut in range(len(base), 0, -1):
            mod = ".".join(base[:cut])
            if mod in self.inv["_module_attrs"]:
                rest = base[cut:] + [parts[-1]]
                return mod, rest
        return None

    # --- node type of an expression (for socket checks)
    def node_type_of(self, expr):
        if isinstance(expr, ast.Name):
            for sc in reversed(self.scopes):
                if expr.id in sc:
                    return sc[expr.id]
            return None
        if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute):
            if expr.func.attr == "new" and str(dotted(expr.func.value)).endswith("nodes"):
                t = const_str(expr.args[0]) if expr.args else None
                for k in expr.keywords:
                    if k.arg == "type":
                        t = const_str(k.value)
                return t
            if expr.func.attr == "get" and str(dotted(expr.func.value)).endswith("nodes") and expr.args:
                return self.inv["_default_names"].get(const_str(expr.args[0]))
        if isinstance(expr, ast.Subscript) and str(dotted(expr.value)).endswith("nodes"):
            return self.inv["_default_names"].get(const_str(expr.slice))
        return None

    def modifier_type_of(self, expr):
        if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr == "new" \
                and str(dotted(expr.func.value)).endswith("modifiers"):
            t = const_str(expr.args[1]) if len(expr.args) > 1 else None
            for k in expr.keywords:
                if k.arg == "type":
                    t = const_str(k.value)
            return t if t in self.inv.get("modifier_props", {}) else None
        if isinstance(expr, ast.Name):
            for sc in reversed(self.scopes):
                if expr.id in sc:
                    v = sc[expr.id]
                    return v[1] if isinstance(v, tuple) else None
        return None

    def visit_Assign(self, node):
        t = self.node_type_of(node.value)
        mt = self.modifier_type_of(node.value) if isinstance(node.value, ast.Call) else None
        for tgt in node.targets:
            if isinstance(tgt, ast.Attribute) and isinstance(tgt.value, ast.Name):
                m = self.modifier_type_of(tgt.value)
                rec = self.inv.get("modifier_props", {}).get(m) if m else None
                v = const_str(node.value)
                if rec and tgt.attr in rec["enums"] and v is not None and v not in rec["enums"][tgt.attr]:
                    self.add(tgt, "modifier_attr", f"{m}.{tgt.attr}={v!r}",
                             f"{v!r} is not a valid {tgt.attr} for a {m} modifier", rec["enums"][tgt.attr], key=v)
            if isinstance(tgt, ast.Name):
                if mt:
                    self.scopes[-1][tgt.id] = ("MOD", mt)
                elif t in self.inv["node_types"]:
                    self.scopes[-1][tgt.id] = t
                else:
                    self.scopes[-1].pop(tgt.id, None)
            elif isinstance(tgt, ast.Attribute):
                self.defined.add(tgt.attr)
        self.generic_visit(node)

    # --- sockets
    def check_socket(self, node, holder, side, key, via_get=False):
        t = self.node_type_of(holder)
        rec = self.inv["node_types"].get(t) if t else None
        if not rec or rec.get(side) is None or key is None:
            return
        if key not in rec[side]:
            self.add(node, "socket", ("get:" if via_get else "") + f"{t}.{side}[{key!r}]",
                     f"{t} has no {side[:-1]} socket {key!r}" + (" (.get returns None)" if via_get else ""),
                     rec[side], key=key)

    def visit_Subscript(self, node):
        if isinstance(node.value, ast.Attribute) and node.value.attr in ("inputs", "outputs"):
            self.check_socket(node, node.value.value, node.value.attr, const_str(node.slice))
        self.generic_visit(node)

    # --- calls
    def visit_Call(self, node):
        chain = dotted(node.func) if isinstance(node.func, (ast.Attribute, ast.Name)) else None
        kws = [k.arg for k in node.keywords if k.arg]
        inv = self.inv
        if chain:
            parts = chain.split(".")
            root = self.aliases.get(parts[0], parts[0]).split(".")
            full = root + parts[1:]
            if full[:2] == ["bpy", "ops"] and len(full) == 4:
                op = f"{full[2]}.{full[3]}"
                rec = inv["ops"].get(op)
                if rec is None:
                    mod_ops = [k for k in inv["ops"] if k.startswith(full[2] + ".")]
                    self.add(node, "op", f"bpy.ops.{op}", f"bpy.ops.{op} does not exist",
                             mod_ops or list(inv["ops"]), key=op)
                elif rec["kwargs"] is not None:
                    for k in node.keywords:
                        if k.arg and k.arg not in rec["kwargs"]:
                            self.add(node, "op_kwarg", f"bpy.ops.{op}({k.arg}=)",
                                     f"bpy.ops.{op} has no keyword {k.arg!r}", rec["kwargs"], key=k.arg)
                        elif k.arg in rec["enums"] and const_str(k.value) is not None \
                                and const_str(k.value) not in rec["enums"][k.arg]:
                            self.add(node, "op_kwarg", f"bpy.ops.{op}({k.arg}={const_str(k.value)!r})",
                                     f"{const_str(k.value)!r} is not a valid {k.arg} for bpy.ops.{op}",
                                     rec["enums"][k.arg], key=const_str(k.value))
            elif full[:2] == ["bmesh", "ops"] and len(full) == 3:
                rec = inv["bmesh_ops"].get(full[2], "MISSING")
                if rec == "MISSING":
                    self.add(node, "bmesh_op", f"bmesh.ops.{full[2]}", f"bmesh.ops.{full[2]} does not exist",
                             inv["bmesh_ops"], key=full[2])
                elif rec:
                    for k in kws:
                        if k not in rec:
                            self.add(node, "bmesh_op", f"bmesh.ops.{full[2]}({k}=)",
                                     f"bmesh.ops.{full[2]} has no keyword {k!r}", [r for r in rec if r != "bmesh"],
                                     key=k)
        if isinstance(node.func, ast.Attribute):
            owner = str(dotted(node.func.value))
            if node.func.attr == "new" and owner.endswith("nodes"):
                t = const_str(node.args[0]) if node.args else None
                for k in node.keywords:
                    if k.arg == "type":
                        t = const_str(k.value)
                if t is not None and t not in inv["node_types"]:
                    self.add(node, "node_type", t, f"node type {t!r} does not exist", inv["node_types"])
            elif node.func.attr == "new" and owner.split(".")[-1] in ("modifiers", "constraints"):
                pool = inv["modifier_types"] if owner.endswith("modifiers") else inv["constraint_types"]
                t = const_str(node.args[1]) if len(node.args) > 1 else None
                for k in node.keywords:
                    if k.arg == "type":
                        t = const_str(k.value)
                if t is not None and t not in pool:
                    self.add(node, "modifier_type", t, f"{owner.split('.')[-1][:-1]} type {t!r} does not exist", pool)
            elif node.func.attr == "get" and isinstance(node.func.value, ast.Attribute) \
                    and node.func.value.attr in ("inputs", "outputs") and node.args:
                self.check_socket(node, node.func.value.value, node.func.value.attr, const_str(node.args[0]),
                                  via_get=True)
        self.generic_visit(node)

    # --- module attributes outside calls (math.pi, bmesh.types.BMVert) and the optional loose attribute check
    def visit_Attribute(self, node):
        if isinstance(node.value, ast.Name):
            m = self.modifier_type_of(node.value)
            rec = self.inv.get("modifier_props", {}).get(m) if m else None
            if rec and node.attr not in rec["props"]:
                self.add(node, "modifier_attr", f"{m}.{node.attr}", f"a {m} modifier has no attribute {node.attr!r}",
                         rec["props"], key=node.attr)
        chain = dotted(node)
        if chain and not isinstance(getattr(node, "ctx", None), ast.Store):
            r = self.resolve_module(chain)
            if r and r[0] not in ("bpy.ops", "bmesh.ops", "bpy.data", "bpy.context", "bpy.types") and r[1] \
                    and len(r[1]) == 1 and r[1][0] not in self.inv["_module_attrs"][r[0]]:
                self.add(node, "module_attr", f"{r[0]}.{r[1][0]}", f"{r[0]} has no attribute {r[1][0]!r}",
                         self.inv["_module_attrs"][r[0]], key=r[1][0])
        if self.attrs:
            self.loose.append(node)
        self.generic_visit(node)

    def run(self, tree):
        self.loose = []
        for n in ast.walk(tree):
            if isinstance(n, ast.Compare) and any(isinstance(o, (ast.In, ast.NotIn)) for o in n.ops) \
                    and const_str(n.left) is not None:
                self.guarded_keys.add(const_str(n.left))
        self.visit(tree)
        if self.attrs:
            seen_mod = {f["line"] for f in self.findings}
            for node in self.loose:
                root = node
                while isinstance(root, ast.Attribute):
                    root = root.value
                if isinstance(root, ast.Name) and root.id in self.aliases:
                    continue   # chains from an imported module (bpy.ops.x.y, math.pi) are checked precisely above
                a = node.attr
                if a in self.inv["_attr_names"] or a in self.defined or a.startswith("_"):
                    continue
                if node.lineno in seen_mod:
                    continue
                self.add(node, "attr", a, f"no Blender/bmesh/mathutils/builtin attribute named {a!r}",
                         self.inv["_attr_names"])
        return self.findings


def check_code(code, attrs=False, inv=None):
    """Returns (findings, parse_error). findings: [{line, check, name, msg, suggestion, guarded}]. A guarded finding
    sits in a try body with an except handler, or is a socket key the script also membership-tests; it can't stop the
    script as written, so callers count only unguarded findings as flags."""
    inv = inv or inventory()
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [], f"SyntaxError: {e}"
    return Checker(inv, attrs).run(tree), None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script", type=Path)
    ap.add_argument("--attrs", action="store_true", help="also run the looser attribute-name check")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    findings, err = check_code(a.script.read_text(), a.attrs)
    live = [f for f in findings if not f["guarded"]]
    if a.json:
        print(json.dumps({"parse_error": err, "findings": findings}, indent=1))
        return
    if err:
        print(err)
    for f in findings:
        print(f"line {f['line']}: [{f['check']}]{' (guarded)' if f['guarded'] else ''} {f['msg']}")
    print(f"{len(live)} finding(s), {len(findings) - len(live)} guarded (inside try/except or an `in` test)")
    raise SystemExit(1 if live or err else 0)


if __name__ == "__main__":
    main()
