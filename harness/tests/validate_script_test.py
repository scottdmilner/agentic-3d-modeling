"""Fixtures for harness/validate_script.py (no Blender needed; uses the cached 5.0.0 inventory).

    python3 harness/tests/validate_script_test.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_script import check_code  # noqa: E402

CASES = [
    # (name, code, expected check or None for clean, expected suggestion or None)
    ("fake op", "import bpy\nbpy.ops.mesh.primitive_cub_add(size=2)\n", "op", "mesh.primitive_cube_add"),
    ("wrong op kwarg", "import bpy\nbpy.ops.mesh.primitive_cube_add(sizee=2)\n", "op_kwarg", "size"),
    ("bad op enum", "import bpy\nbpy.ops.object.modifier_add(type='SUBSURFACE')\n", "op_kwarg", None),
    ("invented node type", "m = bpy.data.materials.new('m')\nn = m.node_tree.nodes.new('ShaderNodeValToColorRamp')\n",
     "node_type", None),
    ("principled Specular (4.x name)",
     "bsdf = mat.node_tree.nodes.new(type='ShaderNodeBsdfPrincipled')\nbsdf.inputs['Specular'].default_value = 0.5\n",
     "socket", None),
    ("default-name lookup",
     "bsdf = mat.node_tree.nodes.get('Principled BSDF')\nbsdf.inputs['Subsurface'].default_value = 0.1\n", "socket", None),
    ("removed bmesh op", "import bmesh\nbmesh.ops.subdivide(bm, edges=bm.edges, cuts=3)\n", "bmesh_op", None),
    ("bmesh kwarg", "import bmesh\nbmesh.ops.extrude_face_region(bm, faces=bm.faces)\n", "bmesh_op", None),
    ("invented bmesh op", "import bmesh\nbmesh.ops.recalculate_face_normals(bm, faces=bm.faces)\n", "bmesh_op",
     "recalc_face_normals"),
    ("bad modifier type", "obj.modifiers.new(name='s', type='SUBDIVISION')\n", "modifier_type", None),
    ("removed modifier attr", "m = obj.modifiers.new(name='s', type='SOLIDIFY')\nm.fill_rim = True\n", "modifier_attr", None),
    ("bad modifier enum", "m = obj.modifiers.new('b', 'BOOLEAN')\nm.solver = 'FAST'\n", "modifier_attr", None),
    ("good modifier attrs", "m = obj.modifiers.new('b', 'BOOLEAN')\nm.solver = 'EXACT'\nm.object = cutter\n", None, None),
    ("module attr", "import math\nx = math.tau2\n", "module_attr", "tau"),
    ("guarded socket",
     "b = m.node_tree.nodes.new('ShaderNodeBsdfPrincipled')\nif 'Specular' in b.inputs:\n    b.inputs['Specular'].default_value = 1\n",
     None, None),
    ("dead version branch",
     "b = m.node_tree.nodes.new('ShaderNodeBsdfPrincipled')\nif 'Clearcoat' in b.inputs:\n    b.inputs['Clearcoat Roughness'].default_value = 1\n",
     None, None),
    ("live branch with a removed socket",
     "b = m.node_tree.nodes.new('ShaderNodeBsdfPrincipled')\nif 'Subsurface Weight' in b.inputs:\n    b.inputs['Subsurface Color'].default_value = (1, 1, 1, 1)\n",
     "socket", None),
    ("try-guarded op", "import bpy\ntry:\n    bpy.ops.mesh.fake_op()\nexcept Exception:\n    pass\n", None, None),
    ("clean script",
     "import bpy, bmesh, math\nbpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 0))\n"
     "bm = bmesh.new()\nbmesh.ops.create_cube(bm, size=1.0)\nbmesh.ops.recalc_face_normals(bm, faces=bm.faces)\n"
     "m = bpy.data.materials.new('m')\nb = m.node_tree.nodes.new('ShaderNodeBsdfPrincipled')\n"
     "b.inputs['Base Color'].default_value = (1, 0, 0, 1)\nb.inputs['Specular IOR Level'].default_value = 0.5\n"
     "obj = bpy.context.active_object\nobj.modifiers.new(name='s', type='SUBSURF')\nx = math.pi\n", None, None),
]


def main():
    ok = 0
    for name, code, want, sug in CASES:
        f, err = check_code(code)
        f = [x for x in f if not x["guarded"]]
        checks = [x["check"] for x in f]
        good = err is None and ((want is None and not f) or (want is not None and want in checks))
        if good and sug:
            good = any(x["suggestion"] == sug for x in f if x["check"] == want)
        ok += good
        print(f"{'PASS' if good else 'FAIL'}  {name}: {[x['msg'] for x in f] or 'clean'}")
    print(f"{ok}/{len(CASES)} passed")
    raise SystemExit(0 if ok == len(CASES) else 1)


if __name__ == "__main__":
    main()
