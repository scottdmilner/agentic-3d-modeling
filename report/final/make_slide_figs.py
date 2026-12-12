"""Figures for the final presentation (Google Slides, stock theme). Run with .vision-venv/bin/python.

Every number is read from runs/_analysis/*.json or recomputed from runs/*/scores; nothing is typed in by hand.
  fig_exec_ladder.png   slide 6  first-attempt executability by tool condition and group (apiref.json, t3.json)
  fig_forest_chamfer.png slide 8 loop effect vs feedback-variant effect on Chamfer (facts_ablation_s1s2.json,
                                 renders_r1_ablation.json)
  fig_t3_split.png      slide 9  B1+T3 vs no helpers, split by whether the iter0 script calls a helper
                                 (recomputed with harness/analyze_apiref.load, plan t3)
  fig_judge_winloss.png  slide 9  win/loss version of the forest plot (the forest plot is kept as a backup)
  fig_topology_ladder.png slide 11 what moves topology: judge loop, helpers, instruction, own-output topology facts
Output: report/final/figs/, plus figs/slide_figs_numbers.json with every plotted value.
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
AN = ROOT / "runs" / "_analysis"
OUT = Path(__file__).resolve().parent / "figs"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / "harness"))

# reference palette (dataviz skill, light mode); text in text inks, never series colors
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#9c9c9c"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 15, "text.color": TEXT, "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
})
NUMBERS = {}


def jload(name):
    return json.load(open(AN / name))


def source(fig, text):
    fig.text(0.01, 0.01, text, fontsize=9, color=TEXT2, ha="left", va="bottom")


# ---------------------------------------------------------------- slide 6: executability ladder
def exec_ladder():
    ap, t3 = jload("apiref.json"), jload("t3.json")
    groups = ["organic", "manufactured"]
    conds = [("No tools", ap, "mean_A"), ("+ API cheat sheet", ap, "B"), ("+ Modeling helpers", t3, "B")]
    vals = {}
    for g in groups:
        for label, d, which in conds:
            x = d["results"][g]
            x = x.get("primary", {}).get("exec_attempt0") or x["secondary"]["exec_attempt0"]
            vals[(label, g)] = 100 * (x["mean_A"] if which == "mean_A" else x["mean_A"] + x["mean_delta"])
    final = [100 * ap["rates"]["A"]["exec_iter0"][0], 100 * ap["rates"]["B"]["exec_iter0"][0],
             100 * t3["rates"]["B"]["exec_iter0"][0]]
    overall = [100 * ap["rates"]["A"]["exec_attempt0"][0], 100 * ap["rates"]["B"]["exec_attempt0"][0],
               100 * t3["rates"]["B"]["exec_attempt0"][0]]
    NUMBERS["exec_ladder"] = {"first_attempt_by_group": {f"{k[0]}|{k[1]}": round(v, 1) for k, v in vals.items()},
                              "first_attempt_all": [round(v, 1) for v in overall],
                              "after_retries_all": [round(v, 1) for v in final]}

    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=200)
    w, gap = 0.36, 0.03
    for gi, (g, col) in enumerate(zip(groups, [BLUE, ORANGE])):
        xs = [i + (gi - 0.5) * (w + gap) for i in range(len(conds))]
        ys = [vals[(c[0], g)] for c in conds]
        ax.bar(xs, ys, w, color=col, label=g.capitalize(), zorder=2)
        for x, y in zip(xs, ys):
            ax.text(x, y + 1.5, f"{y:.0f}%", ha="center", va="bottom", fontsize=14, color=TEXT)
    lo, hi = min(final), max(final)
    ax.axhline(lo, color=TEXT2, lw=1.5, ls=(0, (4, 3)), zorder=1)
    ax.text(len(conds) - 0.45, lo + 1.5, f"after ≤2 error-feedback retries: {lo:.1f}–{hi:.1f}%",
            ha="right", va="bottom", fontsize=13, color=TEXT2)
    ax.set_xticks(range(len(conds)), [c[0] for c in conds], fontsize=16)
    ax.set_ylim(0, 112)
    ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
    ax.set_ylabel("Script runs on first attempt")
    ax.yaxis.grid(True, color=GRID, zorder=0)
    ax.tick_params(axis="x", length=0)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=14)
    source(fig, "212 objects (108 organic, 104 manufactured), one sample per condition, Gemini 3.6 Flash.")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(OUT / "fig_exec_ladder.png")
    plt.close(fig)


# ---------------------------------------------------------------- slide 8: forest plot
def forest():
    fa, rr = jload("facts_ablation_s1s2.json"), jload("renders_r1_ablation.json")
    m = "cd_trueyaw"
    within = lambda d, arm: d["within_arm_iter0_to_final"][arm]["primary"][m]
    rows = [  # (label, stat, kind)
        ("With measured facts, default renders", within(fa, "A"), "loop"),
        ("No facts, default renders", within(fa, "B"), "loop"),
        ("No facts, clay + part-color renders", within(rr, "B"), "loop"),
        ("Removing the measured facts", fa["samples_averaged"]["all"]["primary"][m], "ab"),
        ("Clay + part-color renders\ninstead of default renders", rr["samples_averaged"]["all"]["primary"][m], "ab"),
    ]
    NUMBERS["forest_cd_trueyaw_x1e3"] = [
        {"row": r[0].replace("\n", " "), "mean": round(1e3 * r[1]["mean_delta"], 2),
         "ci95": [round(1e3 * c, 2) for c in r[1]["mean_delta_ci95"]], "n": r[1]["n"],
         "better_worse": [r[1]["B_better"], r[1]["B_worse"]]} for r in rows]

    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=200)
    ys = [5.2, 4.2, 3.2, 1.4, 0.2]
    for y, (label, s, kind) in zip(ys, rows):
        col = BLUE if kind == "loop" else ORANGE
        lo, hi = (1e3 * c for c in s["mean_delta_ci95"])
        ax.plot([lo, hi], [y, y], color=col, lw=3, solid_capstyle="round", zorder=2)
        ax.plot(1e3 * s["mean_delta"], y, "o", ms=11, color=col, mec="white", mew=2, zorder=3)
    ax.axvline(0, color=TEXT2, lw=1.2, zorder=1)
    ax.set_yticks(ys, [r[0] for r in rows], fontsize=13)
    ax.text(-7.4, 6.0, "How much the judge loop helps (after minus before), per setup", fontsize=14, color=BLUE,
            fontweight="bold", ha="left")
    ax.text(-7.4, 2.2, "Changing the judge's input: change in final Chamfer, same objects", fontsize=14, color=ORANGE,
            fontweight="bold", ha="left")
    ax.set_xlim(-7.5, 2.5)
    ax.set_ylim(-0.5, 6.5)
    ax.set_xlabel("Mean change in Chamfer distance (×10⁻³), 95% CI.  Lower = better")
    ax.xaxis.grid(True, color=GRID, zorder=0)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    source(fig, "208 objects, 2 samples per setup, after the last judge round. 95% bootstrap intervals.")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(OUT / "fig_forest_chamfer.png")
    plt.close(fig)


# ---------------------------------------------------------------- slide 9: T3 split by helper use
def t3_split():
    import analyze_apiref as aa
    aa.PLAN = aa.PLAN_T3
    A = aa.load(ROOT / "runs" / "20261209T020459Z_L1_g36flash_212")
    B = aa.load(ROOT / "runs" / "20261209T163105Z_B1T3_g36flash_212")
    insts = sorted(set(A) & set(B))
    metrics = [("loop_bad_term_per100", "Bad edge-loop ends\n(quad topology)"), ("cd_trueyaw", "Chamfer distance\n(shape)")]
    subsets = [("Uses helpers", [i for i in insts if B[i]["_helpers_used"]]),
               ("No helpers", [i for i in insts if not B[i]["_helpers_used"]])]
    res = {}
    for m, _ in metrics:
        for s, ii in subsets:
            res[(m, s)] = aa.test([A], [B], ii, m) | {"n_subset": len(ii)}
    NUMBERS["t3_split"] = {f"{m}|{s}": {k: v[k] for k in ("n_subset", "n", "B_better", "B_worse", "ties", "p_sign")}
                           for (m, s), v in res.items()}

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), dpi=200, sharey=True)
    xmax = max(max(v["B_better"], v["B_worse"]) for v in res.values()) * 1.25
    for ax, (m, title) in zip(axes, metrics):
        for y, (s, ii) in zip([1, 0], subsets):
            r = res[(m, s)]
            ax.barh(y, r["B_better"], 0.55, color=BLUE, zorder=2)
            ax.barh(y, -r["B_worse"], 0.55, color=ORANGE, zorder=2)
            ax.text(r["B_better"] + 2, y, str(r["B_better"]), va="center", fontsize=14)
            ax.text(-r["B_worse"] - 2, y, str(r["B_worse"]), va="center", ha="right", fontsize=14)
        ax.axvline(0, color=TEXT2, lw=1.2)
        ax.set_xlim(-xmax, xmax)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.spines["left"].set_visible(False)
        ax.set_title(title, fontsize=15, color=TEXT)
        ax.tick_params(axis="y", length=0)
    n_use, n_no = len(subsets[0][1]), len(subsets[1][1])
    axes[0].set_yticks([1, 0], [f"Uses helpers\n(n = {n_use}, {100 * n_use / len(insts):.0f}%)", f"No helpers\n(n = {n_no})"],
                       fontsize=14)
    axes[0].set_ylim(-0.7, 1.9)
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)],
               labels=["better with helpers", "worse with helpers"], frameon=False, loc="upper center", ncol=2, fontsize=13,
               bbox_to_anchor=(0.5, 1.0))
    source(fig, "Objects better / worse with helpers in the prompt than without, after error retries (ties omitted). "
                "Exploratory: the model chose whether to use the helpers.")
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    fig.savefig(OUT / "fig_t3_split.png")
    plt.close(fig)


# ---------------------------------------------------------------- slide 11: what moves topology
def topology_ladder():
    fa, mv = jload("facts_ablation_s1s2.json"), jload("metrics_v2_facts.json")
    t3, ins, rep = jload("t3.json"), jload("ladder_instruct.json"), jload("ladder_repair.json")
    get = lambda d, m: next(f[m] for f in d["results"]["all"].values() if m in f)
    rows = [  # label, {metric: stat}; every stat is "B better / B worse than its own baseline"
        ("Judge loop\nbefore vs after critique, 206 objects",
         {"loop": mv["within_arm_iter0_to_final"]["A"]["quad_modeling"]["loop_bad_term_per100"],
          "cd": fa["within_arm_iter0_to_final"]["A"]["primary"]["cd_trueyaw"]}),
        ("Modeling helpers\nvs no helpers, 212 objects",
         {"loop": get(t3, "loop_bad_term_per100"), "cd": get(t3, "cd_trueyaw")}),
        ("Ask for clean topology\nvs plain prompt, 60 objects",
         {"loop": get(ins, "loop_bad_term_per100"), "cd": get(ins, "cd_trueyaw")}),
        ("Give topology statistics and\nask for clean topology, 60 objects",
         {"loop": get(rep, "loop_bad_term_per100"), "cd": get(rep, "cd_trueyaw")}),
    ]
    NUMBERS["topology_ladder"] = {r[0].replace("\n", " "): {k: {x: v.get(x) for x in ("n", "B_better", "B_worse", "p_sign", "p_holm")}
                                                            for k, v in r[1].items()} for r in rows}
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), dpi=200, sharey=True)
    ys = list(range(len(rows)))[::-1]
    for ax, (key, title) in zip(axes, [("loop", "Bad edge-loop ends (topology)"), ("cd", "Chamfer distance (shape)")]):
        for y, (label, st_) in zip(ys, rows):
            s_ = st_[key]
            b, w = 100 * s_["B_better"] / s_["n"], 100 * s_["B_worse"] / s_["n"]
            ax.barh(y, b, 0.55, color=BLUE, zorder=2)
            ax.barh(y, -w, 0.55, color=ORANGE, zorder=2)
            ax.text(b + 2, y, f"{s_['B_better']}", va="center", fontsize=14)
            ax.text(-w - 2, y, f"{s_['B_worse']}", va="center", ha="right", fontsize=14)
        ax.axvline(0, color=TEXT2, lw=1.2)
        ax.set_xlim(-100, 100)
        ax.set_xticks([-50, 0, 50, 100], ["50%", "0", "50%", "100%"])
        ax.tick_params(axis="x", labelsize=11)
        ax.spines["left"].set_visible(False)
        ax.set_title(title, fontsize=15)
        ax.tick_params(axis="y", length=0)
    axes[0].set_yticks(ys, [r[0] for r in rows], fontsize=13)
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)],
               labels=["better (share of objects, count labeled)", "worse"], frameon=False, loc="upper center",
               ncol=2, fontsize=13, bbox_to_anchor=(0.5, 1.0))
    source(fig, "Ties omitted. Rows 3-4: 60-object subset, one sample; the repair keeps a revision only if its own bad loop ends drop.")
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    fig.savefig(OUT / "fig_topology_ladder.png")
    plt.close(fig)


# ---------------------------------------------------------------- slide 9: judge setups as win/loss (replaces the forest plot)
def judge_winloss():
    fa, rr = jload("facts_ablation_s1s2.json"), jload("renders_r1_ablation.json")
    m = "cd_trueyaw"
    w = lambda d, arm: d["within_arm_iter0_to_final"][arm]["primary"][m]
    rows = [  # (label, stat, section)
        ("With measured facts, default renders", w(fa, "A"), 0),
        ("No facts, default renders", w(fa, "B"), 0),
        ("No facts, clay + part-color renders", w(rr, "B"), 0),
        ("Removing the measured facts", fa["samples_averaged"]["all"]["primary"][m], 1),
        ("Clay + part-color renders\ninstead of default renders", rr["samples_averaged"]["all"]["primary"][m], 1),
    ]
    NUMBERS["judge_winloss_cd_trueyaw"] = [{"row": r[0].replace("\n", " "), "n": r[1]["n"], "better": r[1]["B_better"],
                                            "worse": r[1]["B_worse"], "ties": r[1]["ties"], "p_sign": r[1]["p_sign"]}
                                           for r in rows]
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=200)
    ys = [5.2, 4.2, 3.2, 1.2, 0.0]
    for y, (label, st_, _) in zip(ys, rows):
        b, w_ = 100 * st_["B_better"] / st_["n"], 100 * st_["B_worse"] / st_["n"]
        ax.barh(y, b, 0.6, color=BLUE, zorder=2)
        ax.barh(y, -w_, 0.6, color=ORANGE, zorder=2)
        ax.text(b + 1.2, y, str(st_["B_better"]), va="center", fontsize=15)
        ax.text(-w_ - 1.2, y, str(st_["B_worse"]), va="center", ha="right", fontsize=15)
    ax.axvline(0, color=TEXT2, lw=1.2)
    ax.set_yticks(ys, [r[0] for r in rows], fontsize=14)
    for yy, txt in ((6.05, "Judge loop vs before the judge"), (2.05, "Ablations: one judge setup vs another, same objects")):
        ax.annotate(txt, xy=(-0.62, yy), xycoords=("axes fraction", "data"), fontsize=15, fontweight="bold",
                    color=TEXT, ha="left", va="center", annotation_clip=False)
    ax.set_xlim(-38, 38)
    ax.set_ylim(-0.6, 6.5)
    ax.set_xticks([-30, -15, 0, 15, 30], ["30%", "15%", "0", "15%", "30%"])
    ax.tick_params(axis="x", labelsize=11)
    ax.set_xlabel("Objects with worse (left) or better (right) final Chamfer, % of 208", fontsize=11)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)],
               labels=["better", "worse"], frameon=False, loc="upper right", ncol=2, fontsize=13)
    source(fig, "208 objects, 2 samples per setup averaged, after the last judge round. Ties (no change) omitted.")
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(OUT / "fig_judge_winloss.png")
    plt.close(fig)


# ---------------------------------------------------------------- cost slide: $/object vs 3DCodeBench (log scale)
PRETTY = {"claude-fable-5": "Claude Fable 5", "claude-haiku-4-5": "Claude Haiku 4.5", "claude-opus-4-7": "Claude Opus 4.7",
          "claude-opus-4-8": "Claude Opus 4.8", "claude-sonnet-4-6": "Claude Sonnet 4.6",
          "gemini-3-flash-preview": "Gemini 3 Flash", "gemini-3.1-flash-lite-preview": "Gemini 3.1 Flash-Lite",
          "gemini-3.1-pro-preview": "Gemini 3.1 Pro", "gemini-3.5-flash": "Gemini 3.5 Flash", "gpt-5.4": "GPT-5.4",
          "gpt-5.4-mini": "GPT-5.4 mini", "gpt-5.5": "GPT-5.5", "opus": "Claude Opus 4.7", "sonnet": "Claude Sonnet 4.6"}
AGENT_CLI = {"claude": "Claude Code", "opus": "Claude Code", "sonnet": "Claude Code", "gpt": "Codex", "gemini": "Gemini CLI"}
OURS = {"B0 (attempt0 of L1_212)": "Ours: first try", "B1 (attempt0+iter0 of L1_212)": "Ours: + error retries",
        "B1+apiref": "Ours: + API cheat sheet", "B1+T3": "Ours: + modeling helpers", "L1 (full judge loop, L1_212)": "Ours: full judge loop"}


def cost_compare():
    rows = json.load(open(ROOT / "report" / "final" / "tables" / "cost_comparison.json"))["rows"]
    pts = []  # (label, usd, group, estimate, exec)
    for r in rows:
        if r["mean_usd"] is None:
            continue
        est = "ESTIMATE" in r["kind"]
        if r["source"].startswith("3DCodeBench") and "paper excluded" not in (r["notes"] or ""):
            if "agent" in r["setting"]:
                cli = next(v for k, v in AGENT_CLI.items() if r["model"].startswith(k))
                pts.append((f"{cli} + {PRETTY[r['model']].replace('Claude ', '')}", r["mean_usd"], "agent", est, r["exec_rate"]))
            else:
                pts.append((PRETTY[r["model"]], r["mean_usd"], "single", est, r["exec_rate"]))
        elif r["source"].startswith("ours") and r["setting"] in OURS:
            pts.append((OURS[r["setting"]], r["mean_usd"], "ours", False, r["exec_rate"]))
    pts.sort(key=lambda p: p[1])
    NUMBERS["cost_compare"] = [{"label": p[0], "mean_usd": p[1], "group": p[2], "estimate": p[3], "exec": p[4]} for p in pts]
    col = {"ours": BLUE, "single": ORANGE, "agent": "#00a888"}
    fig, ax = plt.subplots(figsize=(10, 6.4), dpi=200)
    ys = list(range(len(pts)))
    for y, (lab, usd, grp, est, ex) in zip(ys, pts):
        c = col[grp]
        ax.plot([0.008, usd], [y, y], color=GRID, lw=1, zorder=1)
        ax.plot(usd, y, "o", ms=9, color=("white" if est else c), mec=c, mew=2, zorder=3)
        ax.text(usd * 1.12, y, f"${usd:.3f}" + (" est." if est else ""), va="center", fontsize=10, color=TEXT2)
        if ex is not None:
            ax.text(5.2, y, f"{100 * ex:.0f}%", va="center", ha="right", fontsize=10, color=TEXT2)
    ax.text(5.2, len(pts) - 0.1, "runs", va="bottom", ha="right", fontsize=10, color=TEXT2, fontweight="bold")
    # 3DHarnessBench ($1.26-2.04 single-view, target given) is context only: in the speaker notes, not on the plot
    ax.set_xscale("log")
    ax.set_xlim(0.008, 5.5)
    ax.set_ylim(-0.8, len(pts) - 0.2)
    ax.set_xticks([0.01, 0.03, 0.1, 0.3, 1, 3], ["$0.01", "$0.03", "$0.10", "$0.30", "$1", "$3"])
    ax.set_yticks(ys, [p[0] for p in pts], fontsize=10)
    for t, (lab, usd, grp, est, ex) in zip(ax.get_yticklabels(), pts):
        t.set_color(col[grp] if grp == "ours" else TEXT)
        if grp == "ours":
            t.set_fontweight("bold")
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Mean cost per object (USD, log scale)", fontsize=12)
    handles = [plt.Line2D([], [], marker="o", ls="", ms=9, color=col[g], mec=col[g]) for g in ("ours", "single", "agent")]
    handles.append(plt.Line2D([], [], marker="o", ls="", ms=9, color="white", mec=TEXT2, mew=2))
    fig.legend(handles=handles, labels=["ours (Gemini 3.6 Flash)", "3DCodeBench: single try", "3DCodeBench: coding agent",
                                        "estimated from tokens"], frameon=False, loc="upper center", ncol=4, fontsize=11)
    source(fig, "212 objects each. Ours at 2026 Gemini 3.6 Flash prices (2x from 2027). 3DCodeBench costs from their released logs. "
                "'runs' = scripts that execute (ours after retries).\nNot a quality-per-dollar comparison: protocols differ.")
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    fig.savefig(OUT / "fig_cost_compare.png")
    plt.close(fig)


if __name__ == "__main__":
    exec_ladder()
    forest()
    t3_split()
    topology_ladder()
    judge_winloss()
    cost_compare()
    json.dump(NUMBERS, open(OUT / "slide_figs_numbers.json", "w"), indent=1)
    print(json.dumps(NUMBERS, indent=1))
