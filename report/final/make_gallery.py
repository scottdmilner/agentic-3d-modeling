#!/usr/bin/env python3
"""Qualitative render gallery: the SAME object across conditions, chosen by explicit rules.

Usage (needs Pillow; .vision-venv has it):
    nice .vision-venv/bin/python report/final/make_gallery.py [--centered] [--view Image_035] [--k 4]

Reads only existing files under runs/ and external/3dcodebench/data/ (never renders, never
writes under runs/). Writes PNG panels + README.md to report/final/gallery/.

Columns come from CONFIG below. A run given as a glob that matches nothing (e.g. the B1+T3
run before it has been pulled from the worker) is skipped with a warning, and panels that
depend on it are marked "not built" in the README. Rerun the script once the run arrives.

Selection rules are the `rule_*` functions. Every rule is deterministic: candidates are
ranked by the stated metric, ties broken by instance name; at most one instance per category
family (last CamelCase word, e.g. Staircase); reliable==True instances are
preferred (unreliable ones only fill a shortfall), and organic/manufactured are balanced
(ceil(k/2) from the group holding the top-ranked candidate, the rest from the other group,
topping up from either group if one runs short).
"""
from __future__ import annotations

import argparse
import csv
import json
import glob
import math
import os
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "report" / "final" / "gallery"

# ----------------------------------------------------------------------------- config
L1_RUN = "runs/20261209T020459Z_L1_g36flash_212"
CONFIG = {
    "runs": {  # key -> run dir (glob allowed; latest match wins)
        "L1_212": L1_RUN,
        "B1apiref": "runs/20261209T140746Z_B1apiref_g36flash_212",
        "B1T3": "runs/*_B1T3_g36flash_212",
        "L1nofacts": "runs/20261209T055554Z_L1nofacts_init_g36flash_212",
        "R1nofacts": "runs/20261209T094136Z_R1nofacts_init_g36flash_212_s1",
        # topology capability ladder (60-instance subset, OpenRouter route)
        "B1plainOR": "runs/20261209T192057Z_B1plain_or_ladder60",
        "B1instruct": "runs/20261209T192057Z_B1instruct_or_ladder60",
        "B1topofacts": "runs/20261209T192057Z_B1topofacts_or_ladder60_init",
    },
    # default columns: (label, run key, stage)
    "columns": [
        ("B0", "L1_212", "attempt0"),
        ("B1", "L1_212", "iter0"),
        ("L1", "L1_212", "iter3"),
        ("B1+apiref", "B1apiref", "iter0"),
        ("B1+T3", "B1T3", "iter0"),
    ],
    # column headers: condition label -> (what the column shows, condition code + detail)
    # column headers drawn on the images: condition label -> (what the column shows, plain-language detail).
    # No internal condition codes on the images (they stay in README.md for traceability).
    "headers": {
        "GT": ("Ground truth", "3DCodeBench reference"),
        "B0": ("First attempt", "no feedback"),
        "B1": ("After error retries", "error sent back, up to 2 retries"),
        "L1": ("After judge critique", "separate judge, up to 3 rounds"),
        "B1+apiref": ("Cheat sheet + retries", "API cheat sheet in the prompt"),
        "B1+apiref 1st try": ("Cheat sheet, first try", "API cheat sheet, no retries"),
        "B1+T3": ("Helpers + retries", "modeling helpers in the prompt"),
        # wireframe columns (4th tuple element "wire"): clay + modeled-mesh edges, report/final/render_wire.py
        "B1 wire": ("After error retries", "mesh edges"),
        # slide 8 version of panel 4: say whose step each column is
        "B1 before judge": ("Before our judge", "error retries (3DCodeBench's protocol)"),
        "L1 our judge": ("After our judge", "our separate judge, up to 3 rounds"),
        "VF": ("3DCodeBench self-critique", "their published outputs, 2 rounds"),
        "B1 shaded": ("After error retries", "rendered"),
        "B1+T3 wire": ("Helpers + retries", "mesh edges"),
        "L1 wire": ("After judge critique", "mesh edges"),
        "Ask wire": ("Asked for clean quads", "mesh edges"),
        "Repair wire": ("Topology repair", "mesh edges"),
        "Repair shaded": ("Topology repair", "rendered"),
    },
    "gt_dir": "external/3dcodebench/data",
    "view": "Image_035",  # eval views are Image_005/015/025/035 (4 turntable azimuths)
    "panel_width": 1600,
}

# ----------------------------------------------------------------------------- data
RUNS: dict[str, Path | None] = {}
METRICS: dict[tuple[str, str, str], dict] = {}  # (run key, stage, inst) -> merged row


def resolve_runs():
    for key, pat in CONFIG["runs"].items():
        hits = sorted(glob.glob(str(ROOT / pat)))
        hits = [h for h in hits if (Path(h) / "scores" / "per_instance.csv").exists()]
        RUNS[key] = Path(hits[-1]) if hits else None
        if RUNS[key] is None:
            print(f"[warn] run '{key}' ({pat}) not found or not scored; skipping it")


def _num(v):
    if v in ("", None):
        return None
    if v in ("True", "False"):
        return v == "True"
    try:
        return float(v)
    except ValueError:
        return v


def load_metrics():
    for key, rd in RUNS.items():
        if rd is None:
            continue
        for fn in ("per_instance.csv", "per_instance_extra.csv"):
            p = rd / "scores" / fn
            if not p.exists():
                continue
            for row in csv.DictReader(open(p)):
                d = METRICS.setdefault((key, row["stage"], row["instance"]), {})
                for c, v in row.items():
                    d.setdefault(c, _num(v) if c not in ("stage", "instance", "group") else v)


ERRORS: dict[str, dict] = {}  # run key -> loop_results.json


def load_errors():
    for key, rd in RUNS.items():
        if rd is not None and (rd / "loop_results.json").exists():
            ERRORS[key] = json.load(open(rd / "loop_results.json"))


def failure(key, stage, inst):
    """(headline, detail, n_tries) for a failed cell, from loop_results.json iter0_attempts.
    attempt0 -> the first attempt's error; later stages -> the last iter0 attempt (judge rounds
    revert on failure, so a failed iterN means iter0 never ran)."""
    atts = ERRORS.get(key, {}).get(inst, {}).get("iter0_attempts") or []
    if not atts:
        return "Produced no mesh", "", 0
    a = atts[0] if stage == "attempt0" else atts[-1]
    n = 1 if stage == "attempt0" else len(atts)
    if a["status"] == "ERR_TIMEOUT":
        return "Timed out", "script exceeded the time limit", n
    if a["status"] == "OK":
        return "Produced no mesh", "script ran but built no geometry", n
    lines = [l.strip() for l in a.get("error", "").splitlines() if l.strip()]
    last = lines[-1] if lines else a["status"]
    etype, _, msg = last.partition(": ")
    if not msg or not re.fullmatch(r"[A-Za-z_.]+", etype):
        etype, msg = "Error", last
    msg = msg.replace("BMeshOpsModule: ", "bmesh.ops: ").replace("Error: ", "")
    return f"Crashed: {etype}", msg, n


def _cfg_int(key, name, default):
    rd = RUNS.get(key)
    if rd is None or not (rd / "config.yaml").exists():
        return default
    hit = re.search(rf"^{name}:\s*(\d+)", (rd / "config.yaml").read_text(), re.M)
    return int(hit.group(1)) if hit else default


def effort(key, stage, inst):
    """How much of the retry / judge budget a working cell used (both can stop early).
    iter0: which try produced the first running script. iterN: judge rounds held and revisions made."""
    r = ERRORS.get(key, {}).get(inst)
    if not r or stage == "attempt0" or not ok(key, stage, inst):
        return ""
    if stage == "iter0":
        n_max = 1 + _cfg_int(key, "error_retries", 2)
        return f"ran on try {len(r['iter0_attempts'])}/{n_max}"
    if r.get("topology_rounds") is not None and not r.get("verdicts"):   # topology-facts repair (no judge)
        kept = sum(t.get("kept", False) for t in r["topology_rounds"])
        return f"{len(r['topology_rounds'])}/{_cfg_int(key, 'max_iters', 2)} repair rounds · {kept} kept"
    rounds, revs, n_max = len(r.get("verdicts", [])), r.get("iters_used", 0), _cfg_int(key, "max_iters", 3)
    tail = "" if r["stop_reason"].startswith("judge_done") else ", not approved"
    return f"{rounds}/{n_max} judge rounds · {revs} revision{'s' * (revs != 1)}{tail}"


def m(key, stage, inst, col):
    return METRICS.get((key, stage, inst), {}).get(col)


def instances(key="L1_212", stage="iter0"):
    return sorted({i for (k, s, i) in METRICS if k == key and s == stage})


def info(inst):
    r = METRICS.get(("L1_212", "iter0", inst), {})
    return r.get("group", "?"), bool(r.get("reliable"))


def ok(key, stage, inst):
    return m(key, stage, inst, "exec_ok") is True


# ----------------------------------------------------------------------------- selection
def family(inst):
    """Category family = last CamelCase word (LShapedStaircase/UShapedStaircase -> Staircase)."""
    words = re.findall(r"[A-Z][a-z]*", inst.replace("_seed0", ""))
    return words[-1] if words else inst


def pick(cands, k, higher_is_better):
    """cands: list of (inst, score, extra_dict). Returns up to k, reliable first, group-balanced,
    at most one instance per category family (duplicates only fill a shortfall)."""
    sgn = -1 if higher_is_better else 1
    order = lambda c: (sgn * c[1], c[0])
    seen, uniq, dupes = set(), [], []
    for c in sorted(cands, key=order):
        (dupes if family(c[0]) in seen else uniq).append(c)
        seen.add(family(c[0]))
    if len(uniq) >= k:
        cands = uniq
    else:
        cands = uniq + dupes[: k - len(uniq)]
    rel = sorted([c for c in cands if info(c[0])[1]], key=order)
    unrel = sorted([c for c in cands if not info(c[0])[1]], key=order)
    chosen = []
    for pool in (rel, unrel):
        need = k - len(chosen)
        if need <= 0 or not pool:
            continue
        by_g = {}
        for c in pool:
            by_g.setdefault(info(c[0])[0], []).append(c)
        first_g = info(pool[0][0])[0]
        groups = [first_g] + sorted(g for g in by_g if g != first_g)
        taken = []
        quota = {g: 0 for g in groups}
        quota[first_g] = math.ceil(need / 2)
        if len(groups) > 1:
            quota[groups[1]] = need - quota[first_g]
        for g in groups:
            taken += by_g[g][: quota[g]]
        rest = sorted([c for c in pool if c not in taken], key=order)
        taken += rest[: need - len(taken)]
        chosen += sorted(taken, key=order)
    return chosen


def rule_error_feedback_rescues(k):
    """B0 (attempt0) did not run, B1 (iter0) ran. Ranked by B1 dinov3_centered (desc)."""
    c = [(i, m("L1_212", "iter0", i, "dinov3_centered"), {})
         for i in instances() if not ok("L1_212", "attempt0", i) and ok("L1_212", "iter0", i)]
    return pick([x for x in c if x[1] is not None], k, True), len(c)


def _cd_delta(i):
    a, b = m("L1_212", "iter0", i, "cd_trueyaw"), m("L1_212", "iter3", i, "cd_trueyaw")
    return None if a is None or b is None else b - a


def rule_judge_helped(k):
    """Largest cd_trueyaw decrease iter0->iter3 in L1, with dinov3_centered(iter3) >= dinov3_centered(iter0)."""
    c = []
    for i in instances():
        d = _cd_delta(i)
        if d is None or d >= 0 or not (ok("L1_212", "iter0", i) and ok("L1_212", "iter3", i)):
            continue
        if m("L1_212", "iter3", i, "dinov3_centered") < m("L1_212", "iter0", i, "dinov3_centered"):
            continue
        c.append((i, d, {}))
    return pick(c, k, False), len(c)


def rule_judge_hurt(k):
    """Largest cd_trueyaw increase iter0->iter3 in L1."""
    c = [(i, _cd_delta(i), {}) for i in instances()
         if _cd_delta(i) is not None and _cd_delta(i) > 0
         and ok("L1_212", "iter0", i) and ok("L1_212", "iter3", i)]
    return pick(c, k, True), len(c)


def rule_floating_fixed(k):
    """floating_parts > 0 at iter0 and == 0 at iter3. Ranked by iter0 floating_parts (desc)."""
    c = [(i, m("L1_212", "iter0", i, "floating_parts"), {}) for i in instances()
         if (m("L1_212", "iter0", i, "floating_parts") or 0) > 0
         and m("L1_212", "iter3", i, "floating_parts") == 0 and ok("L1_212", "iter3", i)]
    return pick(c, k, True), len(c)


def rule_apiref_first_attempt(k):
    """B0 (L1_212 attempt0) did not run; B1+apiref attempt0 ran. Ranked by apiref attempt0 dinov3_centered (desc)."""
    if RUNS["B1apiref"] is None:
        return None, 0
    c = [(i, m("B1apiref", "attempt0", i, "dinov3_centered"), {}) for i in instances()
         if not ok("L1_212", "attempt0", i) and ok("B1apiref", "attempt0", i)]
    return pick([x for x in c if x[1] is not None], k, True), len(c)


def uses_helpers(key, stage, inst):
    """True if the script calls a T3 helper (detector shared with harness/analyze_apiref.helper_calls)."""
    import sys
    sys.path.insert(0, str(ROOT / "harness"))
    from analyze_apiref import helper_calls
    p = RUNS[key] / "snapshots" / stage / inst / f"{inst}.py"
    return p.exists() and bool(helper_calls(p.read_text()))


def rule_t3_bad_terms(k):
    """Largest loop_bad_term_per100 decrease from B1 (L1_212 iter0) to B1+T3 iter0, among instances whose
    B1+T3 iter0 script actually calls a helper (fixed 2026-12-09: the earlier version had no such filter, and
    none of its four picks called a helper)."""
    if RUNS["B1T3"] is None:
        return None, 0
    c = []
    for i in instances():
        a, b = m("L1_212", "iter0", i, "loop_bad_term_per100"), m("B1T3", "iter0", i, "loop_bad_term_per100")
        if a is None or b is None or b >= a or not uses_helpers("B1T3", "iter0", i):
            continue
        c.append((i, b - a, {}))
    return pick(c, k, False), len(c)


def _bt_drop(i):
    a, b = m("B1topofacts", "iter0", i, "loop_bad_term_per100"), m("B1topofacts", "iter2", i, "loop_bad_term_per100")
    return None if a is None or b is None else b - a


def rule_topology_repair(k):
    """Topology-facts repair (ladder rung 4): largest loop_bad_term_per100 decrease from its start (iter0 = L1_212 iter0)
    to its final stage (iter2)."""
    if RUNS["B1topofacts"] is None:
        return None, 0
    c = [(i, _bt_drop(i), {}) for i in instances("B1topofacts", "iter2")
         if ok("B1topofacts", "iter2", i) and _bt_drop(i) is not None and _bt_drop(i) < 0]
    return pick(c, k, False), len(c)


def rule_repair_detail_loss(k):
    """Topology-facts repair: bad loop ends dropped, but cd_trueyaw rose the most (where the repair cost shape)."""
    if RUNS["B1topofacts"] is None:
        return None, 0
    c = []
    for i in instances("B1topofacts", "iter2"):
        a, b = m("B1topofacts", "iter0", i, "cd_trueyaw"), m("B1topofacts", "iter2", i, "cd_trueyaw")
        if ok("B1topofacts", "iter2", i) and a is not None and b is not None and b > a and (_bt_drop(i) or 0) < 0:
            c.append((i, b - a, {}))
    return pick(c, k, True), len(c)


def rule_judge_sees(k=2):
    """Instances with feedback sheets in both L1-facts and R1-facts; ranked by L1_212 iter0 floating_parts (desc)."""
    if RUNS["L1nofacts"] is None or RUNS["R1nofacts"] is None:
        return None, 0
    c = []
    for i in instances():
        if all(_sheet(key, i, s) for key, s in (("L1nofacts", "cycles_default"), ("R1nofacts", "clay"),
                                                ("R1nofacts", "part_ids"))):
            fp = m("L1_212", "iter0", i, "floating_parts")
            if fp is not None:
                c.append((i, fp, {}))
    return pick(c, k, True), len(c)


def _sheet(key, inst, name):
    rd = RUNS.get(key)
    if rd is None:
        return None
    hits = sorted(glob.glob(str(rd / "loop" / inst / "feedback_iter1" / "r*" / f"sheet_{name}.png")))
    return Path(hits[0]) if hits else None


# ----------------------------------------------------------------------------- drawing
def font(size, bold=False):
    for p in (f"/System/Library/Fonts/Supplemental/Arial{' Bold' if bold else ''}.ttf",
              "/System/Library/Fonts/Helvetica.ttc", "/Library/Fonts/Arial.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def gray_tile(size, text):
    t = Image.new("RGB", (size, size), (200, 200, 200))
    d = ImageDraw.Draw(t)
    f = font(max(14, size // 11), True)
    w = d.textlength(text, font=f)
    d.text(((size - w) / 2, size / 2 - f.size / 2), text, fill=(90, 90, 90), font=f)
    return t


def wrap(d, text, f, width, max_lines):
    lines, cur = [], ""
    for w in text.split():
        while d.textlength(w, font=f) > width:  # hard-break very long tokens
            cut = max(1, int(len(w) * width / d.textlength(w, font=f)) - 1)
            if cur:
                lines.append(cur); cur = ""
            lines.append(w[:cut]); w = w[cut:]
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= width:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".") + "…"
    return lines


def failure_tile(size, head, detail, n):
    t = Image.new("RGB", (size, size), (238, 232, 232))
    d = ImageDraw.Draw(t)
    fh, fd, fn = font(max(14, size // 13), True), font(max(12, size // 17)), font(max(11, size // 19))
    m_ = 14
    blocks = [(wrap(d, head, fh, size - 2 * m_, 2), fh, (150, 30, 30))]
    if detail:
        blocks.append((wrap(d, detail, fd, size - 2 * m_, 6), fd, (60, 60, 60)))
    if n > 1:
        blocks.append(([f"(still failing after {n} tries)"], fn, (110, 110, 110)))
    lh = lambda f: f.size + 4
    total = sum(len(ls) * lh(f) for ls, f, _ in blocks) + 10 * (len(blocks) - 1)
    y = (size - total) / 2
    for ls, f, col in blocks:
        for l in ls:
            d.text(((size - d.textlength(l, font=f)) / 2, y), l, fill=col, font=f)
            y += lh(f)
        y += 10
    return t


def render_path(key, stage, inst, centered):
    rd = RUNS[key]
    sub = "snapshots_centered" if centered else "snapshots"
    p = rd / sub / stage / inst / "renders" / f"{CONFIG['view']}.png"
    if not p.exists() and centered:
        p = rd / "snapshots" / stage / inst / "renders" / f"{CONFIG['view']}.png"
    return p


# 3DCodeBench's own visual self-critique, from the replay of the authors' published Gemini 3.5 Flash outputs
VF_RUN = ROOT / "runs" / "20261106T135631Z_replay_gemini-3.5-flash"
VF_STAGE = "text_to_3D_visual_feedback_v0"


def vf_row(inst):
    p = VF_RUN / VF_STAGE / "_metrics" / "topology.csv"
    return next((r for r in csv.DictReader(open(p)) if r["instance"] == inst), None) if p.exists() else None


def vf_cell(inst, size):
    r = vf_row(inst)
    p = VF_RUN / "centered" / VF_STAGE / inst / "renders" / f"{CONFIG['view']}.png"
    if r is None or r.get("status") != "OK" or not p.exists():
        return failure_tile(size, "No self-critique output", "their first try did not run, so self-critique never started", 0)
    return Image.open(p).convert("RGB").resize((size, size), Image.LANCZOS)


def vf_text(inst):
    r = vf_row(inst)
    if r is None or r.get("status") != "OK":
        return "no mesh to score"
    return f"{int(float(r['floating_parts']))} of {int(float(r['n_parts']))} parts floating"


WIRE_DIR = OUT / "_wire"
WIRE_JOBS: list[dict] = []


def wire_path(key, stage, inst):
    return WIRE_DIR / RUNS[key].name / stage / f"{inst}.png"


def cell_image(col, inst, size, centered):
    label, key, stage = col[:3]
    if key == "VF":
        return vf_cell(inst, size)
    if len(col) > 3 and col[3] == "wire" and ok(key, stage, inst):
        p = wire_path(key, stage, inst)
        if not p.exists():
            WIRE_JOBS.append({"script": str((RUNS[key] / "snapshots" / stage / inst / f"{inst}.py").relative_to(ROOT)),
                              "out": str(p)})
            return gray_tile(size, "run render_wire.py")
        return Image.open(p).convert("RGB").resize((size, size), Image.LANCZOS)
    if key == "GT":
        p = ROOT / CONFIG["gt_dir"] / inst / "images" / f"{CONFIG['view']}.png"
        return Image.open(p).convert("RGB").resize((size, size), Image.LANCZOS) if p.exists() else gray_tile(size, "no GT image")
    if not ok(key, stage, inst):
        return failure_tile(size, *failure(key, stage, inst))
    p = render_path(key, stage, inst, centered)
    if not p.exists():
        return gray_tile(size, "no render")
    return Image.open(p).convert("RGB").resize((size, size), Image.LANCZOS)


def fmt_cd(key, stage, inst):
    v = m(key, stage, inst, "cd_trueyaw")
    return f"Chamfer {v:.3f}" if v is not None else ""


def fmt_cd_dino(key, stage, inst):
    a, b = m(key, stage, inst, "cd_trueyaw"), m(key, stage, inst, "dinov3_centered")
    return " · ".join(s for s in (f"Chamfer {a:.3f}" if a is not None else "", f"image sim. {b:.2f}" if b is not None else "") if s)


def fmt_float(key, stage, inst):
    v, n = m(key, stage, inst, "floating_parts"), m(key, stage, inst, "n_parts")
    return f"{int(v)} of {int(n)} parts floating" if v is not None and n is not None else ""


def fmt_badterm(key, stage, inst):
    v = m(key, stage, inst, "loop_bad_term_per100")
    return f"{v:.0f} bad loop ends per 100 edges" if v is not None else ""


def fmt_badterm_cd(key, stage, inst):
    a, b = m(key, stage, inst, "loop_bad_term_per100"), m(key, stage, inst, "cd_trueyaw")
    return " · ".join(x for x in (f"{a:.0f} bad loop ends" if a is not None else "", f"Chamfer {b:.3f}" if b is not None else "") if x)


def draw_panel(name, title, subtitle, cols, rows, fmt, centered, header=True):
    """header=False: no title/subtitle/legend band (slide versions, where the slide carries the title)."""
    subtitle = PLAIN.get(name, subtitle)
    legend = LEGEND.get(fmt.__name__, "")
    cols = [("GT", "GT", "")] + [c for c in cols if c[1] in ("GT", "VF") or RUNS.get(c[1]) is not None]
    W = CONFIG["panel_width"]
    label_w, pad = 230, 10
    tile = (W - label_w - pad * (len(cols) + 1)) // len(cols)
    head_h, colh_h, metric_h = (124 if header else 0), 64, 56
    H = head_h + colh_h + len(rows) * (tile + metric_h + pad) + pad
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    if header:
        d.text((pad, 10), title, fill="black", font=font(34, True))
        d.text((pad, 56), subtitle, fill=(50, 50, 50), font=font(19))
        d.text((pad, 84), legend, fill=(110, 110, 110), font=font(17))
    fm, fr = font(18), font(20, True)

    def fit(text, size, bold):  # largest font <= size whose text fits the tile width
        while size > 12 and d.textlength(text, font=font(size, bold)) > tile - 4:
            size -= 1
        return font(size, bold)

    for j, c in enumerate(cols):
        x = label_w + pad + j * (tile + pad)
        top, sub = CONFIG["headers"].get("GT" if c[1] == "GT" else c[0], (c[0], ""))
        ft, fs = fit(top, 22, True), fit(sub, 16, False)
        d.text((x + (tile - d.textlength(top, font=ft)) / 2, head_h + 4), top, fill="black", font=ft)
        d.text((x + (tile - d.textlength(sub, font=fs)) / 2, head_h + 34), sub, fill=(100, 100, 100), font=fs)
    for r, inst in enumerate(rows):
        y = head_h + colh_h + r * (tile + metric_h + pad)
        g, rel = info(inst)
        nm = inst.replace("_seed0", "")
        d.text((pad, y + tile / 2 - 26), nm if d.textlength(nm, font=fr) < label_w - pad else nm[:16] + "…", fill="black", font=fr)
        d.text((pad, y + tile / 2 + 2), g + ("" if rel else " (reference unreliable)"), fill=(90, 90, 90), font=font(17))
        for j, c in enumerate(cols):
            x = label_w + pad + j * (tile + pad)
            im.paste(cell_image(c, inst, tile, centered), (x, y))
            if c[1] == "VF":
                t = vf_text(inst)
                ft_ = fit(t, 18, False)
                d.text((x + (tile - d.textlength(t, font=ft_)) / 2, y + tile + 6), t, fill=(30, 30, 30), font=ft_)
            elif c[1] != "GT":
                t = fmt(c[1], c[2], inst) if ok(c[1], c[2], inst) else "no mesh to score"
                ft_ = fit(t, 18, False)
                d.text((x + (tile - d.textlength(t, font=ft_)) / 2, y + tile + 6), t, fill=(30, 30, 30), font=ft_)
                e = effort(c[1], c[2], inst)
                if e:
                    fe = font(15)
                    while fe.size > 11 and d.textlength(e, font=fe) > tile:
                        fe = font(fe.size - 1)
                    d.text((x + (tile - d.textlength(e, font=fe)) / 2, y + tile + 30), e, fill=(110, 110, 110), font=fe)
    out = OUT / f"{name}.png"
    im.save(out, optimize=True)
    return out


def draw_judge_view(inst):
    W, pad = CONFIG["panel_width"], 12
    items = [("Setup 1 (default): shaded color renders, 4 turntable angles", _sheet("L1nofacts", inst, "cycles_default")),
             ("Setup 2: clay renders (no materials), turntable + front/side/top orthographic", _sheet("R1nofacts", inst, "clay")),
             ("Setup 2: each part in its own flat color, so floating or overlapping parts stand out", _sheet("R1nofacts", inst, "part_ids"))]
    ims = []
    for lab, p in items:
        s = Image.open(p).convert("RGB")
        s = s.resize((W - 2 * pad, round(s.height * (W - 2 * pad) / s.width)), Image.LANCZOS)
        ims.append((lab, s))
    head, lab_h = 96, 36
    H = head + sum(s.height + lab_h + pad for _, s in ims) + pad
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    g, rel = info(inst)
    d.text((pad, 10), f"What the judge sees: {inst.replace('_seed0', '')} ({g})", fill="black", font=font(34, True))
    d.text((pad, 56), "The images the judge receives in its first critique round, for the same script, under two render setups", fill=(70, 70, 70), font=font(19))
    y = head
    for lab, s in ims:
        d.text((pad, y + 4), lab, fill="black", font=font(22, True))
        im.paste(s, (pad, y + lab_h))
        y += lab_h + s.height + pad
    out = OUT / f"panel7_judge_view_{inst}.png"
    im.save(out, optimize=True)
    return out, [str(p.relative_to(ROOT)) for _, p in items]


# ----------------------------------------------------------------------------- on-image text
# The README states each selection rule technically; the PNGs use plain language instead.
PLAIN = {
    "panel1_error_feedback_rescues": "The first script crashed. Sending the error message back to the model "
                                     "(up to 2 retries) produced a working one.",
    "panel2_judge_helped": "A separate judge model critiqued the renders (up to 3 rounds); these shapes moved closest "
                           "to the ground truth.",
    "panel3_judge_hurt": "A separate judge model critiqued the renders (up to 3 rounds); these shapes moved furthest "
                         "from the ground truth.",
    "panel4_floating_fixed": "After error retries some parts float free of the rest. After the judge's critique, "
                             "every part is attached.",
    "panel5_apiref_first_attempt": "Without the API cheat sheet the first script crashed; with it in the prompt, "
                                   "the first script ran.",
    "panel6_t3_bad_terms": "Scripts that call our modeling helpers (box, extrude, lathe, ...): the largest drops "
                           "in edge loops that end badly.",
    "panel8_topology_repair": "We measured the model's own mesh and told it where edge loops end badly (up to 2 rounds). "
                              "Simply asking for clean quads is shown for comparison.",
    "panel9_topology_repair_cost": "Not every repair is free: here edge loops got cleaner, but the shape drifted "
                                   "furthest from the ground truth.",
}
LEGEND = {
    "fmt_cd": "Chamfer = distance from the ground-truth shape (lower is better).",
    "fmt_cd_dino": "Chamfer = distance from the ground-truth shape (lower is better). "
                   "Image sim. = similarity of the renders to the ground truth (higher is better).",
    "fmt_float": "Floating = parts that touch no other part (lower is better).",
    "fmt_badterm": "Bad loop ends = edge loops that stop at a pole of 6+ edges, a triangle or n-gon, or a broken edge (lower is better). "
                   "'Mesh edges' = gray model with its modeled edges drawn on.",
    "fmt_badterm_cd": "Bad loop ends per 100 edges (lower is better). Chamfer = distance from the ground-truth shape "
                      "(lower is better). 'Mesh edges' = gray model with its edges drawn on.",
}


# ----------------------------------------------------------------------------- main
DEFAULT = CONFIG["columns"]
PANELS = [
    ("panel1_error_feedback_rescues", "Error feedback rescues", rule_error_feedback_rescues, DEFAULT, fmt_cd,
     "B0 (first attempt) fails, B1 (traceback retries) runs. Ranked by B1 dinov3_centered, desc.",
     "dinov3_centered@B1"),
    ("panel2_judge_helped", "The judge’s critique helped", rule_judge_helped, DEFAULT, fmt_cd_dino,
     "Largest cd_trueyaw decrease B1 (iter0) -> L1 (iter3), with dinov3_centered not worse.",
     "delta cd_trueyaw (iter3-iter0)"),
    ("panel3_judge_hurt", "The judge’s critique hurt", rule_judge_hurt, DEFAULT, fmt_cd_dino,
     "Largest cd_trueyaw increase B1 (iter0) -> L1 (iter3).", "delta cd_trueyaw (iter3-iter0)"),
    ("panel4_floating_fixed", "Floating parts fixed by the judge’s critique", rule_floating_fixed, DEFAULT, fmt_float,
     "floating_parts > 0 at B1 (iter0), 0 at L1 (iter3). Ranked by iter0 floating_parts, desc.",
     "floating_parts@iter0"),
    ("panel5_apiref_first_attempt", "The API cheat sheet rescues the first attempt", rule_apiref_first_attempt,
     [("B0", "L1_212", "attempt0"), ("B1+apiref 1st try", "B1apiref", "attempt0"), ("B1", "L1_212", "iter0"),
      ("B1+apiref", "B1apiref", "iter0")], fmt_cd,
     "B0 fails; first attempt with API reference (B1+apiref attempt0) runs. Ranked by its dinov3_centered, desc.",
     "dinov3_centered@apiref attempt0"),
    ("panel6_t3_bad_terms", "Modeling helpers give cleaner quad meshes", rule_t3_bad_terms,
     [("B1 wire", "L1_212", "iter0", "wire"), ("B1+T3 wire", "B1T3", "iter0", "wire"), ("L1 wire", "L1_212", "iter3", "wire")],
     fmt_badterm, "Largest loop_bad_term_per100 decrease B1 (L1_212 iter0) -> B1+T3 iter0, among scripts that call a helper.", "delta loop_bad_term_per100"),
    ("panel8_topology_repair", "Measured topology feedback repairs the mesh", rule_topology_repair,
     [("B1 wire", "B1topofacts", "iter0", "wire"), ("Ask wire", "B1instruct", "iter0", "wire"),
      ("Repair wire", "B1topofacts", "iter2", "wire"), ("Repair shaded", "B1topofacts", "iter2")], fmt_badterm_cd,
     "Ladder rung 4 (60-instance subset, OpenRouter): largest loop_bad_term_per100 decrease from its start "
     "(iter0 = L1_212 iter0) to iter2. Ask column = rung 2 (B1+instruct iter0, its own sample).",
     "delta loop_bad_term_per100 (iter2-iter0)"),
    ("panel9_topology_repair_cost", "Where the topology repair cost shape", lambda k: rule_repair_detail_loss(2),
     [("B1 shaded", "B1topofacts", "iter0"), ("B1 wire", "B1topofacts", "iter0", "wire"),
      ("Repair wire", "B1topofacts", "iter2", "wire"), ("Repair shaded", "B1topofacts", "iter2")], fmt_badterm_cd,
     "Ladder rung 4: bad loop ends dropped (iter0 -> iter2) and cd_trueyaw rose; ranked by the cd_trueyaw increase, desc; k=2.",
     "delta cd_trueyaw (iter2-iter0)"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--centered", action="store_true", help="use snapshots_centered renders (fallback: snapshots)")
    ap.add_argument("--view", default=CONFIG["view"])
    ap.add_argument("--k", type=int, default=4)
    a = ap.parse_args()
    CONFIG["view"] = a.view
    OUT.mkdir(parents=True, exist_ok=True)
    resolve_runs()
    load_metrics()
    load_errors()

    md = ["# Qualitative gallery", "",
          f"Generated by `report/final/make_gallery.py` (view `{a.view}`, "
          f"{'snapshots_centered' if a.centered else 'snapshots'} eval renders, k={a.k}). "
          "Shaded tiles are existing eval renders (3DCodeBench fixed setup); "
          "wireframe tiles (topology panels) are clay renders with the modeled-mesh edges drawn on, made by "
          "`report/final/render_wire.py` into `report/final/gallery/_wire/`; red-tinted tile = the script produced no mesh; it shows the Python exception (or timeout) from `loop_results.json`. "
          "Selection rules are deterministic (rank by the stated metric, tie-break by instance name; "
          "reliable GT preferred; organic/manufactured balanced; at most one instance per category family "
          "(last CamelCase word, e.g. Staircase/Coral/Cactus)). CD = cd_trueyaw, DINO = dinov3_centered.", "",
          "## Runs", ""]
    for kk, rd in RUNS.items():
        md.append(f"- `{kk}`: " + (f"`{rd.relative_to(ROOT)}`" if rd else f"**missing** (`{CONFIG['runs'][kk]}`)"))
    md.append("")

    for name, title, rule, cols, fmt, sub, keyname in PANELS:
        sel, ncand = rule(a.k)
        md += [f"## {title}", "", f"Rule: {sub} Candidates passing the filter: {ncand}.", ""]
        if sel is None:
            md += ["**Not built**: a required run is missing. Rerun the script when it arrives.", ""]
            print(f"[skip] {name}: required run missing")
            continue
        if not sel:
            md += ["**Not built**: no instance satisfies the rule.", ""]
            continue
        rows = [c[0] for c in sel]
        out = draw_panel(name, title, sub, cols, rows, fmt, a.centered)
        shown = [("GT", "", "")] + [c for c in cols if RUNS.get(c[1]) is not None]
        missing = [c[0] for c in cols if RUNS.get(c[1]) is None]
        md += [f"File: `{out.relative_to(ROOT)}`", "",
               "Columns: Ground truth (`" + CONFIG["gt_dir"] + "/<inst>/images`), " +
               ", ".join(f"{c[0]} = `{RUNS[c[1]].name}` stage `{c[2]}`" for c in shown[1:]) +
               (f". Omitted (run missing): {', '.join(missing)}" if missing else "") + ".", "",
               f"| instance | group | reliable | {keyname} | " + " | ".join(f"{c[0]} exec / CD" for c in shown[1:]) + " |",
               "|" + "---|" * (4 + len(shown) - 1)]
        for inst, score, _ in sel:
            g, rel = info(inst)
            cells = []
            for c in shown[1:]:
                e = ok(c[1], c[2], inst)
                cd = m(c[1], c[2], inst, "cd_trueyaw")
                ef = effort(c[1], c[2], inst)
                cells.append(("ok" if e else "FAIL") + (f" / {cd:.4f}" if e and cd is not None else "")
                             + (f" ({ef})" if ef else ""))
            md.append(f"| {inst} | {g} | {rel} | {score:.4g} | " + " | ".join(cells) + " |")
        md.append("")
        print(f"[ok] {out.relative_to(ROOT)}: {rows}")

    # slide 8 version of panel 4: the top organic + top manufactured pick, 3 columns, no header band
    sel, _ = rule_floating_fixed(2)
    if sel:
        rows = [c[0] for c in sel]
        out = draw_panel("panel4_slide", None, "", [("VF", "VF", ""), ("B1 before judge", "L1_212", "iter0"),
                                                    ("L1 our judge", "L1_212", "iter3")], rows,
                         fmt_float, a.centered, header=False)
        md += ["## Slide version of panel 4", "", f"File: `{out.relative_to(ROOT)}`. Rows: rule_floating_fixed(2) = "
               + ", ".join(rows) + "; columns: ground truth, 3DCodeBench visual self-critique (replay of their published "
               "Gemini 3.5 Flash outputs, runs/20261106T135631Z_replay_gemini-3.5-flash, text_to_3D_visual_feedback_v0), "
               "B1 (L1_212 iter0), L1 (L1_212 iter3).", ""]
        print(f"[ok] {out.relative_to(ROOT)}: {rows}")

    # slide 11 version of panel 8: its picks minus HoneycombCoral (whose "ask" cell is only a crash tile), no header band
    sel, _ = rule_topology_repair(4)
    if sel:
        rows = [i for i in ("ArmChair_seed0", "Sink_seed0", "FruitPineapple_seed0") if i in [c[0] for c in sel]]
        cols8 = next(c for n, _, _, c, *_ in PANELS if n == "panel8_topology_repair")
        out = draw_panel("panel8_slide", None, "", cols8, rows, fmt_badterm_cd, a.centered, header=False)
        md += ["## Slide version of panel 8", "", f"File: `{out.relative_to(ROOT)}`. Rows: the panel 8 picks except "
               "HoneycombCoral (its B1+instruct script crashed), two clear repairs then one with a shape cost: "
               + ", ".join(rows) + ".", ""]
        print(f"[ok] {out.relative_to(ROOT)}: {rows}")

    md += ["## What the judge sees", "",
           "Rule: instances with round-1 feedback sheets in both L1−facts and R1−facts (s1); "
           "ranked by L1_212 iter0 floating_parts (desc), one per group, reliable preferred.", ""]
    sel, ncand = rule_judge_sees(2)
    if not sel:
        md += ["**Not built**: feedback runs or sheets missing.", ""]
    else:
        for inst, score, _ in sel:
            out, srcs = draw_judge_view(inst)
            g, rel = info(inst)
            md += [f"- `{out.relative_to(ROOT)}`: {inst} ({g}, reliable={rel}), iter0 floating_parts={score:.0f}. "
                   "Sources: " + ", ".join(f"`{s}`" for s in srcs)]
            print(f"[ok] {out.relative_to(ROOT)}")
        md.append("")
    if WIRE_JOBS:
        WIRE_DIR.mkdir(parents=True, exist_ok=True)
        (WIRE_DIR / "jobs.json").write_text(json.dumps(WIRE_JOBS, indent=1))
        md += ["**Wireframe tiles missing**: run `python3 report/final/render_wire.py`, then rerun this script.", ""]
        print(f"[todo] {len(WIRE_JOBS)} wireframe tiles missing -> {WIRE_DIR / 'jobs.json'}; run render_wire.py, then rerun")
    (OUT / "README.md").write_text("\n".join(md))
    print(f"[ok] {(OUT / 'README.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
