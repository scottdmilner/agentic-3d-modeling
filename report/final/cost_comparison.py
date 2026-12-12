"""Approximate cost per object: 3DCodeBench models/agents, 3DHarnessBench agents, our Gemini 3.6 Flash conditions.

Run with external/3dcodebench/.venv/bin/python -I report/final/cost_comparison.py  (pandas + pyarrow only).
No API calls, no Blender, nothing executed from the downloaded logs (read with pandas / json only).

Sources
  theirs (3DCodeBench): runs/_external/3dcodebench_logs/3DCodeBench_ModelLogs/   (see SOURCE.txt there: HF dataset
      YipengGao/3DCode @ b9ebb354, data/text_to_3D.parquet, data/text_to_3D_agent.parquet,
      agent_logs/text_to_3D_agent/*/*/agent_meta.json). Their cost_usd is what their runner/agent CLI logged at run time.
      Recomputed cost uses upstream's own list-price table (external/3dcodebench/core/model_api_price.py, "verified
      2026-04-29") -- we did not re-verify those prices today.
  3DHarnessBench: project page https://llada60.github.io/3DHarnessBench, "Interaction Efficiency" table (object task,
      100 objects), = supplement Table S3 of arXiv 2609.06535. Typed in below (HARNESSBENCH); the page gives no unit,
      the caption says "session cost reported by the agent CLI"; we assume USD per object. "*" = the authors' token-based
      estimate.
  ours: runs/<id>/usage.csv (one row per stage x instance, cost of the calls made in that stage) and summary.json.
      Priced at run time with harness/pricing.json (3.6 Flash $0.75 in / $3.75 out+thinking / $0.075 cached per 1M,
      through 2026-12-31; doubles 2027-01-01).

Outputs: report/final/tables/cost_comparison.{md,json}
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "runs" / "_external" / "3dcodebench_logs" / "3DCodeBench_ModelLogs"
OUT = Path(__file__).resolve().parent / "tables"
OUT.mkdir(exist_ok=True)

sys.path.insert(0, str(ROOT / "external" / "3dcodebench" / "core"))
from model_api_price import PRICING as UP_PRICING  # noqa: E402  (upstream's table, pure dict + function)

OUR_PRICING = json.load(open(ROOT / "harness" / "pricing.json"))
M = 1_000_000

L1_212 = "20261209T020459Z_L1_g36flash_212"
RUNS = {
    "apiref": "20261209T140746Z_B1apiref_g36flash_212",
    "t3": "20261209T163105Z_B1T3_g36flash_212",
    "plain_or": "20261209T192057Z_B1plain_or_ladder60",
    "instruct_or": "20261209T192057Z_B1instruct_or_ladder60",
    "topofacts_or": "20261209T192057Z_B1topofacts_or_ladder60_init",
}
LADDER = [l.strip() for l in open(ROOT / "harness" / "topology_ladder_60.txt") if l.strip() and not l.startswith("#")]


def fnum(x, nd=4):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return round(float(x), nd)


def price(table, model, inp, out, cache_read=0.0, cache_write=0.0):
    p = table.get(model)
    if not p:
        return None
    c = inp * p["input"] + out * p["output"]
    c += cache_read * (p.get("cached_input") or p["input"])
    c += cache_write * (p.get("cache_write_5m") or 0.0)
    return c / M


ROWS = []


def row(**kw):
    base = dict(source=None, model=None, setting=None, protocol=None, n=None, n_instances=None, exec_rate=None,
                mean_usd=None, median_usd=None, mean_usd_recomputed=None, mean_usd_2027=None, tokens_per_object=None,
                output_tokens_per_object=None, turns=None, kind=None, includes_failures=None, own_metric=None,
                notes="")
    base.update(kw)
    ROWS.append(base)


# ---------------------------------------------------------------- 3DCodeBench (primary comparison)
# Executability as reported by 3DCodeBench itself (arXiv 2606.01057v1, Table 2, text-to-3D: ST = single turn, Agent =
# native coding-agent harness). The parquets' `status` is only generation/parse status (OK / ERR_PARSE), NOT
# executability, and we do not run their scripts in Blender. Paper display names -> log labels below.
PAPER_EXEC_ST = {"gemini-3-flash-preview": 0.608, "gemini-3.1-flash-lite-preview": 0.608, "gemini-3.1-pro-preview": 0.703,
                 "gemini-3.5-flash": 0.448, "claude-sonnet-4-6": 0.778, "claude-opus-4-7": 0.887,
                 "gpt-5.4-mini": 0.670, "gpt-5.4": 0.863, "gpt-5.5": 0.877}
PAPER_EXEC_AGENT = {"gemini-3-flash-preview": 0.995, "gemini-3.1-flash-lite-preview": 1.000,
                    "gemini-3.1-pro-preview": 0.991, "antigravity-default": 0.986, "sonnet": 0.986, "opus": 1.000,
                    "gpt-5.4-mini": 1.000, "gpt-5.4": 1.000, "gpt-5.5": 0.995}
# Agent label -> model behind it (paper Table 2 caption / Sec. 4.3: Claude Code for Sonnet 4.6 and Opus 4.7, Codex CLI
# for GPT-5.x, Gemini CLI for Gemini, Antigravity CLI for Gemini 3.5 Flash).
AGENT_BACKBONE = {"opus": "claude-opus-4-7", "sonnet": "claude-sonnet-4-6", "antigravity-default": "gemini-3.5-flash",
                  "antigravity-sdk": "gemini-3.5-flash"}
STATUS_NOTE = "parquet status is generation/parse OK, not executability"
# Same Table 2: CD (cond.), upstream Chamfer (their wrong-axis yaw-min), executed outputs only; ST / Agent columns.
PAPER_CD_ST = {"gemini-3-flash-preview": 0.071, "gemini-3.1-flash-lite-preview": 0.078, "gemini-3.1-pro-preview": 0.073,
               "gemini-3.5-flash": 0.072, "claude-sonnet-4-6": 0.074, "claude-opus-4-7": 0.068, "gpt-5.4-mini": 0.071,
               "gpt-5.4": 0.068, "gpt-5.5": 0.066}
PAPER_CD_AGENT = {"gemini-3-flash-preview": 0.072, "gemini-3.1-flash-lite-preview": 0.087, "gemini-3.1-pro-preview": 0.078,
                  "antigravity-default": 0.074, "sonnet": 0.062, "opus": 0.071, "gpt-5.4-mini": 0.072, "gpt-5.4": 0.068,
                  "gpt-5.5": 0.065}


def _n(x):
    x = pd.to_numeric(x, errors="coerce")
    return 0.0 if pd.isna(x) else float(x)


def theirs_single():
    df = pd.read_parquet(EXT / "data" / "text_to_3D.parquet").drop(
        columns=["code", "prompt", "attempt_codes", "error"], errors="ignore")
    for model, g in df.groupby("model"):
        cost = g["cost_usd"]
        rec = pd.Series([price(UP_PRICING, model, _n(r.input_tokens), _n(r.output_tokens) + _n(r.thoughts_tokens),
                               _n(r.cache_read_tokens), _n(r.cache_creation_tokens)) for r in g.itertuples()], dtype=float)
        has = int(cost.notna().sum())
        out_tok = g["output_tokens"].fillna(0) + g["thoughts_tokens"].fillna(0)
        notes = [f"thinking={g['thinking'].fillna('n/a').iloc[0]}, provider={g['provider'].fillna('n/a').iloc[0]}",
                 f"generation/parse OK {int((g['status'] == 'OK').sum())}/{len(g)} ({STATUS_NOTE})",
                 f"logged cost_usd on {has}/{len(g)} trials"]
        if model not in UP_PRICING:
            notes.append("not in upstream price table: no recompute")
        if model == "gemini-3.5-flash":
            r36 = pd.Series([price(OUR_PRICING, "gemini-3.6-flash", _n(r.input_tokens),
                                   _n(r.output_tokens) + _n(r.thoughts_tokens), _n(r.cache_read_tokens))
                             for r in g.itertuples()], dtype=float)
            notes.append(f"upstream priced 3.5 Flash with a 3-Flash placeholder ($0.50/$3.00); requests are served by "
                         f"3.6 Flash, at our harness/pricing.json 3.6 rate: mean ${r36.mean():.4f}, median ${r36.median():.4f} "
                         f"(same model and price as our B0)")
        if model in ("gpt-5.4-nano", "gemini-2.5-pro"):
            notes.append("paper excluded it: single-turn exec < 10% (Sec. 4)")
        measured = has == len(g)
        row(source="3DCodeBench logs (data/text_to_3D.parquet)", model=model, setting="text_to_3D single-shot",
            protocol="single attempt, no retries", n=len(g), n_instances=int(g["instance"].nunique()),
            exec_rate=PAPER_EXEC_ST.get(model),
            mean_usd=fnum(cost.mean()) if measured else fnum(rec.mean()),
            median_usd=fnum(cost.median()) if measured else fnum(rec.median()),
            mean_usd_recomputed=fnum(rec.mean()) if len(rec.dropna()) else None,
            tokens_per_object=fnum(g["total_tokens"].mean(), 0), output_tokens_per_object=fnum(out_tok.mean(), 0),
            turns="1 call",
            kind=("measured (their logged cost_usd)" if measured else
                  "ESTIMATE: their logged tokens x upstream list price (no cost_usd logged)"),
            includes_failures="yes: every trial, incl. ones that later fail to execute (no retries in this setting)",
            own_metric=(f"upstream CD (cond.) = {PAPER_CD_ST[model]} (3DCodeBench Table 2, ST)" if model in PAPER_CD_ST else None), notes="; ".join(notes))


def theirs_agents():
    df = pd.read_parquet(EXT / "data" / "text_to_3D_agent.parquet").drop(
        columns=["code", "prompt", "attempt_codes", "error"], errors="ignore")
    metas = []
    for f in sorted((EXT / "agent_logs" / "text_to_3D_agent").glob("*/*/agent_meta.json")):
        m = json.load(open(f))
        m["_label"] = f.parent.parent.name
        metas.append(m)
    meta = pd.DataFrame(metas)
    for c in ["input_tokens", "output_tokens", "cached_tokens", "total_tokens", "tool_calls", "num_turns", "cost_usd",
              "duration_s", "time_limit_s", "max_budget"]:
        meta[c] = pd.to_numeric(meta.get(c), errors="coerce")
    for label, g in df.groupby("model"):
        mm = meta[meta["_label"] == label]
        backbone = AGENT_BACKBONE.get(label, label)
        cli = mm["agent_cli"].dropna().iloc[0] if "agent_cli" in mm and mm["agent_cli"].notna().any() else None
        cost = pd.to_numeric(g["cost_usd"], errors="coerce")
        has_cost = int(cost.notna().sum())
        has_tok = int(mm["input_tokens"].notna().sum())
        notes = [f"backbone {backbone}" + (f", CLI {cli}" if cli else ""),
                 f"time limit {fnum(mm['time_limit_s'].median(), 0)} s", f"meta files {len(mm)}/{len(g)} trials",
                 f"agent-finished {int(g['status'].astype(str).eq('OK_AGENT_DONE').sum())}/{len(g)} ({STATUS_NOTE})"]
        est = lo = None
        if cli is None and label.startswith("gpt"):
            notes.append("Codex logs one turn per session (num_turns=1), so turns understate its tool use")
        if has_cost:  # Claude Code: CLI-reported session cost (cache reads/writes included by the CLI)
            mean_usd, med_usd = cost.mean(), cost.median()
            kind = f"measured (Claude Code CLI-reported cost, {has_cost}/{len(g)} trials)"
            if mm["max_budget"].notna().any():
                notes.append(f"max_budget ${fnum(mm['max_budget'].median(), 2)}/object")
            notes.append("CLI logs only uncached input tokens, so no token recompute")
        elif has_tok and backbone in UP_PRICING:
            if mm["cached_tokens"].notna().any():  # Codex: input_tokens includes cached_tokens; output incl. reasoning
                est = mm.apply(lambda r: price(UP_PRICING, backbone, r.input_tokens - _n(r.cached_tokens),
                                               r.output_tokens, _n(r.cached_tokens)), axis=1)
                kind = "ESTIMATE: agent_meta tokens (cached split logged) x upstream list price"
            else:  # Gemini CLI: no cache split; total - input - output = thinking (billed as output)
                think = (mm["total_tokens"] - mm["input_tokens"] - mm["output_tokens"]).clip(lower=0).fillna(0)
                est = mm["input_tokens"] * UP_PRICING[backbone]["input"] / M + (mm["output_tokens"] + think) * UP_PRICING[backbone]["output"] / M
                lo = mm["input_tokens"] * UP_PRICING[backbone]["cached_input"] / M + (mm["output_tokens"] + think) * UP_PRICING[backbone]["output"] / M
                kind = "ESTIMATE (upper bound): agent_meta tokens x upstream list price, no cache discount (none logged)"
                notes.append(f"lower bound if all input were cache reads: mean ${lo.mean():.4f}")
            est = est.dropna()
            mean_usd, med_usd = est.mean(), est.median()
        else:
            mean_usd = med_usd = None
            kind = "no cost: neither cost nor tokens logged"
        turns = mm["num_turns"] if mm["num_turns"].notna().any() else None
        tc = mm["tool_calls"] if mm["tool_calls"].notna().any() else None
        tstr = "; ".join(s for s in [
            f"num_turns mean {fnum(turns.mean(), 1)}, median {fnum(turns.median(), 0)}" if turns is not None else "",
            f"tool_calls mean {fnum(tc.mean(), 1)}, median {fnum(tc.median(), 0)}" if tc is not None else ""] if s) or None
        tok = mm["total_tokens"] if mm["total_tokens"].notna().any() else (mm["input_tokens"] + mm["output_tokens"].fillna(0))
        row(source="3DCodeBench logs (data/text_to_3D_agent.parquet + agent_logs/.../agent_meta.json)", model=label,
            setting="text_to_3D coding agent", protocol="native coding-agent CLI, multi-turn tool use, wall-clock limit",
            n=len(g), n_instances=int(g["instance"].nunique()), exec_rate=PAPER_EXEC_AGENT.get(label),
            mean_usd=fnum(mean_usd), median_usd=fnum(med_usd),
            mean_usd_recomputed=fnum(est.mean()) if est is not None else None,
            tokens_per_object=fnum(tok.mean(), 0) if tok.notna().any() else None,
            output_tokens_per_object=fnum(mm["output_tokens"].mean(), 0) if mm["output_tokens"].notna().any() else None,
            turns=tstr, kind=kind,
            includes_failures="yes: every trial (whole agent session, incl. its internal retries)",
            own_metric=(f"upstream CD (cond.) = {PAPER_CD_AGENT[label]} (3DCodeBench Table 2, Agent)" if label in PAPER_CD_AGENT else None), notes="; ".join(notes))


# ---------------------------------------------------------------- 3DHarnessBench (reported, not recomputed)
# (setting, agent, API calls, MCP calls, versions, output tokens, cost, latency_s, cost_is_authors_estimate)
HARNESSBENCH = [
    ("S1 single-view", "Fable 5", 11, None, 4.14, 51846, 2.00, 382, False),
    ("S1 single-view", "Opus 5", 12, None, 4.32, 101440, 2.04, 780, False),
    ("S1 single-view", "GPT-5.6 Sol", 4, None, 4.00, 30856, 1.26, 664, True),
    ("S1 single-view", "Kimi K3", 15, None, 4.39, 28199, None, 928, False),
    ("S1 single-view", "Qwen 3.8 Max", 4, None, 4.41, 39959, None, 758, False),
    ("S1 single-view", "Gemini 3.1 Pro", 4, None, 4.57, None, None, 429, False),
    ("S1 single-view", "MiniMax M3", 6, None, 6.65, 16640, None, 217, False),
    ("S1 single-view", "GPT-6 Astra", 4, None, 4.01, 17896, 1.39, 589, True),
    ("S2 multi-view", "Fable 5", 33, None, 4.11, 68625, 2.54, 428, False),
    ("S2 multi-view", "Opus 5", 34, None, 4.19, 130053, 2.55, 946, False),
    ("S2 multi-view", "GPT-5.6 Sol", 4, None, 4.00, 34308, 1.47, 744, True),
    ("S2 multi-view", "GPT-6 Astra", 4, None, 4.04, 19225, 1.56, 643, True),
    ("S3 active visual", "Fable 5", 58, 51, 7.21, 153361, 7.93, 860, False),
    ("S3 active visual", "Opus 5", 116, 87, 17.20, 328147, 10.74, 1790, False),
    ("S3 active visual", "GPT-5.6 Sol", 55, 69, 15.09, 45004, 3.24, 939, True),
    ("S3 active visual", "GPT-6 Astra", 29, 49, 8.41, 13771, 3.05, 612, True),
    ("S4 full 3D", "Fable 5", 42, 18, 7.44, 154278, 6.52, 1064, False),
    ("S4 full 3D", "Opus 5", 80, 34, 15.18, 380011, 7.92, 1962, False),
    ("S4 full 3D", "GPT-5.6 Sol", 70, 35, 12.31, 50484, 4.54, 1344, True),
    ("S4 full 3D", "GPT-6 Astra", 29, 53, 5.21, 14096, 3.36, 712, True),
]
# Table 1 (arXiv 2609.06535), objects, single-view: Chamfer x1e-2 (lower better), their own protocol/metric.
HB_CHAMFER_S1 = {"GPT-6 Astra": 1.018, "Fable 5": 1.238, "Opus 5": 2.607, "GPT-5.6 Sol": 4.646, "Kimi K3": 6.038,
                 "Qwen 3.8 Max": 5.750, "Gemini 3.1 Pro": 5.896, "MiniMax M3": 7.278}


def harnessbench():
    for setting, agent, api, mcp, ver, otok, cost, lat, est in HARNESSBENCH:
        if cost is None:
            continue  # rows without a reported cost are left out of the table (no price-free estimate possible
            # for Kimi/Qwen/MiniMax/Gemini: input tokens are not reported)
        own = f"Chamfer x1e-2 = {HB_CHAMFER_S1[agent]} (their Table 1, S1)" if setting.startswith("S1") else None
        gt = setting[:2] in ("S3", "S4")
        row(source="3DHarnessBench project page, Interaction Efficiency table (= supp. Table S3)", model=agent,
            setting=f"{setting} (objects)",
            protocol=("agent CLI + Blender MCP; 3 iterations x <=3 error-fix steps" if setting[:2] in ("S1", "S2")
                      else "agent CLI + Blender MCP; interactive, no turn cap"),
            n=None, n_instances=100, mean_usd=cost, median_usd=None, output_tokens_per_object=otok,
            turns=f"{api} API calls" + (f", {mcp} MCP calls" if mcp else "") + f", {ver} versions",
            kind=("reported by authors: their token-based ESTIMATE (*)" if est else "reported by authors (agent CLI session cost)"),
            includes_failures="per-instance mean over 100 objects (as reported)", own_metric=own,
            notes=("SECONDARY CONTEXT ONLY. " + ("TARGET ACCESS: the agent can inspect the ground-truth object "
                   "(viewport reference / GT in its scene), unlike any 3DCodeBench or our condition. " if gt else "")
                   + f"Unit not printed on the page, USD assumed; latency {lat} s/object; no median or n trials reported"))


# ---------------------------------------------------------------- ours
def usage(run):
    u = pd.read_csv(ROOT / "runs" / run / "usage.csv")
    u["out_all"] = u["output_tokens"].fillna(0) + u["thoughts_tokens"].fillna(0)
    u["calls"] = u["creator_calls"].fillna(0) + u["judge_calls"].fillna(0)
    return u


def recompute(u, factor=1.0):
    """Re-price every usage row from tokens with harness/pricing.json (x factor for the 2027 doubling)."""
    def one(r):
        model = (r.served_models if isinstance(r.served_models, str) and r.served_models else "gemini-3.6-flash").split(";")[0]
        return price(OUR_PRICING, model, r.input_tokens, r.out_all, r.cache_read_tokens, r.cache_creation_tokens)
    return u.apply(one, axis=1).fillna(0) * factor


def per_instance(u, stages, instances=None):
    s = u[u["stage"].isin(stages)].copy()
    if instances is not None:
        s = s[s["instance"].isin(instances)]
    s["rec"] = recompute(s)
    return s.groupby("instance").agg(cost=("cost_usd", "sum"), rec=("rec", "sum"), tok=("total_tokens", "sum"),
                                     out=("out_all", "sum"), calls=("calls", "sum"))


def exec_rate(run, stage, instances=None):
    """Executability at `stage` from the run's scores/per_instance.csv (exec_ok), all instances (not reliable-only)."""
    s = pd.read_csv(ROOT / "runs" / run / "scores" / "per_instance.csv", usecols=["stage", "instance", "exec_ok"])
    s = s[s["stage"] == stage]
    if instances is not None:
        s = s[s["instance"].isin(instances)]
    return fnum(s["exec_ok"].astype(str).eq("True").mean(), 3), len(s)


def our_row(label, run, frames, final_stage, protocol, notes, instances=None):
    """frames: list of (usage df, stages) whose per-instance costs are summed (inherit = cost of an --init-from source)."""
    parts = [per_instance(u, st, instances) for u, st in frames]
    pi = parts[0]
    for p in parts[1:]:
        pi = pi.add(p, fill_value=0)
    ex, n = exec_rate(run, final_stage, instances)
    row(source=f"ours: runs/{run}/usage.csv", model="gemini-3.6-flash (g36flash)", setting=label, protocol=protocol,
        n=len(pi), n_instances=len(pi), exec_rate=ex,
        mean_usd=fnum(pi["cost"].mean()), median_usd=fnum(pi["cost"].median()),
        mean_usd_recomputed=fnum(pi["rec"].mean()), mean_usd_2027=fnum(pi["rec"].mean() * 2),
        tokens_per_object=fnum(pi["tok"].mean(), 0), output_tokens_per_object=fnum(pi["out"].mean(), 0),
        turns=f"LLM calls mean {fnum(pi['calls'].mean(), 2)}, median {fnum(pi['calls'].median(), 0)}",
        kind="measured (our usage.csv, priced with harness/pricing.json)",
        includes_failures="yes: all calls billed, incl. failed attempts, retries, parse retries and reverted judge rounds",
        notes=notes)
    return pi


def ours():
    L = usage(L1_212)
    our_row("B0 (attempt0 of L1_212)", L1_212, [(L, ["attempt0"])], "attempt0", "single attempt",
            "first creator call only; 212 categories")
    our_row("B1 (attempt0+iter0 of L1_212)", L1_212, [(L, ["attempt0", "iter0"])], "iter0",
            "single attempt + <=2 traceback retries", "212 categories")
    our_row("L1 (full judge loop, L1_212)", L1_212, [(L, ["attempt0", "iter0", "iter1", "iter2", "iter3"])], "iter3",
            "B1 + judge (g36flash, low thinking) <=3 rounds, do-no-harm revert",
            "212 categories; judge share of total is summary.json judge_cost_usd")
    for key, label in [("apiref", "B1+apiref"), ("t3", "B1+T3")]:
        u = usage(RUNS[key])
        our_row(label, RUNS[key], [(u, ["attempt0", "iter0"])], "iter0", "B1 protocol, extended creator prompt",
                "212 categories; longer system prompt raises input tokens")
    our_row("B1 on ladder-60 subset (from L1_212, direct API)", L1_212, [(L, ["attempt0", "iter0"])], "iter0",
            "single attempt + <=2 traceback retries", "same 60 instances as the ladder rungs; direct Gemini route",
            instances=LADDER)
    for key, label in [("plain_or", "B1_plain_or (ladder rung 1')"), ("instruct_or", "B1_instruct_or (ladder rung 2)")]:
        u = usage(RUNS[key])
        our_row(label, RUNS[key], [(u, ["attempt0", "iter0"])], "iter0", "B1 protocol via OpenRouter",
                "60-instance ladder subset (harness/topology_ladder_60.txt); OpenRouter route, same list price")
    u = usage(RUNS["topofacts_or"])
    our_row("B1_topofacts_or (ladder rung 4), incl. inherited iter0", RUNS["topofacts_or"],
            [(L, ["attempt0", "iter0"]), (u, ["iter1", "iter2"])], "iter2",
            "L1_212 iter0 (--init-from, direct API) + <=2 own-output topology-fact repair rounds via OpenRouter",
            "60-instance subset; cost = inherited L1_212 attempt0+iter0 on these 60 + this run's iter1+iter2",
            instances=LADDER)
    our_row("B1_topofacts_or repair rounds only", RUNS["topofacts_or"], [(u, ["iter1", "iter2"])], "iter2",
            "repair rounds only (marginal cost)", "60-instance subset; excludes the inherited iter0", instances=LADDER)


# ---------------------------------------------------------------- output
def write():
    js = {"generated_by": "report/final/cost_comparison.py", "rows": ROWS,
          "caveats": CAVEATS, "our_runs": {"L1_212": L1_212, **RUNS}}
    json.dump(js, open(OUT / "cost_comparison.json", "w"), indent=1, default=str)
    cols = [("source", "source"), ("model", "model / agent"), ("setting", "setting / condition"), ("n", "n"),
            ("exec_rate", "exec"), ("mean_usd", "mean $/obj"), ("median_usd", "median $/obj"),
            ("mean_usd_recomputed", "mean $/obj, recomputed"), ("tokens_per_object", "tokens/obj"),
            ("output_tokens_per_object", "out+think tok/obj"), ("turns", "turns"), ("kind", "measured vs estimated"),
            ("notes", "notes")]
    lines = ["# Cost per object: 3DCodeBench, 3DHarnessBench, ours", "",
             "Generated by `report/final/cost_comparison.py`; do not edit by hand. "
             "`recomputed` = tokens re-priced with one table: upstream `core/model_api_price.py` (2026-04-29 list prices) "
             "for 3DCodeBench rows, `harness/pricing.json` for ours. 3DHarnessBench rows are as reported (no tokens to re-price). "
             "Our rows' $ at 2027-01-01 prices are 2x (`mean_usd_2027` in the JSON).", "",
             "| " + " | ".join(h for _, h in cols) + " |", "|" + "---|" * len(cols)]
    for r in ROWS:
        lines.append("| " + " | ".join("" if r[k] is None else str(r[k]).replace("|", "/") for k, _ in cols) + " |")
    lines += ["", "## Headline ratios (mean $/object vs ours, 212 categories, GT-free settings only)", ""]
    ours = {r["setting"].split(" (")[0]: r for r in ROWS if r["source"].startswith("ours")}
    ref = {"L1": ours["L1"]["mean_usd"], "B1": ours["B1"]["mean_usd"]}
    for r in ROWS:
        if r["source"].startswith("3DCodeBench") and r["mean_usd"]:
            lines.append(f"- {r['model']} ({r['setting']}): ${r['mean_usd']:.3f} = {r['mean_usd'] / ref['L1']:.1f}x our L1 "
                         f"(${ref['L1']:.3f}), {r['mean_usd'] / ref['B1']:.1f}x our B1 (${ref['B1']:.3f}); {r['kind']}")
    lines += ["", "## Own-metric quality (each paper's own protocol; NOT comparable across rows from different sources)", ""]
    for r in ROWS:
        if r.get("own_metric"):
            lines.append(f"- {r['source'].split(' (')[0]} / {r['model']} / {r['setting']}: {r['own_metric']}")
    lines += ["", "## Comparability", ""] + [f"- {c}" for c in CAVEATS]
    (OUT / "cost_comparison.md").write_text("\n".join(lines) + "\n")


CAVEATS = [
    "Primary comparison is 3DCodeBench (same 212 categories, same task, released per-trial logs). 3DHarnessBench is "
    "secondary context only: its S3 (active visual) and S4 (full 3D) settings let the agent inspect the ground-truth "
    "object, which our loop forbids (nothing derived from GT enters the loop), and its costs are reported, not "
    "recomputable from tokens.",
    "Price date: 3DCodeBench cost_usd is what their runner / agent CLI logged at run time (upstream table 'verified "
    "2026-04-29'); 3DHarnessBench cost is as reported (agent CLI session cost, '*' = authors' token estimate); ours is "
    "priced with harness/pricing.json (3.6 Flash $0.75/$3.75 per 1M through 2026-12-31). 3.6 Flash list prices double "
    "on 2027-01-01, so every 'ours' $ figure doubles then (mean_usd_2027).",
    "Protocol: 3DCodeBench text_to_3D = one attempt, no retries; our B1 = one attempt + <=2 traceback retries; L1 adds "
    "a separate judge for <=3 rounds; their coding agents and all 3DHarnessBench agents run multi-turn tool use "
    "(3DHarnessBench S1/S2: 3 iterations x <=3 error-fix steps; S3/S4: interactive, no turn cap).",
    "Executability: for 3DCodeBench rows it is the paper's own Table 2 (text-to-3D, ST and Agent columns; a separate "
    "sampling run from the released logs, and the paper's tables disagree by up to ~2 pp); models absent from Table 2 "
    "are blank. The parquet `status` is only generation/parse success. Ours is exec_ok from scores/per_instance.csv at "
    "the final stage, over all instances in the run (not reliable-only).",
    "Estimated costs: all Gemini single-shot rows, and the Codex (GPT) and Gemini CLI agent rows, are tokens x "
    "upstream list price (no cost_usd in the logs). Gemini CLI logs no cache split, so those are upper bounds; the "
    "row notes give an all-cached lower bound. Antigravity logs neither cost nor tokens.",
    "Instance sets: 3DCodeBench and our B0/B1/L1/apiref/T3 rows use 212 categories; the ladder rows use our "
    "60-instance subset (harness/topology_ladder_60.txt); 3DHarnessBench uses 100 objects sampled from the 212.",
    "Model tier: their frontier models are priced at frontier rates; Gemini 3.6 Flash is a flash-tier model. A cost "
    "ratio is a cost ratio only.",
    "No quality-per-dollar comparison across benchmarks: metrics (cd_trueyaw vs upstream Chamfer vs 3DHarnessBench "
    "Chamfer x1e-2 with 24-rotation min) and protocols differ. Quality numbers appear only as each source's own metric.",
]


if __name__ == "__main__":
    theirs_single()
    theirs_agents()
    harnessbench()
    ours()
    write()
    print((OUT / "cost_comparison.md").read_text())
