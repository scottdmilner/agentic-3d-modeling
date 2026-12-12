"""Creator/judge loop (loop_design.md §2-3), script mode. Writes a run dir that harness/score_run.py scores.

    external/3dcodebench/.venv/bin/python harness/loop/run_loop.py --config harness/loop/configs/L1_default.yaml \
        --name L1_smoke --instances Bowl_seed0 Fish_seed0

Per instance:
  iter0   creator writes a script from the task. On execution failure it gets the traceback and retries
          (upstream's multi-turn feedback template, exactly as in B1), up to `error_retries` times.
  iterK   the feedback renderer renders the current good script (render_condition), part_report gives
          measured facts, and a separate judge call returns JSON {done, scores, issues}. Unless done,
          the creator revises (stateless: task + current code + judge feedback), with the same error
          retries. If a revision never executes, keep the last good script and stop (do-no-harm).
The judge never sees ground truth (invariant: nothing GT-derived enters the loop; loop_design.md §2.5).
Config `measured_facts: false` withholds the part_report facts from judge and creator (still saved).
`--init-from runs/<id>` reuses that loop run's attempt0/iter0 scripts instead of generating them (no creator
calls for iter0), re-executes iter0 once to confirm it runs, then runs only the judge rounds. Both arms of an
ablation then start from the identical script. usage.csv/summary.json cost covers only the new calls;
summary.json `inherited_cost_usd` is the source run's attempt0+iter0 cost for these instances. Every iteration's script is a stage (iter0..iterN; carried forward
after stopping), plus `attempt0` = the creator's first attempt before any error retry (B0 single-shot; its
calls are billed to attempt0, so cumulative cost at iter0 = B1 cost) so quality-vs-iteration is scored on the same instances. Execution during the loop uses
our Blender server; scoring re-runs each stage's script through upstream's own exporter and renderer,
so evaluation artifacts are identical to B0/B1.

Run dir (same layout as run_benchmark.py): manifest.json, config.yaml, usage.csv (per stage x instance,
creator and judge split), summary.json, loop/<inst>/ (prompts, raw responses, judge JSON, feedback
images, events.jsonl), snapshots/<stage>/<inst>/{<inst>.py, glb/, renders/}.
"""

import argparse
import ast
import csv
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import yaml

PROJECT = Path(__file__).resolve().parents[2]
BENCH = PROJECT / "external" / "3dcodebench"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH))
sys.path.insert(0, str(PROJECT / "harness"))
from core import runner  # noqa: E402
from core.feedback import build_render_feedback_content  # noqa: E402
from core.inputs import load_user_content, strip_code_fence  # noqa: E402
from core.providers import build_provider_ctx, call_provider  # noqa: E402
from run_benchmark import load_dotenv, load_pricing, price, redact, sh, tree_hash  # noqa: E402
from session import BlenderSession, SessionCrashed, ToolError  # noqa: E402
sys.path.insert(0, str(HERE))
import helpers_preamble  # noqa: E402
import openrouter_provider  # noqa: E402,F401  (registers provider: openrouter)

BLENDER = str(PROJECT / "harness" / "bin" / "blender5")
DROP_CAMS_LIGHTS = ("import bpy\nfor o in list(bpy.context.scene.objects):\n"
                    "    if o.type in ('CAMERA', 'LIGHT'): bpy.data.objects.remove(o, do_unlink=True)")
EVAL_ALL = ("import bpy\ndg = bpy.context.evaluated_depsgraph_get()\nn = 0\n"
            "for o in bpy.context.scene.objects:\n    if o.type == 'MESH':\n"
            "        ev = o.evaluated_get(dg); n += len(ev.to_mesh().polygons); ev.to_mesh_clear()\n"
            "print(n)")
TOKEN_KEYS = ("input_tokens", "output_tokens", "thoughts_tokens", "total_tokens",
              "cache_read_tokens", "cache_creation_tokens")
DEFAULT_RENDER = {"shading": "cycles_default", "views": "turntable4", "overlays": [], "aovs": [],
                  "resolution": 512, "samples": 64, "framing": "centered"}


def utcnow():
    return dt.datetime.now(dt.timezone.utc)


# ---------------------------------------------------------------- config / providers

def provider_settings(spec):
    """Upstream settings namespace from a 3DCodeBench config + overrides (model, thinking, ...)."""
    cfg = yaml.safe_load((PROJECT / spec["config"]).read_text()) or {}
    s = dict(runner.DEFAULTS)
    for k, v in cfg.items():
        if isinstance(v, str):
            m = re.match(r"^\$\{([A-Z_][A-Z0-9_]*)\}$", v.strip())
            v = os.environ.get(m.group(1)) if m else v
        s[k] = v
    for k, v in spec.items():
        if k != "config":
            s[k] = v
    if not s.get("api_key"):
        s["api_key"] = os.environ.get({"gemini": "GEMINI_API_KEY", "anthropic": "ANTHROPIC_API_KEY",
                                       "openai": "OPENAI_API_KEY", "openrouter": "OPENROUTER_API_KEY"}[s["provider"]])
    if not s["api_key"]:
        raise SystemExit(f"no API key for provider {s['provider']}")
    s["system_prompt"] = Path(s["system_prompt"]) if s.get("system_prompt") else \
        BENCH / "prompts" / "text_to_3d_system_prompt.txt"
    return SimpleNamespace(**s)


def creator_system_prompt(settings, api_reference):
    sp = settings.system_prompt.read_text()
    if api_reference:  # identical to upstream runner's --api-reference augmentation
        sp = (sp.rstrip() + "\n\n# === Auxiliary Blender 5.0 API reference (read before emitting code) ===\n\n"
              + (PROJECT / api_reference).read_text().rstrip() + "\n")
    return sp


class Ledger:
    """Token/cost accounting per (stage, role), priced with harness/pricing.json."""

    def __init__(self, mp):
        self.mp, self.rows, self.lock = mp, {}, threading.Lock()

    def add(self, stage, role, model, usage, latency):
        with self.lock:
            r = self.rows.setdefault((stage, role), {"model": model, "calls": 0, "latency_s": 0.0,
                                                     "served_models": set(), **{k: 0 for k in TOKEN_KEYS}})
            r["calls"] += 1
            r["latency_s"] += latency
            for k in TOKEN_KEYS:
                r[k] += usage.get(k) or 0
            if usage.get("served_model"):
                r["served_models"].add(usage["served_model"])

    def cost(self, stage=None):
        tot, warns = 0.0, []
        for (st_, _), r in self.rows.items():
            if stage is None or st_ == stage:
                c, w = price(self.mp, r["model"], r)
                tot += c or 0
                warns += [w] if w else []
        return tot, warns


# ---------------------------------------------------------------- one instance

class Instance:
    def __init__(self, name, cfg, creator_s, judge_s, ctxs, sysprompts, mp, run_dir, init_from=None):
        self.name, self.cfg = name, cfg
        self.init_from = init_from   # Path of a source loop run, or None
        # budget parity: the source run's attempt0+iter0 spend for this instance counts against the budget
        self.inherited_cost = 0.0
        if init_from:
            self.inherited_cost = sum(float(r["cost_usd"]) for r in csv.DictReader(open(init_from / "usage.csv"))
                                      if r["instance"] == name and r["stage"] in ("attempt0", "iter0"))
        self.cs, self.js = creator_s, judge_s
        self.cctx, self.jctx = ctxs
        self.csys, self.jsys = sysprompts
        self.ledger = Ledger(mp)
        self.dir = run_dir / "loop" / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.events = open(self.dir / "events.jsonl", "a")
        self.task = load_user_content(BENCH / "benchmark" / "categories" / name, "text_to_3d",
                                      creator_s.prompt_type)
        self.stage_code = {}   # stage -> code of the current good script after that stage
        # `helpers:` (B1+T3): a helper module is prepended as one line to every script that is executed or saved.
        # The creator only ever sees and edits its own code.
        self.helpers = (PROJECT / cfg["helpers"]) if cfg.get("helpers") else None

    def wrap(self, code):
        return helpers_preamble.wrap(self.helpers, code) if self.helpers else code

    def unshift_traceback(self, text):
        """With the 1-line preamble, the creator's line N is line N+1 of the executed script: report N."""
        if not self.helpers or not text:
            return text
        return re.sub(rf'(File "{re.escape(self.name)}\.py", line )(\d+)',
                      lambda m: f"{m.group(1)}{max(1, int(m.group(2)) - 1)}", text)

    def log(self, **e):
        e["t"] = utcnow().isoformat(timespec="seconds")
        self.events.write(json.dumps(e, default=str) + "\n")
        self.events.flush()

    def budget_left(self):
        return self.cfg.get("budget_usd_per_instance", 1e9) - self.ledger.cost()[0] - self.inherited_cost

    # -- LLM calls
    def _call(self, role, stage, user_content, tag):
        if role == "critic":   # self_critique_upstream: the creator model with upstream's critique system prompt
            from core.visual_critique import critique_system_prompt
            s, ctx, sysp, role = self.cs, self.cctx, critique_system_prompt("text_to_3d"), "creator"
        else:
            s, ctx, sysp = (self.cs, self.cctx, self.csys) if role == "creator" else (self.js, self.jctx, self.jsys)
        (self.dir / f"{tag}.prompt.txt").write_text(
            user_content if isinstance(user_content, str) else
            "\n".join(p["text"] if p["type"] == "text" else f"<image {p.get('name')}>" for p in user_content))
        if tag.startswith("iter0.a0."):
            stage = "attempt0"   # first creator attempt billed as its own stage (= B0 single-shot)
        t0 = time.time()
        text, usage = call_provider(ctx, s, sysp, user_content)
        lat = time.time() - t0
        thoughts = usage.pop("_thoughts_text", "") if usage else ""
        if thoughts:
            (self.dir / f"{tag}.thinking.txt").write_text(thoughts)
        self.ledger.add(stage, role, s.model, usage or {}, lat)
        (self.dir / f"{tag}.response.txt").write_text(text or "")
        self.log(ev="call", role=role, stage=stage, tag=tag, latency_s=round(lat, 2),
                 usage={k: (usage or {}).get(k) for k in TOKEN_KEYS + ("served_model",)})
        return text or ""

    def creator_code(self, stage, user_content, tag):
        """Call the creator until it returns parseable Python (parse_retries like upstream)."""
        err = None
        for p in range(self.cs.parse_retries + 1):
            text = self._call("creator", stage, user_content, f"{tag}.p{p}")
            if not text.strip():
                return None, "empty response"
            code = strip_code_fence(text)
            try:
                ast.parse(code)
                return code, None
            except SyntaxError as e:
                err = f"SyntaxError: {e}"
        return None, err

    # -- execution in our server
    def execute(self, sess, code):
        """Run the script, then force evaluation of every mesh (modifiers, geometry nodes) under a time
        limit. A scene Blender can't evaluate in time is ERR_TIMEOUT, upstream's status for the same case:
        the export/render would hang too (Pillow: a 27,750-face cage under Subsurf levels=2 never finished)."""
        fail = {"n_meshes": 0, "n_views_rendered": 0}
        t_exec, t_eval = self.cfg.get("exec_timeout", 300), self.cfg.get("eval_timeout", 120)
        sess.call("reset")
        try:
            r = sess.call("exec_python", code=code, filename=f"{self.name}.py", timeout=t_exec)
        except SessionCrashed:
            return {"status": "ERR_TIMEOUT", "error": f"script did not finish within {t_exec}s", **fail}
        if not r["ok"]:
            return {"status": "ERR_EXEC", "error": r["traceback"], **fail}
        try:
            ev = sess.call("exec_python", code=EVAL_ALL, timeout=t_eval)
        except SessionCrashed:
            return {"status": "ERR_TIMEOUT", **fail,
                    "error": f"the script ran, but Blender could not evaluate the resulting meshes (modifiers / "
                             f"geometry nodes) within {t_eval}s: the geometry is far too dense. Reduce subdivision "
                             f"levels, cuts and modifier stacks."}
        n_faces = int((ev.get("stdout") or "0").strip().splitlines()[-1] or 0)
        if n_faces > self.cfg.get("max_eval_faces", 3_000_000):
            return {"status": "ERR_TIMEOUT", **fail,
                    "error": f"evaluated geometry has {n_faces:,} faces, too heavy to render; reduce density."}
        sess.call("exec_python", code=DROP_CAMS_LIGHTS)
        n = sess.call("scene_summary")["n_meshes"]
        if not n:
            return {"status": "ERR_NO_MESH", "error": "Script ran but produced no mesh objects",
                    "n_meshes": 0, "n_views_rendered": 0}
        return {"status": "OK", "n_meshes": n, "error": None}

    def load_iter0(self, sess):
        """--init-from: take attempt0/iter0 from the source run. Returns (good code or None, attempts)."""
        src = self.init_from
        snap = lambda st: src / "snapshots" / st / self.name / f"{self.name}.py"
        a0, i0 = snap("attempt0"), snap("iter0")
        if not i0.exists():
            raise RuntimeError(f"init-from: {i0} missing")
        self.init_attempt0 = a0.read_text() if a0.exists() else ""
        code = i0.read_text()
        (self.dir / "iter0.from_source.py").write_text(code)
        src_res = json.loads((src / "loop_results.json").read_text()).get(self.name, {})
        src_att = src_res.get("iter0_attempts") or []
        ran_in_source = bool(src_att) and src_att[-1].get("status") == "OK"
        att = [{"source": src.name, "source_attempts": [a.get("status") for a in src_att]}]
        if not ran_in_source:
            self.log(ev="init_from", source=src.name, ran_in_source=False)
            return None, att
        res = self.execute(sess, code)   # confirm it still runs here (no API call)
        att.append({"recheck_status": res["status"], "error": (res.get("error") or "")[-400:]})
        self.log(ev="init_from", source=src.name, ran_in_source=True, recheck=res["status"])
        return (code if res["status"] == "OK" else None), att

    def generate_until_runs(self, sess, stage, first_content, tag):
        """First creator call + upstream-style error-feedback retries. Returns (code or None, attempts)."""
        content, last_code, attempts = first_content, None, []
        R = self.cfg.get("error_retries", 2)
        for a in range(R + 1):
            code, perr = self.creator_code(stage, content, f"{tag}.a{a}")
            if code is None:
                attempts.append({"attempt": a, "status": "ERR_PARSE", "error": perr})
                break
            last_code = code
            (self.dir / f"{tag}.a{a}.py").write_text(code)
            res = self.execute(sess, self.wrap(code))
            res["error"] = self.unshift_traceback(res.get("error"))
            attempts.append({"attempt": a, "status": res["status"], "error": (res.get("error") or "")[-400:]})
            self.log(ev="exec", stage=stage, attempt=a, status=res["status"])
            if res["status"] == "OK":
                return code, attempts
            if a == R or self.budget_left() <= 0:
                break
            content = build_render_feedback_content(original_user_content=self.task, prev_code=last_code,
                                                    render_log=res, attempt_num=a + 2, max_attempts=R + 1)
        return None, attempts

    # -- topology-facts feedback (feedback_mode: topology_facts; topology ladder rung 4). Own-output only:
    # harness/mesh_flow.py's metrics on the agent's own current scene, per object. No judge, no ground truth.
    TOPO_SNIPPET = (
        "import sys, json, bpy\n"
        "sys.path.insert(0, {harness!r})\n"
        "from mesh_flow import _analyze\n"
        "objs = sorted((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: -len(o.data.polygons))\n"
        "out = {{'instance': _analyze(objs) if objs else {{}}, 'objects': []}}\n"
        "for o in objs[:{max_objects}]:\n"
        "    r = _analyze([o])\n"
        "    sides = [len(f.vertices) for f in o.data.polygons]\n"
        "    r.update(name=o.name, cage_faces=len(sides), cage_tris=sum(n == 3 for n in sides), "
        "cage_ngons=sum(n > 4 for n in sides))\n"
        "    out['objects'].append(r)\n"
        "out['n_mesh_objects'] = len(objs)\n"
        "print('TOPO_JSON' + json.dumps(out))\n")

    def topology_facts(self, sess):
        """Measure the scene currently in the session (the script must already have been executed)."""
        code = self.TOPO_SNIPPET.format(harness=str(PROJECT / "harness"), max_objects=self.cfg.get("topology_max_objects", 12))
        r = sess.call("exec_python", code=code, timeout=self.cfg.get("eval_timeout", 120))
        line = [l for l in (r.get("stdout") or "").splitlines() if l.startswith("TOPO_JSON")]
        if not r.get("ok") or not line:
            return {"error": (r.get("traceback") or "no output")[-800:]}
        return json.loads(line[-1][len("TOPO_JSON"):])

    @staticmethod
    def topology_score(tf):
        """Lower is better: area-weighted bad edge-loop terminations per 100 edges (None if unmeasurable)."""
        return (tf.get("instance") or {}).get("loop_bad_term_per100")

    @staticmethod
    def topology_feedback_text(tf):
        if "error" in tf:
            return "The topology of your script could not be measured."
        inst = tf.get("instance") or {}
        f = lambda v, d=1: "n/a" if v is None else f"{v:.{d}f}"  # noqa: E731
        lines = ["Measured topology of your current script (evaluated mesh with Subdivision Surface switched off; "
                 "coincident vertices merged). These are measurements of YOUR model, not of any reference.",
                 f"Overall: {inst.get('modeled_faces', 0)} faces in {tf.get('n_mesh_objects', 0)} mesh objects; "
                 f"bad edge-loop terminations {f(inst.get('loop_bad_term_per100'))} per 100 edges; "
                 f"high-valence (>=6) vertices {f(100 * (inst.get('high_valence_frac') or 0), 2)}% of vertices; "
                 f"edges on loops that close {f(100 * (inst.get('closed_loop_edge_frac') or 0), 0)}%.",
                 "Per object (largest first):"]
        for o in tf.get("objects", []):
            lines.append(f"- {o.get('name')}: {o.get('cage_faces')} faces ({o.get('cage_tris')} triangles, "
                         f"{o.get('cage_ngons')} n-gons); bad loop terminations {f(o.get('loop_bad_term_per100'))}/100 edges; "
                         f"high-valence vertices {f(100 * (o.get('high_valence_frac') or 0), 2)}%")
        lines.append(
            "Goal: clean quad topology. Every face a quad; no poles of valence 6 or more (triangle fans, UV-sphere "
            "poles, cylinder caps); edge loops that run continuously around the form. Fix the worst objects first: "
            "replace triangle-fan or n-gon caps with quad caps, build round parts from a subdivided cube or a quad "
            "grid instead of UV spheres and fan-capped cylinders, and model connected parts from one base mesh by "
            "extruding faces instead of stacking primitives. Keep the object's shape and parts as they are.")
        return "\n".join(lines)

    # -- 3DCodeBench visual self-critique (feedback_mode: self_critique_upstream). Mirrors upstream
    # core/runner.py's visual_feedback stage: one creator call sees its own code + upstream's 4 eval-style
    # renders of it, and answers NEEDS_FIX: NO, or NEEDS_FIX: YES + a full corrected script (upstream prompts
    # verbatim). DONE / MALFORMED / unparseable fix -> stop with the current script; a fix that doesn't run ->
    # revert to the current script and stop (upstream reverts on a failed render). No error retries on fixes.
    # Own output only: the renders are of this script; image names are relabeled because upstream's
    # Image_0xx names coincide with the GT reference image names that check_no_gt.py flags.
    def self_critique_round(self, sess, stage, good, k, N):
        from core.visual_critique import build_critique_user_content, parse_critique_response
        rd = self.dir / f"selfcrit_iter{k}"
        rd.mkdir(exist_ok=True)
        (rd / f"{self.name}.py").write_text(self.wrap(good))
        runner._render_views_for_instance(rd, self.name, BLENDER, self.cs.render_samples, self.cs.render_resolution,
                                          self.cs.render_engine, self.cs.render_timeout)
        if not list((rd / "renders").glob("Image_0*.png")):
            self.log(ev="self_critique", stage=stage, status="render_failed")
            return "render_failed", None
        content = build_critique_user_content(self.task, good, rd / "renders", iter_num=k, max_iter=N, task="text_to_3d")
        az = {"Image_005.png": "az45", "Image_015.png": "az135", "Image_025.png": "az225", "Image_035.png": "az315"}
        for p in content:
            if p.get("type") == "image":
                p["name"] = f"cycles_default_upstream_{az.get(p.get('name'), 'view')}"
        text = self._call("critic", stage, content, f"iter{k}.selfcrit")
        decision, assessment, new_code = parse_critique_response(text)
        rec = {"iter": k, "decision": decision, "assessment": assessment}
        status = {"DONE": "self_critique_done", "MALFORMED": "critique_malformed"}.get(decision)
        if decision == "FIX":
            try:
                ast.parse(new_code or "")
            except SyntaxError:
                status = "fix_unparseable"
        if status is None:
            (self.dir / f"{stage}.a0.py").write_text(new_code)
            res = self.execute(sess, self.wrap(new_code))
            rec["exec_status"] = res["status"]
            rec["exec_error"] = (res.get("error") or "")[-1500:]
            status = "fixed" if res["status"] == "OK" else "fix_failed_reverted"
        (self.dir / f"iter{k}.verdict.json").write_text(json.dumps(rec, indent=1))
        self.log(ev="self_critique", stage=stage, decision=decision, status=status)
        return status, (new_code if status == "fixed" else None)

    # -- feedback for the judge
    def feedback(self, sess, k):
        fb_dir = self.dir / f"feedback_iter{k}"
        images = []
        for i, spec in enumerate(self.cfg.get("render_condition") or [DEFAULT_RENDER]):
            spec = {**DEFAULT_RENDER, **spec}
            res = sess.call("render_views", out_dir=str(fb_dir / f"r{i}"), layout="contact_sheet",
                            timeout=900, **spec)
            images.append((f"{spec['shading']}_{spec['views']}", res["contact_sheet"]))
        facts = sess.call("part_report", top_k=40)
        (fb_dir / "part_report.json").write_text(json.dumps(facts, indent=1))
        return images, facts

    @staticmethod
    def facts_text(f):
        if not f.get("n_parts"):
            return "No mesh parts."
        lines = [f"- bounding box (m): {f['bbox_size']}",
                 f"- connected parts: {f['n_parts']} (effective {f['eff_parts']}, {f['n_part_types']} distinct shapes); "
                 f"separate islands after joining touching parts: {f['n_islands']}",
                 f"- floating parts (touch nothing): {f['floating_parts']} "
                 f"({f['floating_area_frac']:.1%} of surface)",
                 f"- parts pushed into another part: {f['penetrating_part_frac']:.0%}; "
                 f"surface hidden inside other parts: {f['buried_area_frac']:.1%}"]
        fl = [p for p in f["per_part_top"] if p["floating"]][:8]
        if fl:
            lines.append("- floating parts (id, object, center xyz, area share):")
            lines += [f"    #{p['rank']} {p['obj']} at {p['center']} ({p['area_share']:.1%})" for p in fl]
        return "\n".join(lines)

    def judge(self, stage, images, facts, k):
        # measured_facts: false (L1-facts ablation) -> facts are still computed and saved for analysis,
        # but neither the judge nor the creator sees them.
        facts_block = (f"# Measured geometry facts\n\n{self.facts_text(facts)}\n\n"
                       if self.cfg.get("measured_facts", True) else "")
        parts = [{"type": "text", "text": f"# Description the object must match\n\n{self.task}\n\n"
                                          f"{facts_block}# Renders (review round {k})"}]
        for label, path in images:
            parts.append({"type": "text", "text": f"[{label}]"})
            parts.append({"type": "image", "data": Path(path).read_bytes(), "mime": "image/png", "name": label})
        for attempt in range(2):
            text = self._call("judge", stage, parts, f"iter{k}.judge{attempt}")
            m = re.search(r"\{.*\}", text, re.S)
            try:
                v = json.loads(m.group(0)) if m else None
                if isinstance(v, dict) and "done" in v:
                    v.setdefault("issues", [])
                    return v
            except json.JSONDecodeError:
                pass
        return {"done": False, "issues": [{"part": "?", "problem": text[:1500], "severity": "medium",
                                           "suggestion": ""}], "parse_error": True}

    @staticmethod
    def feedback_text(verdict, facts_txt=None, max_issues=5):
        """max_issues: config `max_feedback_issues` (default 5, as in every run before J1; null = pass all)."""
        lines = []
        if verdict.get("summary"):
            lines.append(f"Summary: {verdict['summary']}")
        for i, it in enumerate(verdict.get("issues", [])[:max_issues], 1):
            lines.append(f"{i}. [{it.get('severity', '?')}] {it.get('part', '')}: {it.get('problem', '')}"
                         + (f" -> {it['suggestion']}" if it.get("suggestion") else ""))
        if facts_txt is not None:
            lines.append("\nMeasured geometry facts of your current script:\n" + facts_txt)
        return "\n".join(lines)

    # -- main loop
    def run(self):
        N = self.cfg.get("max_iters", 3)
        stages = [f"iter{k}" for k in range(N + 1)]
        result = {"instance": self.name, "stop_reason": None, "iters_used": 0, "verdicts": []}
        sess = BlenderSession(log_path=str(self.dir / "blender.log")).start()
        try:
            if self.init_from:
                good, att = self.load_iter0(sess)
            else:
                good, att = self.generate_until_runs(sess, "iter0", self.task, "iter0")
            result["iter0_attempts"] = att
            if good is None:
                # nothing ever ran: every stage holds the last generated (failing) script, as B1 would
                last = sorted(self.dir.glob("iter0.a*.py")) or sorted(self.dir.glob("iter0.from_source.py"))
                self.stage_code = {s: (last[-1].read_text() if last else "") for s in stages}
                result["stop_reason"] = "never_executed"
                if self.init_from and att and len(att) > 1:   # ran in source but not here
                    result["stop_reason"] = "init_recheck_failed"
                return result
            self.stage_code["iter0"] = good
            for k in range(1, N + 1):
                stage = f"iter{k}"
                if self.budget_left() <= 0:
                    result["stop_reason"] = "budget"
                    break
                sess.call("reset")
                sess.call("exec_python", code=self.wrap(good), filename=f"{self.name}.py")
                sess.call("exec_python", code=DROP_CAMS_LIGHTS)
                if self.cfg.get("feedback_mode") == "topology_facts":
                    tf = self.topology_facts(sess)
                    (self.dir / f"iter{k}.topology_facts.json").write_text(json.dumps(tf, indent=1))
                    cur = self.topology_score(tf)
                    if cur is None or cur <= self.cfg.get("topology_target", 1.0):
                        result["stop_reason"] = f"topology_ok@{k}" if cur is not None else f"topology_unmeasurable@{k}"
                        break
                    content = self.cfg["_revise_template"].format(task=self.task, code=good, round=k, max_rounds=N,
                                                                   feedback=self.topology_feedback_text(tf))
                    new, att = self.generate_until_runs(sess, stage, content, stage)
                    result.setdefault("revise_attempts", {})[stage] = att
                    if new is None:
                        result["stop_reason"] = f"revision_failed@{k}"
                        break
                    tf2 = self.topology_facts(sess)   # the session now holds the revision (generate_until_runs ran it)
                    new_score = self.topology_score(tf2)
                    keep = new_score is not None and new_score < cur
                    (self.dir / f"iter{k}.revision_topology.json").write_text(json.dumps(
                        {"before": cur, "after": new_score, "kept": keep, "facts": tf2}, indent=1))
                    result.setdefault("topology_rounds", []).append({"iter": k, "before": cur, "after": new_score, "kept": keep})
                    self.log(ev="topology_round", stage=stage, before=cur, after=new_score, kept=keep)
                    if keep:   # own-output do-no-harm: keep a revision only if its measured topology improved
                        good = new
                        self.stage_code[stage] = good
                        result["iters_used"] = k
                    continue
                if self.cfg.get("feedback_mode") == "self_critique_upstream":
                    status, new = self.self_critique_round(sess, stage, good, k, N)
                    result.setdefault("self_critique", []).append({"iter": k, "status": status})
                    if new is None:
                        result["stop_reason"] = f"{status}@{k}"
                        break
                    good = new
                    self.stage_code[stage] = good
                    result["iters_used"] = k
                    continue
                topo_txt = None
                if self.cfg.get("feedback_mode") == "judge_plus_topology":
                    # measured on the current good script, before the feedback renders touch the scene
                    tf = self.topology_facts(sess)
                    (self.dir / f"iter{k}.topology_facts.json").write_text(json.dumps(tf, indent=1))
                    cur = self.topology_score(tf)
                    topo_ok = cur is None or cur <= self.cfg.get("topology_target", 1.0)
                    result.setdefault("topology_rounds", []).append({"iter": k, "before": cur, "ok": topo_ok})
                    topo_txt = None if topo_ok else self.topology_feedback_text(tf)
                images, facts = self.feedback(sess, k)
                verdict = self.judge(stage, images, facts, k)
                (self.dir / f"iter{k}.verdict.json").write_text(json.dumps(verdict, indent=1))
                result["verdicts"].append({"iter": k, "done": verdict.get("done"),
                                           "scores": verdict.get("scores"), "n_issues": len(verdict["issues"])})
                self.log(ev="verdict", stage=stage, done=verdict.get("done"), scores=verdict.get("scores"))
                if verdict.get("done") and topo_txt is None:
                    result["stop_reason"] = f"judge_done@{k}"
                    break
                if verdict.get("done"):   # judge_plus_topology: judge satisfied, topology not yet clean
                    fb = "The reviewer found no remaining visual issues; keep the shape as it is."
                else:
                    fb = self.feedback_text(verdict, self.facts_text(facts)
                                            if self.cfg.get("measured_facts", True) else None,
                                            max_issues=self.cfg.get("max_feedback_issues", 5))
                if topo_txt is not None:
                    fb += "\n\n" + topo_txt
                content = self.cfg["_revise_template"].format(task=self.task, code=good, round=k, max_rounds=N,
                                                              feedback=fb)
                if self.cfg.get("creator_sees_renders"):
                    content = [{"type": "text", "text": content}] + [
                        {"type": "image", "data": Path(p).read_bytes(), "mime": "image/png", "name": lab}
                        for lab, p in images]
                new, att = self.generate_until_runs(sess, stage, content, stage)
                result.setdefault("revise_attempts", {})[stage] = att
                if new is None:
                    result["stop_reason"] = f"revision_failed@{k}"   # do-no-harm: keep last good
                    break
                good = new
                self.stage_code[stage] = good
                result["iters_used"] = k
            result["stop_reason"] = result["stop_reason"] or "max_iters"
            return result
        except Exception as e:  # noqa: BLE001  record and keep the pool alive
            result["stop_reason"] = f"harness_error: {type(e).__name__}: {e}"
            result["traceback"] = traceback.format_exc()
            return result
        finally:
            a0 = self.dir / "iter0.a0.py"   # first attempt as written (B0); "" if it never parsed
            if self.init_from:
                self.stage_code["attempt0"] = getattr(self, "init_attempt0", "")
            else:
                self.stage_code["attempt0"] = a0.read_text() if a0.exists() else ""
            prev = self.stage_code.get("iter0", "")
            for s in stages:                      # carry the last good script forward
                prev = self.stage_code.get(s, prev)
                self.stage_code[s] = prev
            if self.helpers:                      # saved snapshots are self-contained: preamble + model code
                self.stage_code = {s: self.wrap(c) for s, c in self.stage_code.items()}
            try:
                sess.close()
            except Exception:  # noqa: BLE001
                pass
            self.events.close()


# ---------------------------------------------------------------- scoring artifacts

def build_snapshots(run_dir, inst_results, stages, workers, reuse_from=None):
    """Write snapshots/<stage>/<inst>/<inst>.py and run upstream export+render on each (identical code
    is rendered once and copied)."""
    jobs, done_hash = [], {}
    for name, codes in inst_results.items():
        for s in stages:
            d = run_dir / "snapshots" / s / name
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{name}.py").write_text(codes[s])
            jobs.append((name, s, d, hashlib.sha1(codes[s].encode()).hexdigest()))
    first = {}
    if reuse_from:   # --init-from: identical script at the same stage in the source run -> copy its eval artifacts
        for name, s, d, h in jobs:
            sd = reuse_from / "snapshots" / s / name
            sp = sd / f"{name}.py"
            if ((name, h) not in first and sp.exists() and hashlib.sha1(sp.read_bytes()).hexdigest() == h
                    and (sd / "glb").exists() and (sd / "renders").exists()):
                for sub in ("glb", "renders"):
                    shutil.copytree(sd / sub, d / sub)
                first[(name, h)] = d
        reused = set(first.values())
    else:
        reused = set()
    for name, s, d, h in jobs:
        first.setdefault((name, h), d)

    def work(d):
        runner._export_glb_for_instance(d, d.name, BLENDER, 600)
        runner._render_views_for_instance(d, d.name, BLENDER, 64, 512, "CYCLES", 600)

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(work, sorted(set(first.values()) - reused)))
    for name, s, d, h in jobs:
        src = first[(name, h)]
        if src != d:
            for sub in ("glb", "renders"):
                if (src / sub).exists() and not (d / sub).exists():
                    shutil.copytree(src / sub, d / sub)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--instances", nargs="+", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--init-from", type=Path, help="source loop run dir: reuse its attempt0/iter0 scripts")
    a = ap.parse_args()
    init_from = a.init_from.resolve() if a.init_from else None
    if init_from:
        missing = [n for n in a.instances if not (init_from / "snapshots" / "iter0" / n / f"{n}.py").exists()]
        if missing or not (init_from / "loop_results.json").exists():
            raise SystemExit(f"--init-from {init_from}: missing loop_results.json or iter0 snapshots for {missing[:5]}")
    dotenv = load_dotenv()
    cfg = yaml.safe_load(a.config.read_text())
    cfg["_revise_template"] = (HERE / "prompts" / "creator_revise_template.txt").read_text()
    creator_s, judge_s = provider_settings(cfg["creator"]), provider_settings(cfg["judge"])
    mp = load_pricing()
    for s in (creator_s, judge_s):
        if mp.PRICING.get(s.model) is None:
            raise SystemExit(f"no price for {s.model}; add it to harness/pricing.json")
    run_dir = PROJECT / "runs" / f"{utcnow():%Y%m%dT%H%M%SZ}_{a.name}"
    run_dir.mkdir(parents=True)
    shutil.copy(a.config, run_dir / "config.yaml")
    # `judge_prompt:` in the config overrides the default (judge_system.txt, or judge_system_nofacts.txt
    # when measured_facts is false)
    jsys = (HERE / "prompts" / (cfg.get("judge_prompt") or ("judge_system.txt" if cfg.get("measured_facts", True)
                                                            else "judge_system_nofacts.txt"))).read_text()
    csys = creator_system_prompt(creator_s, cfg.get("api_reference"))
    if cfg.get("creator_extra_prompt"):   # B1+instruct (topology ladder rung 2): plain text appended to the creator prompt
        csys = csys.rstrip() + "\n\n" + (PROJECT / cfg["creator_extra_prompt"]).read_text().rstrip() + "\n"
    if cfg.get("helpers"):   # B1+T3: helper docs appended to the creator system prompt
        if init_from:
            raise SystemExit("helpers: and --init-from can't be combined (iter0 must be written with the helpers)")
        csys = csys.rstrip() + "\n\n" + (PROJECT / cfg["helpers_doc"]).read_text().rstrip() + "\n"
    N = cfg.get("max_iters", 3)
    # attempt0 = first creator attempt (B0 single-shot); iter0 = after error retries (B1); iterK = judge rounds
    stages = ["attempt0"] + [f"iter{k}" for k in range(N + 1)]
    manifest = {"name": a.name, "kind": "creator_judge_loop", "argv": sys.argv,
                "started_utc": utcnow().isoformat(timespec="seconds"), "instances": a.instances,
                "config": redact({k: v for k, v in cfg.items() if not k.startswith("_")}),
                "dotenv_keys_loaded": dotenv,
                "creator": {"model": creator_s.model, "thinking": creator_s.thinking},
                "judge": {"model": judge_s.model, "thinking": judge_s.thinking},
                "code": {"harness_tree_hash": tree_hash(PROJECT / "harness"),
                         "3dcodebench_commit": sh(["git", "rev-parse", "HEAD"], cwd=BENCH),
                         "3dcodebench_dirty_files": sh(["git", "status", "--porcelain"], cwd=BENCH).splitlines()},
                "stage_results": [{"stage": s} for s in stages],
                "helpers": ({"module": cfg["helpers"], "doc": cfg.get("helpers_doc"),
                             "preamble_line": helpers_preamble.preamble(PROJECT / cfg["helpers"]).split("  ", 1)[1]}
                            if cfg.get("helpers") else None),
                "init_from": ({"run": init_from.name, "stages_reused": ["attempt0", "iter0"],
                               "note": "attempt0/iter0 scripts copied from the source run; their generation cost "
                                       "is in summary.json inherited_cost_usd, not in usage.csv"}
                              if init_from else None)}
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))

    mk = lambda st: openrouter_provider.build_ctx(st) if st.provider == "openrouter" else build_provider_ctx(st)  # noqa: E731
    cctx, jctx = mk(creator_s), mk(judge_s)
    insts = {}

    def one(name):
        inst = Instance(name, cfg, creator_s, judge_s, (cctx, jctx), (csys, jsys), mp, run_dir, init_from)
        res = inst.run()
        insts[name] = inst
        c, _ = inst.ledger.cost()
        print(f"[{res['stop_reason']:>18s}] {name}  iters={res['iters_used']}  ${c:.4f}", flush=True)
        return name, res

    with ThreadPoolExecutor(a.workers) as ex:
        results = dict(ex.map(one, a.instances))
    (run_dir / "loop_results.json").write_text(json.dumps(results, indent=1, default=str))

    # usage.csv: one row per (stage, instance), creator + judge summed, split columns kept
    rows, warns = [], set()
    for name, inst in insts.items():
        for s in stages:
            rec = {"stage": s, "instance": name, "status": "OK"}
            tot = {k: 0 for k in TOKEN_KEYS}
            served = set()
            for role in ("creator", "judge"):
                r = inst.ledger.rows.get((s, role))
                c, w = price(mp, r["model"], r) if r else (0.0, None)
                warns |= {w} if w else set()
                rec[f"{role}_calls"] = r["calls"] if r else 0
                rec[f"{role}_cost_usd"] = round(c or 0, 6)
                for k in TOKEN_KEYS:
                    tot[k] += (r or {}).get(k, 0)
                served |= (r or {}).get("served_models", set())
            rec.update(tot)
            rec["cost_usd"] = round(rec["creator_cost_usd"] + rec["judge_cost_usd"], 6)
            rec["served_models"] = ";".join(sorted(served))
            rec["critique_iters"] = results[name]["iters_used"]
            rows.append(rec)
    with open(run_dir / "usage.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    total = round(sum(r["cost_usd"] for r in rows), 4)
    summary = {"total_cost_usd": total,
               "creator_cost_usd": round(sum(r["creator_cost_usd"] for r in rows), 4),
               "judge_cost_usd": round(sum(r["judge_cost_usd"] for r in rows), 4),
               "per_stage_cost_usd": {s: round(sum(r["cost_usd"] for r in rows if r["stage"] == s), 4)
                                      for s in stages},
               "stop_reasons": {n: r["stop_reason"] for n, r in results.items()},
               "price_warnings": sorted(warns)}
    if init_from:
        inh = [r for r in csv.DictReader(open(init_from / "usage.csv"))
               if r["instance"] in insts and r["stage"] in ("attempt0", "iter0")]
        summary["inherited_cost_usd"] = round(sum(float(r["cost_usd"]) for r in inh), 4)
        summary["init_from"] = init_from.name
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))

    print("building scoring snapshots with upstream exporter/renderer ...", flush=True)
    build_snapshots(run_dir, {n: i.stage_code for n, i in insts.items()}, stages, a.workers, init_from)
    manifest["ended_utc"] = utcnow().isoformat(timespec="seconds")
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Run saved to {run_dir}\nscore with: python3 harness/score_run.py {run_dir}")


if __name__ == "__main__":
    main()
