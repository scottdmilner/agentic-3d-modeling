"""Judge feedback analysis (exploratory, post hoc): what the loop judge complains about, how that differs by
condition / group / round, and which kinds of feedback are followed by held-out improvement. Local only, no API
or LLM calls, standard library only, deterministic.

    nice python3 harness/judge_trace_analysis.py [--runs <run dirs...>] [--out runs/_analysis/judge_traces.json]
                                                 [--show-sample 20]

Inputs per run (read-only): loop/<inst>/iter<k>.verdict.json, loop/<inst>/feedback_iter<k>/part_report.json,
loop_results.json (stop reasons), snapshots/<stage>/<inst>/<inst>.py, scores/per_instance.csv and
scores/per_instance_extra.csv. Stage convention (as in judge_calibration.py): verdict k reviews the script at
stage iter<k-1>; if it is not done and the revision executes, that revision is stage iter<k>. So feedback k is
related to the held-out change iter<k-1> -> iter<k>. The revision made after round-3 feedback is never judged.

Issue taxonomy: hand-designed keyword/regex rules (RULES below, designed from ~45 sampled issues), applied to the
issue's "part" + "problem" text (not the suggestion, which describes the fix). Multi-label; the primary label is
the first matching rule in RULES order. Unmatched issues are "unclassified" and reported as coverage.

Unit caveat: a "round" row is (run, instance, round). The six runs share iter0 and categories, so the same
instance appears in many rows. Sign tests below are therefore done at the INSTANCE level (mean delta per instance
over all its rows in the subset); pooled-row Spearman rhos are descriptive only (p overstated by clustering).
Builds on harness/judge_calibration.py (score-vs-GT validity) and harness/gaming_audit.py (mechanism labels);
does not repeat them.
"""

import argparse
import csv
import difflib
import json
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness"))
from judge_calibration import fnum, mann_whitney, spearman  # noqa: E402
from gaming_audit import faces, sign_test_p  # noqa: E402

RUNS = {  # run id -> condition
    "20261209T020459Z_L1_g36flash_212": "L1",
    "20261209T080027Z_L1_init_g36flash_212_s2": "L1",
    "20261209T055554Z_L1nofacts_init_g36flash_212": "L1-facts",
    "20261209T080027Z_L1nofacts_init_g36flash_212_s2": "L1-facts",
    "20261209T094136Z_R1nofacts_init_g36flash_212_s1": "R1-facts",
    "20261209T094136Z_R1nofacts_init_g36flash_212_s2": "R1-facts",
}

# Ordered: earlier = higher priority for the primary label. Applied case-insensitively to part + " | " + problem.
RULES = [
    ("floating_disconnected", r"float|detach|disconnect|unattach|not (?:physically |properly |fully )?(?:attach|connect|touch)"
                              r"|hover|mid-?air|suspend|\bgaps?\b|loose|separat(?:ed|e from)|isolated|\bislands?\b"
                              r"|does(?:n't| not) (?:reach|touch|meet|connect)|stop(?:s)? short|not joined|unjoined"),
    ("interpenetration", r"penetrat|(?<!self-)(?<!self )intersect|clip|buried|embedded|jammed|poke[sd]? through|stick(?:s|ing)? through"
                         r"|overlap|inside (?:the|another)|sunk"),
    ("missing_part", r"missing|\blacks?\b|lacking|absent|omitted|no (?:visible |distinct |clear )?\w+ (?:is|are) (?:present|visible)"
                     r"|has no |there (?:is|are) no |without (?:a|any)\b|not (?:present|included|modeled)"),
    ("orientation_pose", r"orient|rotat|upside|tilt|facing|faces (?:up|down|sideways|the)|points? (?:up|down|sideways|straight)"
                         r"|sideways|horizontal(?:ly)? instead|vertical(?:ly)? instead|backward|inverted|flipped|angled|direction"),
    ("proportion_scale", r"proportion|scale|\bsize\b|(?:too|very|extremely|overly|excessively|far too|much too|significantly)"
                         r" (?:\w+ )?(?:large|big|small|tiny|thin|thick|long|short|wide|narrow|tall|deep|shallow|high|low)"
                         r"|oversized|undersized|tiny|huge|massive|disproportion|ratio|dwarf|stubby|stumpy|squat"
                         r"|\b(?:height|width|length|thickness|diameter|radius)\b"),
    ("count_arrangement_symmetry", r"symmetr|uneven|irregular(?:ly)? (?:spac|distrib)|spacing|arrang|distribut|sparse|dense|density"
                                   r"|number of|too (?:many|few)|only (?:one|two|three|four|\d)|count|evenly|cluster|layout|spiral"),
    ("surface_mesh_quality", r"artifact|distort|pinch|tear|non-?manifold|normals?\b|jagged|faceted|low-?poly|shading"
                             r"|smooth|\brough\b|bumpy|texture|noise|displacement|seam|crease|self-?intersect|glitch|messy"
                             r"|segment(?:ed|s)? (?:look|visible)|polygon|resolution"),
    ("shape_silhouette", r"shape|silhouette|resembl|looks? like|reads? as|appear(?:s|ance)? (?:as|like)|rather than|instead of"
                         r"|blocky|primitive|crude|simplistic|simple|basic|generic|box(?:y|es)?\b|cylind|spher|cube|flat"
                         r"|straight|rigid|angular|curv|profile|contour|organic|form\b|outline|geometric"),
    ("grounding_support", r"floor|ground|\bz ?= ?0|base (?:does|is)|stand(?:s|ing)?\b|support|rest(?:s|ing)? on|balance|tipping"),
    ("material_color", r"\bcolou?r(?:s|ed)?\b|\bmaterials?\b|paint|glossy|shiny|matte|transparen|opaque|\bhue\b|tint|shader"),
]
# Manual spot-check of the primary label (done 2026-12-09 on --show-sample 20 --seed 7 with these RULES; seed 0 was
# used to tune the rules). Judged by reading part + problem.
SPOTCHECK = {"seed": 7, "n": 20, "primary_correct": 14, "any_label_correct": 18,
             "floating_rule_precision": "4/4 floating-primary issues in the sample were floating complaints",
             "main_confusions": "'lacks X' read as missing_part when it is a shape/detail complaint; 'spiral'/'sparse'"
                                " read as arrangement; descriptive size words read as proportion"}
RULES_C = [(n, re.compile(p, re.I)) for n, p in RULES]
FACTS_REF = re.compile(r"measured|\bfacts?\b|statistic|reported|\breport\b|part[ -]?ids?\b|\bpart \d+\b|islands?\b"
                       r"|floating parts|penetrating parts|\d+ (?:separate |floating |disconnected )?parts", re.I)
NUMERIC = re.compile(r"\d")
# what fix the judge asks for on floating complaints (suggestion text): push parts into each other vs make them touch
SUG_EMBED = re.compile(r"embed|intersect|\bsink|sunk|penetrat|inside|overlap|bur(?:y|ied)|(?:push|sink|move)\w* (?:\w+ )?into", re.I)
SUG_FUSE = re.compile(r"merge|\bjoin(?! ?t)|boolean union|single (?:continuous |unified )?mesh|one mesh|weld", re.I)
SUG_TOUCH = re.compile(r"flush|\btouch|rest(?:s|ing)? (?:on|against)|sit(?:s|ting)? (?:on|directly)|contact|snap|align|lower|extend|reposition|move", re.I)
GENERIC_PART = re.compile(r"^\s*(?:entire|overall|whole|general|global|all|model|object|assembly|structure|geometry"
                          r"|entire (?:model|object|assembly|structure)|overall (?:shape|structure|model|form|geometry))\b", re.I)
IDENT = re.compile(r"\b[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+\b")
METRICS = [("cd_trueyaw", -1), ("dinov3_centered", +1), ("fscore_2_ty", +1), ("floating_parts", -1),
           ("penetrating_part_frac", -1)]  # sign: +1 higher is better
TOK = re.compile(r"[a-z]+")
STOP = set("the a an of and or to is are in on with from its it this that be at as by for into than rather not no "
           "part parts".split())


def classify(text):
    labels = [n for n, rx in RULES_C if rx.search(text)]
    return labels or ["unclassified"]


def toks(s):
    return {t for t in TOK.findall((s or "").lower()) if t not in STOP and len(t) > 2}


def jacc(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def load_csv(p):
    return {(r["stage"], r["instance"]): r for r in csv.DictReader(open(p))} if p.exists() else {}


def script(run, stage, inst):
    p = run / "snapshots" / stage / inst / f"{inst}.py"
    return p.read_text() if p.exists() else None


def sim(a, b):
    if a is None or b is None:
        return None
    if a == b:
        return 1.0
    return difflib.SequenceMatcher(None, a.splitlines(), b.splitlines(), autojunk=False).ratio()


def is_ok(r):
    return bool(r) and r.get("exec_ok") in ("1", "True", "true")


def collect(run, cond):
    per = load_csv(run / "scores" / "per_instance.csv")
    ext = load_csv(run / "scores" / "per_instance_extra.csv")
    res = json.loads((run / "loop_results.json").read_text())
    verdicts, rounds = [], []
    for inst_dir in sorted((run / "loop").iterdir()):
        if not inst_dir.is_dir():
            continue
        inst = inst_dir.name
        stop = (res.get(inst) or {}).get("stop_reason") or ""
        prev_issues = None
        for k in (1, 2, 3):
            vf = inst_dir / f"iter{k}.verdict.json"
            if not vf.exists():
                break
            v = json.loads(vf.read_text())
            pr_path = inst_dir / f"feedback_iter{k}" / "part_report.json"
            pr = json.loads(pr_path.read_text()) if pr_path.exists() else {}
            judged = script(run, f"iter{k - 1}", inst) or ""
            row0 = per.get((f"iter{k - 1}", inst)) or {}
            issues = []
            for i, it in enumerate(v.get("issues") or []):
                part, prob, sug = str(it.get("part") or ""), str(it.get("problem") or ""), str(it.get("suggestion") or "")
                labels = classify(part + " | " + prob)
                idents = set(IDENT.findall(part + " " + prob + " " + sug))
                issues.append({
                    "idx": i, "part": part, "problem": prob, "suggestion": sug,
                    "severity": (it.get("severity") or "?").lower(), "labels": labels, "primary": labels[0],
                    "has_suggestion": len(sug.strip()) >= 10,
                    "numeric": bool(NUMERIC.search(sug + " " + prob)),
                    "generic_part": bool(GENERIC_PART.search(part)) or not part.strip(),
                    "names_script_object": any(x in judged for x in idents),
                    "facts_ref": bool(FACTS_REF.search(prob + " " + sug)),
                    "repeat": None,
                })
            if prev_issues is not None and not v.get("done"):
                for it in issues:  # same primary label and overlapping part/problem words as a previous-round issue
                    pt, pb = toks(it["part"]), toks(it["problem"])
                    it["repeat"] = any(q["primary"] == it["primary"] and (jacc(pt, toks(q["part"])) >= 0.34
                                                                         or jacc(pb, toks(q["problem"])) >= 0.3)
                                       for q in prev_issues)
            rec = {"run": run.name, "cond": cond, "inst": inst, "round": k, "done": bool(v.get("done")),
                   "group": row0.get("group"), "scores": v.get("scores") or {}, "issues": issues,
                   "n_issues": len(issues), "parse_error": bool(v.get("parse_error")),
                   "judged_ok": is_ok(row0),
                   "pr_floating": fnum(pr.get("floating_parts")), "pr_pen": fnum(pr.get("penetrating_part_frac")),
                   "pr_parts": fnum(pr.get("n_parts"))}
            verdicts.append(rec)
            if not v.get("done"):
                r0, r1 = per.get((f"iter{k - 1}", inst)), per.get((f"iter{k}", inst))
                e0, e1 = ext.get((f"iter{k - 1}", inst)) or {}, ext.get((f"iter{k}", inst)) or {}
                s0, s1 = judged, script(run, f"iter{k}", inst)
                failed = stop == f"revision_failed@{k}"
                rr = {"run": run.name, "cond": cond, "inst": inst, "round": k, "group": rec["group"],
                      "outcome": "revision_failed" if failed else ("identical" if s0 == s1 else "revised"),
                      "script_sim": None if failed else sim(s0, s1),
                      "n_issues": len(issues), "n_high": sum(i["severity"] == "high" for i in issues),
                      "frac_numeric": st.mean([i["numeric"] for i in issues]) if issues else 0.0,
                      "frac_names_obj": st.mean([i["names_script_object"] for i in issues]) if issues else 0.0,
                      "frac_generic": st.mean([i["generic_part"] for i in issues]) if issues else 0.0,
                      "labels": sorted({l for i in issues for l in i["labels"]}),
                      "primaries": sorted({i["primary"] for i in issues}),
                      "first_primary": issues[0]["primary"] if issues else "none",
                      "deltas": {}}
                if is_ok(r0) and is_ok(r1) and not failed:
                    for m, _ in METRICS:
                        src0, src1 = (e0, e1) if m == "fscore_2_ty" else (r0, r1)
                        a, b = fnum(src0.get(m)), fnum(src1.get(m))
                        rr["deltas"][m] = None if a is None or b is None else b - a
                    f0, f1 = fnum(r0.get("floating_parts")), fnum(r1.get("floating_parts"))
                    p0, p1 = fnum(r0.get("n_parts")), fnum(r1.get("n_parts"))
                    fa0, fa1 = faces(run, f"iter{k - 1}", inst), faces(run, f"iter{k}", inst)
                    rr.update(floating0=f0, floating1=f1, parts0=p0, parts1=p1, faces0=fa0, faces1=fa1)
                    rr["mechanism"] = mechanism(f0, f1, p0, p1, fa0, fa1, r0, r1)
                rounds.append(rr)
            prev_issues = issues if not v.get("done") else None
    return verdicts, rounds


def mechanism(f0, f1, p0, p1, fa0, fa1, r0, r1):
    """Per-round version of gaming_audit.py's labels (same thresholds)."""
    if not f0 or f1 is None:
        return "no_floating_before"
    if f1 >= f0:
        return "unchanged"
    labels = []
    if p0 and p1 is not None and p0 - p1 >= f0 - f1 and fa0 and fa1 is not None and fa1 <= 0.9 * fa0:
        labels.append("deleted")
    pen = (fnum(r1.get("penetrating_part_frac")) or 0) - (fnum(r0.get("penetrating_part_frac")) or 0)
    bur = (fnum(r1.get("buried_area_frac")) or 0) - (fnum(r0.get("buried_area_frac")) or 0)
    if pen > 0.10 or bur > 0.05:
        labels.append("sunk")
    if p1 == 1 and (p0 or 0) >= 5:
        labels.append("fused")
    return "+".join(labels) if labels else "attached"


# ---------------------------------------------------------------- summaries

def r4(x):
    return None if x is None else round(x, 4)


def inst_sign(rows, metric, sign):
    """Instance-level sign test: mean delta per (instance) over rows, better/worse/tie."""
    by = {}
    for r in rows:
        d = r["deltas"].get(metric)
        if d is not None:
            by.setdefault(r["inst"], []).append(d)
    means = [st.mean(v) for v in by.values()]
    b = sum(1 for m in means if m * sign > 1e-9)
    w = sum(1 for m in means if m * sign < -1e-9)
    allv = [d for v in by.values() for d in v]
    return {"n_rows": len(allv), "n_inst": len(means), "better": b, "worse": w, "tie": len(means) - b - w,
            "p": r4(sign_test_p(b, w)) if b + w else None,
            "median_delta": r4(st.median(allv)) if allv else None, "mean_delta": r4(st.mean(allv)) if allv else None}


def taxonomy_counts(issues):
    n = len(issues)
    prim, anyl = {}, {}
    for i in issues:
        prim[i["primary"]] = prim.get(i["primary"], 0) + 1
        for l in i["labels"]:
            anyl[l] = anyl.get(l, 0) + 1
    names = [r[0] for r in RULES] + ["unclassified"]
    return {"n_issues": n,
            "primary_share": {k: r4(prim.get(k, 0) / n) if n else None for k in names},
            "any_share": {k: r4(anyl.get(k, 0) / n) if n else None for k in names}}


def instance_share(verdicts, label):
    """Share of instances (per run, then averaged) with >= 1 sent-back issue carrying the label."""
    per_run = {}
    for v in verdicts:
        if v["done"]:
            continue
        s = per_run.setdefault(v["run"], {})
        s[v["inst"]] = s.get(v["inst"], False) or any(label in i["labels"] for i in v["issues"])
    vals = [sum(d.values()) / len(d) for d in per_run.values() if d]
    return r4(st.mean(vals)) if vals else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=Path, nargs="+", default=[ROOT / "runs" / r for r in RUNS])
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "_analysis" / "judge_traces.json")
    ap.add_argument("--show-sample", type=int, default=0, help="print N random classified issues for spot-checks")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    V, R = [], []
    for run in a.runs:
        run = run.resolve()
        v, r = collect(run, RUNS.get(run.name, "?"))
        V += v
        R += r
    sent = [v for v in V if not v["done"] and v["judged_ok"]]
    iss = [dict(i, cond=v["cond"], group=v["group"], round=v["round"], run=v["run"], inst=v["inst"])
           for v in sent for i in v["issues"]]
    out = {"runs": {r.name: RUNS.get(r.name, "?") for r in a.runs}, "rules": RULES, "spotcheck": SPOTCHECK, "facts_ref_rule": FACTS_REF.pattern,
           "n_verdicts": len(V), "n_sent_back": len(sent), "n_issues_sent_back": len(iss),
           "n_parse_errors": sum(v["parse_error"] for v in V)}

    # 1. taxonomy + coverage, by condition / group / round
    tax = {"all": taxonomy_counts(iss)}
    for c in ("L1", "L1-facts", "R1-facts"):
        tax[f"cond={c}"] = taxonomy_counts([i for i in iss if i["cond"] == c])
    for g in ("organic", "manufactured"):
        tax[f"group={g}"] = taxonomy_counts([i for i in iss if i["group"] == g])
    for k in (1, 2, 3):
        tax[f"round={k}"] = taxonomy_counts([i for i in iss if i["round"] == k])
    out["taxonomy"] = tax
    out["instance_share_with_label"] = {
        c: {l: instance_share([v for v in V if v["cond"] == c and v["judged_ok"]], l) for l, _ in RULES}
        for c in ("L1", "L1-facts", "R1-facts")}
    feat = {}
    for c in ("all", "L1", "L1-facts", "R1-facts"):
        sub = [i for i in iss if c == "all" or i["cond"] == c]
        n = len(sub)
        feat[c] = {"n": n, **{f: r4(sum(bool(i[f]) for i in sub) / n) for f in
                              ("has_suggestion", "numeric", "generic_part", "names_script_object", "facts_ref")},
                   "severity": {s: r4(sum(i["severity"] == s for i in sub) / n) for s in ("high", "medium", "low")},
                   "issues_per_sent_back": r4(n / max(1, sum(1 for v in sent if c == "all" or v["cond"] == c)))}
    out["issue_features"] = feat
    sug = {}
    for c in ("all", "L1", "L1-facts", "R1-facts"):
        sub = [i for i in iss if "floating_disconnected" in i["labels"] and (c == "all" or i["cond"] == c)]
        n = len(sub)
        sug[c] = {"n": n, "embed": r4(sum(bool(SUG_EMBED.search(i["suggestion"])) for i in sub) / n) if n else None,
                  "fuse": r4(sum(bool(SUG_FUSE.search(i["suggestion"])) for i in sub) / n) if n else None,
                  "touch_or_move_only": r4(sum(bool(SUG_TOUCH.search(i["suggestion"])) and not SUG_EMBED.search(i["suggestion"])
                                               and not SUG_FUSE.search(i["suggestion"]) for i in sub) / n) if n else None}
    out["floating_issue_suggested_fix"] = sug

    # 2. repeats across rounds
    rep = {}
    for c in ("all", "L1", "L1-facts", "R1-facts"):
        sub = [i for i in iss if i["repeat"] is not None and (c == "all" or i["cond"] == c)]
        byl = {}
        for i in sub:
            byl.setdefault(i["primary"], []).append(i["repeat"])
        rep[c] = {"n_issues_round2plus": len(sub), "repeat_share": r4(st.mean([i["repeat"] for i in sub])) if sub else None,
                  "by_primary": {l: {"n": len(x), "repeat_share": r4(st.mean(x))} for l, x in sorted(byl.items()) if len(x) >= 10}}
    out["repeats"] = rep

    # 3. good feedback: held-out change per round, by label / features
    rev = [r for r in R if r["outcome"] == "revised" and r["deltas"]]
    out["revision_outcomes"] = {c: {o: sum(1 for r in R if r["outcome"] == o and (c == "all" or r["cond"] == c))
                                    for o in ("revised", "identical", "revision_failed")}
                                for c in ("all", "L1", "L1-facts", "R1-facts")}
    sims = [r["script_sim"] for r in rev if r["script_sim"] is not None]
    out["script_similarity"] = {"n": len(sims), "median": r4(st.median(sims)),
                                "share_ge_0.95": r4(sum(s >= 0.95 for s in sims) / len(sims)),
                                "share_lt_0.5": r4(sum(s < 0.5 for s in sims) / len(sims))}
    out["all_revisions"] = {m: inst_sign(rev, m, s) for m, s in METRICS}
    by_label = {}
    for l in [x[0] for x in RULES] + ["unclassified"]:
        with_l = [r for r in rev if l in r["labels"]]
        prim = [r for r in rev if r["first_primary"] == l]
        if len(with_l) < 10:
            continue
        by_label[l] = {"any_issue": {m: inst_sign(with_l, m, s) for m, s in METRICS},
                       "top_issue": {m: inst_sign(prim, m, s) for m, s in METRICS} if len(prim) >= 10 else None,
                       "vs_without_cd_MW": mann_whitney([r["deltas"].get("cd_trueyaw") for r in with_l],
                                                        [r["deltas"].get("cd_trueyaw") for r in rev if l not in r["labels"]]),
                       "vs_without_dino_MW": mann_whitney([r["deltas"].get("dinov3_centered") for r in with_l],
                                                          [r["deltas"].get("dinov3_centered") for r in rev if l not in r["labels"]])}
    out["by_label"] = by_label
    feats = {}
    for f in ("n_issues", "n_high", "frac_numeric", "frac_names_obj", "frac_generic", "script_sim", "round"):
        feats[f] = {m: spearman([r[f] for r in rev], [r["deltas"].get(m) for r in rev]) for m, _ in METRICS}
    out["feature_spearman_pooled_rows"] = feats
    for name, pred in (("numeric_all", lambda r: r["frac_numeric"] == 1), ("numeric_none", lambda r: r["frac_numeric"] == 0),
                       ("sim_ge_0.95", lambda r: (r["script_sim"] or 0) >= 0.95),
                       ("sim_lt_0.5", lambda r: r["script_sim"] is not None and r["script_sim"] < 0.5)):
        out.setdefault("by_feature_subset", {})[name] = {m: inst_sign([r for r in rev if pred(r)], m, s) for m, s in METRICS}
    for k in (1, 2, 3):
        out.setdefault("by_round", {})[k] = {m: inst_sign([r for r in rev if r["round"] == k], m, s) for m, s in METRICS}
    for c in ("L1", "L1-facts", "R1-facts"):
        out.setdefault("by_cond", {})[c] = {m: inst_sign([r for r in rev if r["cond"] == c], m, s) for m, s in METRICS}
    for g in ("organic", "manufactured"):
        out.setdefault("by_group", {})[g] = {m: inst_sign([r for r in rev if r["group"] == g], m, s) for m, s in METRICS}
    mech = {}
    for r in rev:
        if r.get("mechanism") and r["mechanism"] != "no_floating_before":
            for m in r["mechanism"].split("+"):
                mech.setdefault(m, []).append(r)
    out["mechanism_per_round"] = {m: {"n_rows": len(x), "cd": inst_sign(x, "cd_trueyaw", -1),
                                      "pen": inst_sign(x, "penetrating_part_frac", -1)} for m, x in mech.items()}
    fl = [r for r in rev if "floating_disconnected" in r["labels"] and r.get("mechanism") not in (None, "no_floating_before")]
    out["floating_feedback_mechanisms"] = {c: {m: sum(1 for r in fl if (c == "all" or r["cond"] == c) and m in r["mechanism"].split("+"))
                                               for m in ("attached", "sunk", "fused", "deleted", "unchanged")}
                                           for c in ("all", "L1", "L1-facts", "R1-facts")}

    # 4. accept vs send back, and false alarms (against the loop's own part_report, which the judge's world allows)
    acc = {}
    for c in ("L1", "L1-facts", "R1-facts"):
        vs = [v for v in V if v["cond"] == c and v["judged_ok"]]
        d = {"n": len(vs)}
        for k in (1, 2, 3):
            vk = [v for v in vs if v["round"] == k]
            d[f"accept_rate_round{k}"] = r4(sum(v["done"] for v in vk) / len(vk)) if vk else None
            d[f"n_round{k}"] = len(vk)
        r1 = [v for v in vs if v["round"] == 1 and v["pr_floating"] is not None]
        fz = [v for v in r1 if v["pr_floating"] == 0]
        fp = [v for v in r1 if v["pr_floating"] > 0]
        d["round1_accept_if_no_floating"] = {"n": len(fz), "rate": r4(sum(v["done"] for v in fz) / len(fz)) if fz else None}
        d["round1_accept_if_floating"] = {"n": len(fp), "rate": r4(sum(v["done"] for v in fp) / len(fp)) if fp else None}
        d["round1_floating_MW_accept_vs_back"] = mann_whitney([v["pr_floating"] for v in r1 if v["done"]],
                                                              [v["pr_floating"] for v in r1 if not v["done"]])
        d["round1_parts_MW_accept_vs_back"] = mann_whitney([v["pr_parts"] for v in r1 if v["done"]],
                                                           [v["pr_parts"] for v in r1 if not v["done"]])
        fl_iss = [(v, i) for v in vs if not v["done"] for i in v["issues"] if "floating_disconnected" in i["labels"]
                  and v["pr_floating"] is not None]
        d["floating_complaints"] = len(fl_iss)
        d["floating_complaint_when_measured_0"] = sum(1 for v, _ in fl_iss if v["pr_floating"] == 0)
        d["floating_complaint_when_single_part"] = sum(1 for v, _ in fl_iss if v["pr_parts"] == 1)
        pen_iss = [(v, i) for v in vs if not v["done"] for i in v["issues"] if "interpenetration" in i["labels"]
                   and v["pr_pen"] is not None]
        d["penetration_complaints"] = len(pen_iss)
        d["penetration_complaint_when_measured_0"] = sum(1 for v, _ in pen_iss if v["pr_pen"] == 0)
        dv = [v for v in vs if v["done"]]
        d["accepted_with_floating"] = {"n": len(dv), "with_floating_gt0": sum(1 for v in dv if (v["pr_floating"] or 0) > 0)}
        sc = {}
        for v in dv:
            key = json.dumps(v["scores"], sort_keys=True)
            sc[key] = sc.get(key, 0) + 1
        top = sorted(sc.items(), key=lambda x: -x[1])[:3]
        d["accepted_top_score_vectors"] = [{"scores": json.loads(k), "n": n} for k, n in top]
        d["accepted_with_issues"] = sum(1 for v in dv if v["n_issues"])
        d["accepted_issue_severity"] = {sv: sum(i["severity"] == sv for v in dv for i in v["issues"])
                                        for sv in ("high", "medium", "low")}
        canned = [{"prompt_match": 7, "completeness": 7, "proportion": p, "connectivity": 7, "detail": 6} for p in (7, 6)]
        d["accepted_canned_7776_share"] = r4(sum(v["scores"] in canned for v in dv) / len(dv)) if dv else None
        acc[c] = d
    out["accept"] = acc

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1))
    t = tax["all"]
    print(f"{len(V)} verdicts, {len(sent)} sent back, {len(iss)} issues; unclassified {t['primary_share']['unclassified']}")
    for k, v in t["primary_share"].items():
        print(f"  {k:28s} primary {v}  any {t['any_share'][k]}")
    print("revision outcomes", out["revision_outcomes"]["all"], "script sim", out["script_similarity"])
    print("all revisions", {m: (x['better'], x['worse'], x['p']) for m, x in out["all_revisions"].items()})
    print(f"wrote {a.out}")
    if a.show_sample:
        rnd = random.Random(a.seed)
        for i in rnd.sample([i for i in iss if i["primary"] != "unclassified"], a.show_sample):
            print(f"--- {i['labels']} {i['run'][:16]} {i['inst']} r{i['round']}\n   {i['part']} | {i['problem']}")


if __name__ == "__main__":
    main()
