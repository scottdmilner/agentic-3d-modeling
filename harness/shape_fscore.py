"""F-score and normal consistency against the ground-truth GLB (local, no API calls).

Run with the runner venv (trimesh, scipy, DracoPy):
    external/3dcodebench/.venv/bin/python harness/shape_fscore.py --results runs/<id>/snapshots/<stage>

Same conventions as cd_trueyaw (harness/chamfer_trueyaw.py): trimesh loader, surface sampling, each cloud
centered at its centroid and scaled to max radius 1 (upstream normalize_unit_sphere). More points
(N_POINTS = 32768 vs 8192) because F-score at 1% needs point spacing below the threshold.

Alignment: the rotation is chosen by minimum squared Chamfer on an 8192-point subsample of these samples, in two ways:
  *_ty   best of 4 turntable yaws about the vertical (Y-up) axis = the cd_trueyaw alignment (headline)
  *_r24  best of the 24 axis-aligned rotations = cd_rot24 / 3DHarnessBench-style (comparability)
Per alignment:
  fscore_1, fscore_2  F-score at tau = 1% and 2% of the ground truth's bounding-box diagonal (after
                      normalization): 2PR/(P+R), P = share of generated points within tau of the ground
                      truth, R = share of ground-truth points within tau of the generated surface
  precision_1/recall_1 (and _2)
  normal_consistency  mean |cos| between each point's face normal and its nearest neighbour's, averaged over
                      both directions (1 = same orientation everywhere). |cos| because normals of
                      generated meshes are often flipped.
Fixed per-instance seed (crc32 of the instance name), so the ground-truth sample is identical across runs.
Results are cached by generated-GLB hash in runs/_metric_cache/fscore_v2/. Writes <results>/_metrics/shape_fscore.json.
"""

import argparse
import hashlib
import json
import os
import sys
import zlib
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

PROJECT = Path(__file__).resolve().parents[1]
BENCH = PROJECT / "external" / "3dcodebench"
sys.path.insert(0, str(PROJECT / "harness"))
from chamfer_trueyaw import ROT24, YAWS  # noqa: E402

VERSION = "fscore_v2"   # v2: rotation chosen on an 8192-point subsample (v1 used all points; too slow)
N_SELECT = 8192
N_POINTS = 32768
TAUS = {"1": 0.01, "2": 0.02}
CACHE = PROJECT / "runs" / "_metric_cache" / VERSION


def yaw_matrix(deg):
    t = np.deg2rad(deg)
    c, s = np.cos(t), np.sin(t)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


TY = [yaw_matrix(d) for d in YAWS]


def sample(glb, n, rng):
    try:
        mesh = trimesh.load(str(glb), force="mesh")
    except Exception:
        return None
    if mesh is None or mesh.is_empty or mesh.faces is None or len(mesh.faces) == 0:
        return None
    try:
        pts, fi = trimesh.sample.sample_surface(mesh, n, seed=int(rng.integers(0, 2**31 - 1)))
    except Exception:
        return None
    if len(pts) < n // 4:
        return None
    nrm = np.asarray(mesh.face_normals)[fi]
    pts = np.asarray(pts, dtype=np.float64)
    pts = pts - pts.mean(0, keepdims=True)
    r = np.linalg.norm(pts, axis=1).max()
    return (pts / r if r > 1e-9 else pts), nrm


def measure(ref, gen):
    (rp, rn), (gp, gn) = ref, gen
    rt, gt = cKDTree(rp), cKDTree(gp)
    diag = float(np.linalg.norm(rp.max(0) - rp.min(0)))

    def at(R):
        d_g2r, i_g2r = rt.query(gp @ R.T)      # generated (rotated) -> ground truth
        d_r2g, i_r2g = gt.query(rp @ R)        # ground truth -> generated (rotated), via R^-1 = R^T
        return d_g2r, i_g2r, d_r2g, i_r2g

    rs, gs = rp[:N_SELECT], gp[:N_SELECT]   # samples are already random, so the first N are a random subset

    def pick(mats):
        """Rotation with minimum squared Chamfer on the subsample (same point count as cd_trueyaw), then all
        metrics at full resolution for that rotation."""
        best = None
        for R in mats:
            cd = float(np.mean(rt.query(gs @ R.T)[0] ** 2) + np.mean(gt.query(rs @ R)[0] ** 2))
            if best is None or cd < best[0]:
                best = (cd, R)
        return best[0], best[1], at(best[1])

    out = {"tau_diag": diag}
    for tag, mats in (("ty", TY), ("r24", ROT24)):
        cd, R, (d_g2r, i_g2r, d_r2g, i_r2g) = pick(mats)
        gn_rot = gn @ R.T
        for k, f in TAUS.items():
            tau = f * diag
            P, Rc = float(np.mean(d_g2r < tau)), float(np.mean(d_r2g < tau))
            out[f"precision_{k}_{tag}"], out[f"recall_{k}_{tag}"] = P, Rc
            out[f"fscore_{k}_{tag}"] = 2 * P * Rc / (P + Rc) if P + Rc > 0 else 0.0
        nc_g = np.abs(np.sum(gn_rot * rn[i_g2r], axis=1))
        nc_r = np.abs(np.sum(rn * gn_rot[i_r2g], axis=1))
        out[f"normal_consistency_{tag}"] = float(0.5 * (nc_g.mean() + nc_r.mean()))
        out[f"cd_check_{tag}"] = cd
    return out


def score(inst, gen_glb, ref_glb):
    sha = hashlib.sha256(gen_glb.read_bytes()).hexdigest()
    cached = CACHE / f"{inst}_{sha}.json"
    if cached.exists():
        return json.loads(cached.read_text())
    rng = np.random.default_rng(zlib.crc32(f"{inst}:fscore".encode()))
    ref = sample(ref_glb, N_POINTS, rng)
    gen = sample(gen_glb, N_POINTS, rng)
    rec = {"instance": inst, "glb_sha": sha, "status": "BAD_MESH"} if ref is None or gen is None else \
        {"instance": inst, "glb_sha": sha, "status": "OK", **measure(ref, gen)}
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = cached.with_suffix(f".{os.getpid()}.tmp")   # atomic: several runs may score in parallel
    tmp.write_text(json.dumps(rec))
    os.replace(tmp, cached)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--data-root", type=Path, default=BENCH / "data")
    ap.add_argument("--instances", nargs="*")
    a = ap.parse_args()
    rows = []
    for d in sorted(p for p in a.results.iterdir() if p.is_dir() and not p.name.startswith("_")
                    and (not a.instances or p.name in a.instances)):
        i = d.name
        gen, ref = d / "glb" / f"{i}.glb", a.data_root / i / "glb" / f"{i}.glb"
        if not gen.exists() or not ref.exists():
            rows.append({"instance": i, "status": "MISSING_GLB"})
            continue
        rows.append(score(i, gen, ref))
    m = a.results / "_metrics"
    m.mkdir(exist_ok=True)
    ok = [r for r in rows if r["status"] == "OK"]
    summ = {"version": VERSION, "n": len(rows), "n_ok": len(ok), "n_points": N_POINTS, "taus": TAUS,
            **{f"{k}_mean": float(np.mean([r[k] for r in ok])) for k in
               ("fscore_1_ty", "fscore_2_ty", "normal_consistency_ty", "fscore_2_r24") if ok}}
    (m / "shape_fscore.json").write_text(json.dumps({"summary": summ, "per_instance": rows}, indent=1))
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
