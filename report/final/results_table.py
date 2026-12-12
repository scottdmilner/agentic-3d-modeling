"""Main results table for the final report / presentation (3DCodeBench, 212 categories, g36flash).

    nice python3 report/final/results_table.py

Writes report/final/tables/main_results.{md,tex,json}. Reads only runs/<id>/scores/*.csv,
runs/<id>/summary.json and harness/categories.csv (never writes under runs/). Stdlib only.

Rerunnable: conditions whose run directory (or scores) is missing are emitted as "pending".
Run entries may be a glob (e.g. "*_B1T3_g36flash_212"); the lexicographically last match wins.

Aggregation
-----------
* Each condition = one or more (run, stage) samples. Multi-sample conditions are first averaged
  per instance over samples, then aggregated over instances.
* exec: per-instance fraction of samples with exec_ok, averaged over the instances of the
  slice (all 212 / organic / manufactured). Not conditional.
* shape/structure/topology: conditional on executing. Per instance = mean over the samples
  that executed (an instance counts as "executed" for a condition if >=1 sample executed);
  then mean or median over instances as marked. Blank metric cells are skipped.
* cost: mean over all instances of cumulative $ (creator + judge) to reach that stage.
  --init-from runs record cum_cost_usd = 0 at attempt0/iter0 because that spend was inherited
  (summary.json "inherited_cost_usd"); we add the source run's per-instance iter0 cum_cost_usd
  (source = summary.json "init_from") so every loop condition includes the shared B1 spend.
"""
import csv
import glob
import json
import statistics as st
from pathlib import Path

P = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "tables"

# ---------------------------------------------------------------- config
L1 = "20261209T020459Z_L1_g36flash_212"
CONDITIONS = [  # (label, tex label, [(run or glob, stage), ...])
    ("B0", "Single attempt", [(L1, "attempt0")]),
    ("B1", "Error retries", [(L1, "iter0")]),
    ("SC", "Error retries + self-critique", [("20261211T194453Z_SC_upstream_init_g36flash_212_or", "iter2")]),
    ("L1", "Judge + part facts", [(L1, "iter3"), ("20261209T080027Z_L1_init_g36flash_212_s2", "iter3")]),
    ("L1−facts", "Judge, renders only", [("20261209T055554Z_L1nofacts_init_g36flash_212", "iter3"),
                                 ("20261209T080027Z_L1nofacts_init_g36flash_212_s2", "iter3")]),
    ("R1−facts", "Judge + clay renders", [("20261209T094136Z_R1nofacts_init_g36flash_212_s1", "iter3"),
                                 ("20261209T094136Z_R1nofacts_init_g36flash_212_s2", "iter3")]),
    ("B0+apiref", "Single attempt + API docs", [("20261209T140746Z_B1apiref_g36flash_212", "attempt0")]),
    ("B1+apiref", "Error retries + API docs", [("20261209T140746Z_B1apiref_g36flash_212", "iter0")]),
    ("B0+T3", "Single attempt + helpers", [("*_B1T3_g36flash_212", "attempt0")]),
    ("B1+T3", "Error retries + helpers", [("*_B1T3_g36flash_212", "iter0")]),
]
# Post-retry conditions for the second common set (excludes single-attempt B0 rows).
POST_RETRY = ["B1", "SC", "L1", "L1−facts", "R1−facts", "B1+apiref", "B1+T3"]
ANALYSIS = ["facts_ablation_s1s2.json", "renders_r1_ablation.json", "apiref.json",
            "metrics_v2_facts.json", "metrics_v2_renders.json", "t3.json"]
# (key, source csv, aggregator, direction, md header, tex header, fmt)
METRICS = [
    ("cd_trueyaw", "main", "median", "↓", "CD-ty (med)", r"CD-ty", "{:.4f}"),
    ("dinov3_centered", "main", "mean", "↑", "DINOv3-c", r"DINOv3-c", "{:.3f}"),
    ("floating_parts", "main", "mean", "↓", "float", r"float", "{:.2f}"),
    ("penetrating_part_frac", "main", "mean", "↓", "pen", r"pen", "{:.3f}"),
    ("loop_bad_term_per100", "extra", "median", "↓", "badloop/100 (med)", r"badloop", "{:.2f}"),
    ("high_valence_frac", "extra", "median", "↓", "hi-val (med)", r"hi-val", "{:.4f}"),
]
GROUPS = [("all", None), ("organic", "organic"), ("manufactured", "manufactured")]


# ---------------------------------------------------------------- loading
def resolve(run):
    m = sorted(glob.glob(str(P / "runs" / run))) if any(c in run for c in "*?[") else [str(P / "runs" / run)]
    m = [Path(x) for x in m if (Path(x) / "scores/per_instance.csv").exists()
         and (Path(x) / "scores/per_instance_extra.csv").exists()]
    return m[-1] if m else None


_cache = {}


def load_run(d):
    if d in _cache:
        return _cache[d]
    main = {(r["stage"], r["instance"]): r for r in csv.DictReader(open(d / "scores/per_instance.csv"))}
    extra = {(r["stage"], r["instance"]): r for r in csv.DictReader(open(d / "scores/per_instance_extra.csv"))}
    summ = json.loads((d / "summary.json").read_text()) if (d / "summary.json").exists() else {}
    inherited = {}
    if summ.get("init_from"):
        src = resolve(summ["init_from"])
        if src is None:
            raise SystemExit(f"{d.name}: init_from source {summ['init_from']} not found; cannot fix cost")
        smain, _, _, _ = load_run(src)
        inherited = {i: float(r["cum_cost_usd"]) for (s, i), r in smain.items() if s == "iter0"}
        tot = round(sum(inherited.values()), 4)
        if abs(tot - summ.get("inherited_cost_usd", tot)) > 1e-3:
            raise SystemExit(f"{d.name}: inherited {tot} != summary {summ['inherited_cost_usd']}")
    _cache[d] = (main, extra, summ, inherited)
    return _cache[d]


def fnum(x):
    try:
        return float(x) if x not in (None, "") else None
    except ValueError:
        return None


def per_instance(samples, cats):
    """-> {instance: {'exec': frac, 'ok': bool, 'cost': $, metric: value-or-None}}, provenance"""
    loaded, prov = [], []
    for run, stage in samples:
        d = resolve(run)
        if d is None:
            return None, [f"{run} [{stage}] (pending)"]
        loaded.append((load_run(d), stage, d.name))
        prov.append(f"{d.name} [{stage}]")
    res = {}
    for inst in cats:
        ex, costs, vals = [], [], {m[0]: [] for m in METRICS}
        for (main, extra, summ, inh), stage, name in loaded:
            r = main.get((stage, inst))
            if r is None:
                raise SystemExit(f"{name}: missing row {stage}/{inst}")
            ok = r["exec_ok"] == "True"
            ex.append(ok)
            c = fnum(r["cum_cost_usd"])
            costs.append((c or 0.0) + inh.get(inst, 0.0))
            if ok:
                e = extra.get((stage, inst), {})
                for k, src, *_ in METRICS:
                    v = fnum((r if src == "main" else e).get(k))
                    if v is not None:
                        vals[k].append(v)
        rec = {"exec": sum(ex) / len(ex), "ok": any(ex), "cost": st.mean(costs)}
        for k in vals:
            rec[k] = st.mean(vals[k]) if vals[k] else None
        res[inst] = rec
    return res, prov


def aggregate(pi, insts, conditional_only):
    out = {"n_instances": len(insts)}
    ok = [i for i in insts if pi[i]["ok"]]
    out["n_exec"] = len(ok)
    out["exec"] = st.mean(pi[i]["exec"] for i in insts) if insts else None
    out["cost"] = st.mean(pi[i]["cost"] for i in insts) if insts else None
    for k, _, agg, *_ in METRICS:
        v = [pi[i][k] for i in ok if pi[i][k] is not None]
        out[k] = (st.median(v) if agg == "median" else st.mean(v)) if v else None
        out[f"n_{k}"] = len(v)
    return out


# ---------------------------------------------------------------- formatting
def fmt(v, f):
    return "–" if v is None else f.format(v)


def md_table(title, rows, show_exec):
    hdr = ["Condition", "n"] + (["exec ↑"] if show_exec else []) + \
          [f"{m[4]} {m[3]}" for m in METRICS] + ["$/inst ↓"]
    lines = [f"**{title}**", "", "| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for lab, a in rows:
        if a is None:
            lines.append("| " + " | ".join([lab, "pending"] + [""] * (len(hdr) - 2)) + " |")
            continue
        cells = [lab, str(a["n_exec"])] + ([f"{a['exec']:.4f}"] if show_exec else []) + \
                [fmt(a[m[0]], m[6]) for m in METRICS] + [fmt(a["cost"], "{:.4f}")]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


# Column key appended to every LaTeX caption so each table stands alone.
TEX_KEY_HEAD = (r"Judge conditions start from the error-retry result. "
                r"$n$: executed, scored instances.")
TEX_KEY_EXEC = r" exec: share of categories whose script ran and produced a mesh."
TEX_KEY_TAIL = (r" CD-ty: median Chamfer distance to the ground truth after a turntable-yaw search."
                r" DINOv3-c: mean DINOv3 image similarity to the ground-truth renders (re-centered)."
                r" float: mean number of parts touching no other part."
                r" pen: mean share of parts that penetrate another part."
                r" badloop: median edge loops ending at a bad vertex, per 100 edges."
                r" hi-val: median share of vertices with high valence ($\geq$6 interior, $\geq$5 boundary)."
                r" \$/inst: mean API cost per category (USD), including all earlier stages."
                r" Arrows give the better direction.")


def tex_table(title, rows, show_exec, texlab):
    arrow = {"↑": r"$\uparrow$", "↓": r"$\downarrow$"}
    hdr = ["Condition", "$n$"] + ([r"exec$\uparrow$"] if show_exec else []) + \
          [f"{m[5]}{arrow[m[3]]}" for m in METRICS] + [r"\$/inst$\downarrow$"]
    ncol = len(hdr)
    L = [r"\begin{table}[t]", r"\centering\small", r"\setlength{\tabcolsep}{3pt}",
         rf"\caption{{{title}. " + TEX_KEY_HEAD + (TEX_KEY_EXEC if show_exec else "") + TEX_KEY_TAIL + "}", r"\begin{tabular}{l" + "r" * (ncol - 1) + "}", r"\toprule",
         " & ".join(hdr) + r" \\", r"\midrule"]
    for lab, a in rows:
        tl = texlab[lab]
        if a is None:
            L.append(tl + r" & \multicolumn{" + str(ncol - 1) + r"}{c}{\emph{pending}} \\")
            continue
        cells = [tl, str(a["n_exec"])] + ([f"{a['exec']:.3f}"] if show_exec else []) + \
                [fmt(a[m[0]], m[6]) for m in METRICS] + [fmt(a["cost"], "{:.3f}")]
        L.append(" & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    return "\n".join(L)


# ---------------------------------------------------------------- main
def main():
    cats = {r["instance"]: r for r in csv.DictReader(open(P / "harness/categories.csv"))}
    assert len(cats) == 212, len(cats)
    texlab = {c[0]: c[1] for c in CONDITIONS}
    conds = []  # (label, per-instance dict or None, provenance)
    for lab, _, samples in CONDITIONS:
        pi, prov = per_instance(samples, cats)
        conds.append((lab, pi, prov))
    present = [(l, pi) for l, pi, _ in conds if pi is not None]
    common = sorted(i for i in cats if all(pi[i]["ok"] for _, pi in present))
    present_pr = [(l, pi) for l, pi in present if l in POST_RETRY]
    common_pr = sorted(i for i in cats if all(pi[i]["ok"] for _, pi in present_pr))

    sections = []  # (key, title, show_exec, rows)
    for gname, g in GROUPS:
        insts = [i for i in cats if g is None or cats[i]["group"] == g]
        rows = [(l, aggregate(pi, insts, False) if pi else None) for l, pi, _ in conds]
        sections.append((f"own_{gname}", f"Own executed instances — {gname} ({len(insts)} categories; "
                         f"exec over all {len(insts)}, other metrics over each condition's executed n)", True, rows))
    for rel in (False, True):
        for gname, g in GROUPS:
            insts = [i for i in common if (g is None or cats[i]["group"] == g)
                     and (not rel or cats[i]["reliable"] == "True")]
            rows = [(l, aggregate(pi, insts, True) if pi else None) for l, pi, _ in conds]
            tag = "reliable" if rel else "all"
            sections.append((f"common_{tag}_{gname}",
                             f"Common executed set (all conditions, incl. single attempt) — {tag} — {gname} "
                             f"(n = {len(insts)})", False, rows))
    for rel in (False, True):
        for gname, g in GROUPS:
            insts = [i for i in common_pr if (g is None or cats[i]["group"] == g)
                     and (not rel or cats[i]["reliable"] == "True")]
            rows = [(l, aggregate(pi, insts, True) if pi else None) for l, pi, _ in conds if l in POST_RETRY]
            tag = "reliable" if rel else "all"
            sections.append((f"postretry_{tag}_{gname}",
                             f"Common executed set (error-retry conditions only) — {tag} — {gname} "
                             f"(n = {len(insts)})", False, rows))

    runs_used = sorted({p.split(" [")[0] for _, _, prov in conds for p in prov})
    analysis = [a for a in ANALYSIS if (P / "runs/_analysis" / a).exists()]
    missing_analysis = [a for a in ANALYSIS if a not in analysis]
    pending = [l for l, pi, _ in conds if pi is None]
    present_labels = [l for l, _ in present]

    notes = [
        "# Main results — 3DCodeBench (212 categories), Gemini 3.6 Flash (g36flash)",
        "",
        "Generated by `report/final/results_table.py` from runs/ data. Do not hand-edit.",
        "",
        "## Runs used",
        "",
    ] + [f"- **{l}**: " + "; ".join(prov) for l, _, prov in conds] + [
        "",
        "Run IDs: " + ", ".join(f"`{r}`" for r in runs_used),
        "",
        "## Notes",
        "",
        "- Multi-sample conditions (L1, L1−facts, R1−facts: 2 samples) are averaged per instance over "
        "samples first. exec = per-instance fraction of samples that executed, averaged over instances. "
        "Shape/structure/topology: per-instance mean over executed samples (instance counts as executed "
        "if ≥1 sample executed), then mean/median over instances as marked. n = executed instances.",
        "- Shape/structure/topology metrics are conditional on execution; the *own executed* tables use "
        "different instance sets per row and are not directly comparable. The *common set* tables use "
        f"instances executed in every present condition ({', '.join(present_labels)}); n = {len(common)} "
        "(dominated by B0's executability). The common set will change when pending conditions arrive. "
        "On the common set B0 = B1 (and B0+apiref = B1+apiref) exactly: an instance that executes at attempt0 "
        "gets no error-feedback retry, so its iter0 script is the attempt0 script.",
        "- The *post-retry common set* tables restrict to the post-retry conditions "
        f"({', '.join(l for l, _ in present_pr)}) and use instances executed in every one of them; "
        f"n = {len(common_pr)}. This is the comparison for the loop/ablation rows.",
        "- CD-ty = cd_trueyaw (Chamfer, corrected yaw search), median. "
        "DINOv3-c = dinov3_centered, mean. float = floating_parts, mean. pen = penetrating_part_frac, "
        "mean. badloop/100 = loop_bad_term_per100, median. hi-val = high_valence_frac, median.",
        "- $/inst = mean cumulative USD (creator + judge) to reach that stage, over all instances of the "
        "slice. For `--init-from` runs (cum_cost_usd = 0 at attempt0/iter0 because that spend was inherited, "
        "see summary.json `inherited_cost_usd`), the source run's per-instance iter0 cum_cost_usd is added, "
        "so loop conditions include the shared attempt0 + iter0 (B1) spend.",
        "- No significance markers. Pre-registered paired tests: "
        + ", ".join(f"`runs/_analysis/{a}`" for a in analysis)
        + (f" (not yet present: {', '.join(missing_analysis)})" if missing_analysis else "") + ".",
    ]
    if pending:
        notes.append(f"- Pending (run not yet available locally): {', '.join(pending)}.")
    md = "\n".join(notes) + "\n\n" + "\n".join(md_table(t, rows, se) for _, t, se, rows in sections)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "main_results.md").write_text(md)

    tex = ["% Generated by report/final/results_table.py -- do not hand-edit.",
           "% Runs: " + ", ".join(runs_used),
           "% Requires booktabs. Pre-registered tests: " + ", ".join(f"runs/_analysis/{a}" for a in analysis), ""]
    for _, t, se, rows in sections:
        tex.append(tex_table(t.replace("—", "--").replace("$", r"\$"), rows, se, texlab))
    (OUT / "main_results.tex").write_text("\n".join(tex))

    js = {"runs_used": runs_used, "conditions": {l: {"samples": prov, "pending": pi is None} for l, pi, prov in conds},
          "common_set": common, "common_set_postretry": common_pr,
          "postretry_conditions": [l for l, _ in present_pr], "analysis_files": analysis,
          "metrics": {m[0]: {"agg": m[2], "direction": m[3]} for m in METRICS},
          "tables": {k: {"title": t, "rows": {l: a for l, a in rows}} for k, t, _, rows in sections}}
    (OUT / "main_results.json").write_text(json.dumps(js, indent=1))

    # sanity checks (known values)
    own = {l: a for l, a in sections[0][3]}
    for lab, want in [("B0", 0.5755), ("B1", 0.9811), ("B0+apiref", 0.6934)]:
        got = own[lab]["exec"] if own.get(lab) else None
        print(f"sanity {lab:10s} exec={got:.4f} expected {want} {'OK' if abs(got - want) < 6e-5 else 'MISMATCH'}")
    print(md_table(sections[0][1], sections[0][3], True))
    pr = next(x for x in sections if x[0] == "postretry_all_all")
    print(md_table(pr[1], pr[3], False))
    print(f"common_postretry n={len(common_pr)}; common n={len(common)}; pending={pending}; wrote {OUT}/main_results.{{md,tex,json}}")


if __name__ == "__main__":
    main()
