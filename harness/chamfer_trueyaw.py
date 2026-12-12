"""Secondary Chamfer column: best of 4 *turntable* yaws (local, no API calls).

Upstream metrics/shape_chamfer.py loads the Y-up GLBs with trimesh and "yaw"-rotates about Z, which
rolls the object about a horizontal axis (90 = on its side, 180 = upside down) and never tries a
turntable yaw. Correct shapes that face another direction score badly (Fork 0.584 vs 0.008 with true
yaw). This keeps everything else identical (loader, 8192-point surface sampling, unit-sphere
normalisation, symmetric squared Chamfer) and rotates about the vertical Y axis instead.

Unlike upstream (one RNG stream across the run, so values shift with instance order), each instance
uses a fixed seed derived from its name, so the number is reproducible. `--seeds K` averages K draws.

    python harness/chamfer_trueyaw.py --results runs/<x>/snapshots/single [--seeds 1]
Also cd_rot24: min over all 24 axis-aligned rotations (superset of upstream's rolls and true yaws), i.e.
orientation-invariant shape match as in 3DHarnessBench. cd_trueyaw is the strict one: up axis must be right,
only the facing direction is forgiven. (PlateBase in B0 was built upside down: upstream roll 0.002,
true yaw 0.473, rot24 0.002.)

Writes <results>/_metrics/shape_chamfer_trueyaw.json (per_instance: cd_trueyaw, yaw_argmin, cd_per_yaw,
also cd_upstream_axis computed with the same samples for a like-for-like comparison).
"""

import argparse
import json
import sys
import zlib
from pathlib import Path

import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
BENCH = PROJECT / "external" / "3dcodebench"
sys.path.insert(0, str(BENCH))
from metrics.shape_chamfer import chamfer_squared, load_mesh_points, normalize_unit_sphere  # noqa: E402

N_POINTS = 8192
YAWS = (0, 90, 180, 270)


def _rot24():
    """The 24 rotations of the cube (signed permutation matrices with det +1)."""
    import itertools
    mats = []
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            m = np.zeros((3, 3))
            for r, (c, sg) in enumerate(zip(perm, signs)):
                m[r, c] = sg
            if np.isclose(np.linalg.det(m), 1):
                mats.append(m)
    assert len(mats) == 24
    return mats


ROT24 = _rot24()


def rotate(pts, axis, deg):
    t = np.deg2rad(deg)
    c, s = np.cos(t), np.sin(t)
    m = {"y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis]
    return pts @ np.array(m, dtype=pts.dtype).T


def score(ref_glb, gen_glb, seed):
    rng = np.random.default_rng(seed)
    ref = load_mesh_points(str(ref_glb), N_POINTS, rng)
    gen = load_mesh_points(str(gen_glb), N_POINTS, rng)
    if ref is None or gen is None:
        return None
    ref, gen = normalize_unit_sphere(ref), normalize_unit_sphere(gen)
    y = [chamfer_squared(ref, rotate(gen, "y", d)) for d in YAWS]
    z = [chamfer_squared(ref, rotate(gen, "z", d)) for d in YAWS]
    r24 = [chamfer_squared(ref, gen @ m.T) for m in ROT24]
    return {"y": y, "z": z, "r24": r24}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--data-root", type=Path, default=BENCH / "data")
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--instances", nargs="*", help="only these instances (default: all in --results)")
    a = ap.parse_args()
    rows = []
    for d in sorted(p for p in a.results.iterdir() if p.is_dir() and not p.name.startswith("_")
                    and (not a.instances or p.name in a.instances)):
        i = d.name
        gen, ref = d / "glb" / f"{i}.glb", a.data_root / i / "glb" / f"{i}.glb"
        row = {"instance": i, "status": None, "cd_trueyaw": None, "yaw_argmin": None,
               "cd_per_yaw": None, "cd_upstream_axis": None, "cd_noalign": None, "cd_rot24": None}
        if not gen.exists() or not ref.exists():
            row["status"] = "MISSING_GLB"
            rows.append(row)
            continue
        draws = [score(ref, gen, zlib.crc32(f"{i}:{k}".encode())) for k in range(a.seeds)]
        if any(x is None for x in draws):
            row["status"] = "BAD_MESH"
            rows.append(row)
            continue
        y = np.mean([x["y"] for x in draws], axis=0)
        z = np.mean([x["z"] for x in draws], axis=0)
        r24 = np.mean([x["r24"] for x in draws], axis=0)
        row.update(status="OK", cd_trueyaw=float(y.min()), yaw_argmin=int(YAWS[int(y.argmin())]),
                   cd_per_yaw=[float(v) for v in y], cd_upstream_axis=float(z.min()), cd_noalign=float(y[0]),
                   cd_rot24=float(r24.min()))
        rows.append(row)
    ok = [r for r in rows if r["status"] == "OK"]
    summ = {"n": len(rows), "n_ok": len(ok), "seeds": a.seeds, "axis": "Y (turntable yaw, Y-up GLB)",
            "cd_trueyaw_cond_mean": float(np.mean([r["cd_trueyaw"] for r in ok])) if ok else None,
            "cd_upstream_axis_cond_mean": float(np.mean([r["cd_upstream_axis"] for r in ok])) if ok else None,
            "cd_rot24_cond_mean": float(np.mean([r["cd_rot24"] for r in ok])) if ok else None}
    m = a.results / "_metrics"
    m.mkdir(exist_ok=True)
    (m / "shape_chamfer_trueyaw.json").write_text(json.dumps({"summary": summ, "per_instance": rows}, indent=1))
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
