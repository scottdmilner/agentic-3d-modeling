"""Free analysis #1 (2026-12-11, post hoc, exploratory): how much of the first-attempt executability gain of
B1+apiref and B1+T3 over L1_212's attempt0 comes from writing less material code? Local only, no API calls.

    python3 harness/analyze_material_confound.py   ->  runs/_analysis/material_confound.json

Material code = the script assigns a material (MAT_RE). This regex reproduces the PAPER_NOTES §5 rates on
executed iter0 scripts exactly (B1 165/208 = 79%, apiref 91/211 = 43%, T3 80/210 = 38%).
Per arm and per instance at attempt0 (first try):
  1. raw first-attempt exec, exact McNemar vs B1's attempt0 (reproduces apiref.json / t3.json);
  2. "material-neutral" exec: a failure whose failing line is in material code (failure_breakdown.py domain
     == 'material') counts as running, i.e. what exec would be if material code could never crash the script;
  3. exec stratified by whether that arm's attempt0 writes material code;
  4. failure counts by domain.
Failure domains come from each run's snapshots/attempt0/_metrics/failure_breakdown.csv.
"""
import csv
import json
import re
from math import comb
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
RUNS = PROJECT / "runs"
BASE = "20261209T020459Z_L1_g36flash_212"
ARMS = {"B1+apiref": "20261209T140746Z_B1apiref_g36flash_212", "B1+T3": "20261209T163105Z_B1T3_g36flash_212"}
MAT_RE = re.compile(r"\.materials\.append\(|\.active_material\s*=|material_slots\[.*\]\.material\s*=|"
                    r"\.data\.materials\[\d+\]\s*=")


def mcnemar(gain, loss):
    n = gain + loss
    if not n:
        return None
    k = min(gain, loss)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def load(run):
    rows = {r["instance"]: r for r in csv.DictReader(open(RUNS / run / "scores" / "per_instance.csv"))
            if r["stage"] == "attempt0"}
    fb = {r["instance"]: r for r in csv.DictReader(open(RUNS / run / "snapshots" / "attempt0" / "_metrics" /
                                                        "failure_breakdown.csv"))}
    out = {}
    for i, r in rows.items():
        p = RUNS / run / "snapshots" / "attempt0" / i / f"{i}.py"
        code = p.read_text() if p.exists() else ""
        ok = r["exec_ok"] == "True"
        dom = None if ok else (fb.get(i, {}).get("domain") or "unknown")
        out[i] = {"ok": ok, "mat_code": bool(MAT_RE.search(code)), "domain": dom, "group": r["group"],
                  "kind": None if ok else fb.get(i, {}).get("kind")}
    return out


def paired(A, B, insts, f):
    gain = sum(f(B[i]) and not f(A[i]) for i in insts)
    loss = sum(f(A[i]) and not f(B[i]) for i in insts)
    return {"n": len(insts), "A_rate": round(sum(f(A[i]) for i in insts) / len(insts), 4),
            "B_rate": round(sum(f(B[i]) for i in insts) / len(insts), 4), "B_gained": gain, "B_lost": loss,
            "p_mcnemar": mcnemar(gain, loss)}


def summarize(D, insts):
    by_mat = {}
    for flag in (True, False):
        s = [i for i in insts if D[i]["mat_code"] == flag]
        by_mat["writes_material" if flag else "no_material"] = {
            "n": len(s), "exec_rate": round(sum(D[i]["ok"] for i in s) / len(s), 4) if s else None}
    doms = {}
    for i in insts:
        if not D[i]["ok"]:
            doms[D[i]["domain"]] = doms.get(D[i]["domain"], 0) + 1
    return {"material_code_rate": round(sum(D[i]["mat_code"] for i in insts) / len(insts), 4),
            "exec_by_material_code": by_mat, "failures_by_domain": doms}


def main():
    base = load(BASE)
    ok = lambda r: r["ok"]  # noqa: E731
    neutral = lambda r: r["ok"] or r["domain"] == "material"  # noqa: E731
    report = {"note": __doc__.strip().splitlines()[0], "baseline": BASE, "material_regex": MAT_RE.pattern,
              "baseline_summary": summarize(base, sorted(base)), "arms": {}}
    for name, run in ARMS.items():
        arm = load(run)
        insts = sorted(set(base) & set(arm))
        res = {"run": run, "summary": summarize(arm, insts)}
        for sub, s in (("all", insts), ("organic", [i for i in insts if base[i]["group"] == "organic"]),
                       ("manufactured", [i for i in insts if base[i]["group"] == "manufactured"])):
            res[sub] = {"raw_exec": paired(base, arm, s, ok), "material_neutral_exec": paired(base, arm, s, neutral)}
        # stratum: instances where neither arm's first attempt writes material code (no material failure possible)
        nomat = [i for i in insts if not base[i]["mat_code"] and not arm[i]["mat_code"]]
        both = [i for i in insts if base[i]["mat_code"] and arm[i]["mat_code"]]
        res["neither_writes_material"] = paired(base, arm, nomat, ok)
        res["both_write_material"] = paired(base, arm, both, ok)
        report["arms"][name] = res
    dst = RUNS / "_analysis" / "material_confound.json"
    dst.write_text(json.dumps(report, indent=1))
    b = report["baseline_summary"]
    print(f"B1 attempt0: material code {b['material_code_rate']:.0%}, failures by domain {b['failures_by_domain']}, "
          f"exec by material code {b['exec_by_material_code']}")
    for name, r in report["arms"].items():
        print(f"\n== {name}: material code {r['summary']['material_code_rate']:.0%}, failures {r['summary']['failures_by_domain']}")
        print(f"   exec by material code {r['summary']['exec_by_material_code']}")
        for sub in ("all", "organic", "manufactured"):
            for k in ("raw_exec", "material_neutral_exec"):
                x = r[sub][k]
                print(f"   {sub:12s} {k:22s} {x['A_rate']:.3f} -> {x['B_rate']:.3f}  gained/lost {x['B_gained']}/{x['B_lost']}"
                      f"  p {x['p_mcnemar']:.3g}  (n={x['n']})")
        for k in ("neither_writes_material", "both_write_material"):
            x = r[k]
            print(f"   {k:35s} {x['A_rate']:.3f} -> {x['B_rate']:.3f}  {x['B_gained']}/{x['B_lost']}  "
                  f"p {x['p_mcnemar'] if x['p_mcnemar'] is None else round(x['p_mcnemar'], 4)}  (n={x['n']})")
    print(f"\nwrote {dst}")


if __name__ == "__main__":
    main()
