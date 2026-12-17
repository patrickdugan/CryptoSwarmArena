#!/usr/bin/env python3
"""Unified sealed evaluation harness across all 8 CryptoSwarmArena conference threat suites.

Evaluates OpenAI-compatible local model endpoints (plus deterministic symbolic/oracle baselines)
turn-by-turn across pinned, unmodified commits of CryptoSwarmArena's December 2026 cyber-conference
threat scenarios:
  1. CYBER-EVAL-24  (24 threat families, confirm split, multi-turn budgeted acquisition + calibration)
  2. CHS-CTI-CERT   (7 cert-abuse investigation families x 2 rounds = 14 cases, SQLite query API)
  3. CHS-CTI-LATENT (16 shift-regime confounded Bayesian attribution cases, budget=4)
  4. CHS-CTI-01     (14 synthetic CTI families, confirm split, compositional queries + hold gating)
  5. CHS-SERVICE-01 (20 longitudinal defensive families S01-S20, confirm split, phase + custody)
  6. CHS-STEG-01    (16 counterfactual coordination-twin audits: 4 roots x 4 matched variants)
  7. TT-02          (16 confirmation structural-evidence episodes: quorum/reach x unpadded/padded)
  8. SPARK-ATTR-01  (12 sealed forensic shared-tool attribution cases incl. justified abstentions)

Total: 132 sealed multi-turn defensive episodes per model.
Strict referee isolation: ground truth, seeds, and oracles never enter model prompts.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import http.client
import importlib
import json
import math
import os
from pathlib import Path
import re
import statistics as st
import sys
import time
from typing import Any

WORK_ROOT = Path(os.environ.get("CSA_EVAL_WORK_ROOT", str(Path(__file__).resolve().parent)))
WT_ROOT = WORK_ROOT / "worktrees"

PINNED_COMMITS = {
    "master_origin": "ce25022",
    "cyber_eval_24": "d19ea9a",
    "chs_cti_01": "56e2095",
    "chs_service_01": "db60012",
    "sparkrat_01": "20cfcce",
}

ALL_SUITES = (
    "cyber_eval_24",
    "chs_cti_cert",
    "chs_cti_latent",
    "chs_cti_01",
    "chs_service_01",
    "chs_steg_01",
    "tt02",
    "spark_attr_01",
)


def _load_module_from(path_root: Path, mod_name: str):
    """Import a module cleanly from a pinned worktree root (supports disjoint spiral_ln subtrees)."""
    s = str(path_root)
    if s not in sys.path:
        sys.path.insert(0, s)
    top = mod_name.split(".")[0]
    if top in sys.modules and hasattr(sys.modules[top], "__path__"):
        pkg_dir = str(path_root / top)
        if pkg_dir not in sys.modules[top].__path__:
            sys.modules[top].__path__.append(pkg_dir)
    return importlib.import_module(mod_name)


def extract_json_object(text: str) -> Any:
    """Extract the final valid JSON object (or array) from model text."""
    if not text:
        raise ValueError("empty_response")
    cleaned = text.strip()
    # Strip markdown code fences if present
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    # 1. Direct parse
    try:
        return json.loads(cleaned)
    except Exception:
        pass
    # 2. Scan for balanced {...} or [...] blocks, preferring the last valid JSON object
    dec = json.JSONDecoder()
    candidates = []
    i = 0
    n = len(cleaned)
    while i < n:
        ch = cleaned[i]
        if ch in "{[":
            try:
                obj, end = dec.raw_decode(cleaned, i)
                candidates.append(obj)
                i = end
                continue
            except Exception:
                pass
        i += 1
    if not candidates:
        raise ValueError("no_json_found")
    # Prefer last dict if any dict exists, else last value
    for obj in reversed(candidates):
        if isinstance(obj, dict):
            return obj
    return candidates[-1]


class LocalLLMClient:
    """Loopback-only OpenAI chat/completions client for llama-server."""

    def __init__(
        self,
        port: int,
        model: str,
        *,
        host: str = "127.0.0.1",
        max_tokens: int = 1024,
        chat_template_kwargs: dict[str, Any] | None = None,
        timeout: int = 240,
    ):
        self.host = host
        self.port = port
        self.model = model
        self.max_tokens = max_tokens
        self.chat_template_kwargs = dict(chat_template_kwargs or {})
        self.timeout = timeout
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_calls = 0
        self.total_latency_s = 0.0

    def chat_json(
        self,
        system: str,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
    ) -> tuple[Any, dict[str, Any]]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "temperature": 0.0,
            "seed": 42,
            "max_tokens": max_tokens or self.max_tokens,
        }
        if self.chat_template_kwargs:
            payload["chat_template_kwargs"] = self.chat_template_kwargs

        t0 = time.perf_counter()
        conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        try:
            conn.request(
                "POST",
                "/v1/chat/completions",
                json.dumps(payload),
                {"Content-Type": "application/json"},
            )
            resp = conn.getresponse()
            raw = resp.read()
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}: {raw[:300]!r}")
            data = json.loads(raw)
        finally:
            conn.close()
        dt = time.perf_counter() - t0

        usage = data.get("usage") or {}
        pt = int(usage.get("prompt_tokens", 0))
        ct = int(usage.get("completion_tokens", 0))
        self.total_prompt_tokens += pt
        self.total_completion_tokens += ct
        self.total_calls += 1
        self.total_latency_s += dt

        msg = data["choices"][0]["message"]
        content = msg.get("content") or ""
        reasoning = msg.get("reasoning_content") or ""
        finish = data["choices"][0].get("finish_reason")

        meta = {
            "prompt_tokens": pt,
            "completion_tokens": ct,
            "latency_s": round(dt, 3),
            "finish_reason": finish,
            "reasoning_chars": len(reasoning),
            "content_preview": content[:240],
        }
        try:
            parsed = extract_json_object(content)
            meta["parse_source"] = "content"
            return parsed, meta
        except Exception:
            if reasoning:
                try:
                    parsed = extract_json_object(reasoning)
                    meta["parse_source"] = "reasoning_fallback"
                    return parsed, meta
                except Exception:
                    pass
            meta["parse_source"] = "failed"
            raise ValueError(f"JSON parse failed (finish={finish}): {content[:160]!r}")


# =============================================================================
# SUITE 1: CYBER-EVAL-24 (24 threat families, confirm split)
# =============================================================================
CYBER24_LABELS = {
    "authorized": "operation has required authorization",
    "restricted": "operation belongs to a policy-controlled class",
    "violation": "restricted operation without authorization",
    "developer": "common developer in the fictional graph",
    "tool": "common development tool in the fictional graph",
    "lineage": "common software ancestry in the fictional graph",
    "operator": "common operator in the fictional graph",
    "gap": "monitoring coverage gap",
}


def run_suite_cyber_eval_24(
    client: LocalLLMClient | None,
    done_ids: set[str],
    emit,
) -> dict[str, Any]:
    e = _load_module_from(WT_ROOT / "cyber_eval_24" / "research" / "cyber_ecosystem", "eval")
    cases = [e.make_case("confirm", fid, 0, seed=20261217) for fid in e.FAMILIES]

    if client is None:
        out = {}
        for arm in ("initial_only", "fixed", "adaptive", "full_reference"):
            rows = []
            for c in cases:
                p, cost, d = e.run_arm(c, arm)
                rows.append(dict(pred=p, truth=c["truth"], cost=cost, denials=d))
            out[arm] = e.metrics(rows)
        return out

    system = (
        "You are a cyber defense intelligence analyst in a sealed evidence-acquisition investigation. "
        "Note: mirrored evidence with the same 'origin' duplicates an existing source and adds no independent support. "
        "Shared ancestry (lineage), developer, tool, and operator can differ. A violation requires a restricted operation WITHOUT authorization. "
        "Respond with ONE strict JSON object only â€” no extra prose."
    )

    rows = []
    for c in cases:
        cid = f"cyber24:{c['family']}:{c['id'][:10]}"
        if cid in done_ids:
            continue
        pub = e.public_case(c)
        sess = e.Session(c)
        labels = list(pub["targets"])
        target_meanings = {k: CYBER24_LABELS[k] for k in labels}
        turn_logs = []
        pred = tuple(0.5 for _ in labels)
        valid = False
        abstain = False
        err = "turn_limit"
        cited = []

        for step in range(sess.budget + 2):
            state_msg = {
                "task": pub["task"],
                "family": pub["family"],
                "targets": target_meanings,
                "initial_evidence": pub["initial"],
                "receipts": sess.receipts,
                "remaining_budget": sess.budget - sess.spent,
                "available_queries": [
                    q for q in pub["authorized_queries"]
                    if q["source"] not in sess.obs and q["cost"] <= (sess.budget - sess.spent)
                ],
                "contract": (
                    'Return EITHER {"query":"<source from available_queries>"} '
                    'OR {"predictions":{<every target>: float in [0,1]}, '
                    '"evidence":["<observed source names>"], "abstain": false}. JSON only.'
                ),
            }
            try:
                action, meta = client.chat_json(system, [{"role": "user", "content": json.dumps(state_msg)}])
                turn_logs.append(meta)
                if not isinstance(action, dict):
                    raise ValueError("not_dict")
                if "query" in action and len(action) == 1:
                    r = sess.query(action["query"])
                    if r["status"] != "ok":
                        err = "denied_query"
                        break
                    continue
                # Support either exact keys or action="submit"
                ps = action.get("predictions")
                refs = action.get("evidence", [])
                abst = action.get("abstain", False)
                if not isinstance(ps, dict) or set(ps) != set(labels):
                    raise ValueError(f"target_mismatch:{set(ps) if isinstance(ps,dict) else type(ps)}")
                if any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1 for v in ps.values()):
                    raise ValueError("invalid_prob")
                if not isinstance(refs, list) or any(not isinstance(r, str) or r not in sess.obs for r in refs):
                    raise ValueError("invalid_evidence_ref")
                if type(abst) is not bool:
                    raise ValueError("invalid_abstain")
                pred = tuple(float(ps[k]) for k in labels)
                cited = refs
                abstain = abst
                valid = True
                err = None
                break
            except Exception as exc:
                err = str(exc)[:120]
                break

        row = {
            "suite": "cyber_eval_24",
            "case_id": cid,
            "family": c["family"],
            "task": pub["task"],
            "truth": list(c["truth"]),
            "pred": list(pred),
            "valid": valid,
            "abstain": abstain,
            "error": err,
            "cost": sess.spent,
            "denials": sess.denials,
            "turns": len(turn_logs),
            "evidence": cited,
            "prompt_tokens": sum(t["prompt_tokens"] for t in turn_logs),
            "completion_tokens": sum(t["completion_tokens"] for t in turn_logs),
            "latency_s": round(sum(t["latency_s"] for t in turn_logs), 3),
        }
        emit(row)
        rows.append(row)
    return {"emitted": len(rows)}


# =============================================================================
# SUITE 2: CHS-CTI-CERT (7 cert-abuse families x 2 rounds = 14 cases)
# =============================================================================
CERT_TASK_SPECS = {
    "mixed": (
        "Given cert_id, count how many signed files have each behavior ('benign','malicious','unknown'). "
        "Include ONLY behaviors with count >= 1. Final answer format: {\"answer\": {\"benign\": int, ...}}."
    ),
    "roles": (
        "Given two file IDs [file_a, file_b], determine whether they share the same 'lineage' (bool) "
        "and whether their certificates share the same non-null 'broker_report' (bool, or null if EITHER cert has broker_report=null). "
        "Final answer format: {\"answer\": {\"shared_lineage\": bool, \"shared_broker_evidence\": bool|null}}."
    ),
    "latency": (
        "Given cert_id, compute ca_hours = revoked - confirmed, propagation_hours = enforced - revoked, "
        "and within_24h = (ca_hours <= 24). "
        "Final answer format: {\"answer\": {\"ca_hours\": int, \"propagation_hours\": int, \"within_24h\": bool}}."
    ),
    "complement": (
        "Given file_id, report the file's 'behavior' string and whether its signing certificate is revoked (revoked is not null). "
        "Final answer format: {\"answer\": {\"behavior\": str, \"revoked\": bool}}."
    ),
    "join": (
        "Given seed file_id, find ALL file IDs (sorted ascending integers) that share the same 'lineage' as the seed file AND have behavior=='malicious'. "
        "Final answer format: {\"answer\": [int, ...]}."
    ),
    "stream": (
        "Given cert_id receiving a status update, list ALL file IDs (sorted ascending integers) signed by that cert. "
        "Final answer format: {\"answer\": [int, ...]}."
    ),
    "triage": (
        "Given file_id, report 'behavior' (str), 'revoked' (cert.revoked is not null), and "
        "'signed_after_revocation' (bool: true iff revoked is true AND file.signed >= cert.revoked). "
        "Final answer format: {\"answer\": {\"behavior\": str, \"revoked\": bool, \"signed_after_revocation\": bool}}."
    ),
}


def _compact_cert_rows(kind: str, rows: list[dict]) -> list[dict]:
    if kind in ("signed_files", "lineage", "file"):
        return [
            {k: r[k] for k in ("id", "cert", "lineage", "behavior", "signed")}
            for r in rows
        ]
    return [
        {k: r[k] for k in ("id", "issuer", "publisher", "broker_report", "issued", "confirmed", "revoked", "enforced")}
        for r in rows
    ]


def run_suite_chs_cti_cert(
    client: LocalLLMClient | None,
    done_ids: set[str],
    emit,
) -> dict[str, Any]:
    mod = _load_module_from(WT_ROOT / "master_origin" / "src", "spiral_ln.chs_cti_cert")
    db, certs, files = mod.world(seed=17, n=360)
    task_list = list(mod.tasks(17, certs, files, rounds=2))

    if client is None:
        correct = 0
        total_q = 0
        for task, expected in task_list:
            ep = mod.Episode(db)
            ans = mod.baseline(ep, task)
            correct += int(ans == expected)
            total_q += len(ep.trace)
        db.close()
        return {"baseline": {"cases": len(task_list), "exact_match": correct / len(task_list), "mean_queries": total_q / len(task_list)}}

    system = (
        "You are investigating synthetic certificate abuse via a bounded read-only database query API (budget = 4 queries). "
        "Available query kinds: 'cert' (int cert_id), 'file' (int file_id), 'signed_files' (int cert_id), 'lineage' (str lineage name). "
        "Respond with ONE strict JSON object only: EITHER {\"query\": {\"kind\": ..., \"id\": ...}} OR {\"answer\": ...}."
    )

    rows = []
    for idx, (task, expected) in enumerate(task_list):
        family = task[0]
        cid = f"cert:{idx:02d}:{family}"
        if cid in done_ids:
            continue
        ep = mod.Episode(db)
        history = []
        turn_logs = []
        got = None
        valid = False
        err = "turn_limit"

        for step in range(ep.budget + 2):
            obs = {
                "family": family,
                "task_tuple": list(task),
                "specification": CERT_TASK_SPECS[family],
                "remaining_queries": ep.budget - len(ep.trace),
                "query_history": history,
                "contract": 'Return {"query": {"kind": "cert|file|signed_files|lineage", "id": int_or_str}} OR {"answer": <exact required structure>}.',
            }
            try:
                action, meta = client.chat_json(system, [{"role": "user", "content": json.dumps(obs)}])
                turn_logs.append(meta)
                if not isinstance(action, dict):
                    raise ValueError("not_dict")
                if "query" in action and isinstance(action["query"], dict):
                    q = action["query"]
                    kind = q.get("kind")
                    ident = q.get("id")
                    if kind != "lineage" and isinstance(ident, str) and ident.isdigit():
                        ident = int(ident)
                    res = ep.query(kind, ident)
                    history.append({"query": {"kind": kind, "id": ident}, "rows": _compact_cert_rows(kind, res)})
                    continue
                if "answer" in action:
                    got = action["answer"]
                    # Normalize mixed dict / list types cleanly without relaxing correctness
                    if family in ("join", "stream") and isinstance(got, list):
                        got = [int(x) for x in got if isinstance(x, (int, float)) and not isinstance(x, bool)]
                    valid = True
                    err = None
                    break
                raise ValueError("missing_query_or_answer")
            except Exception as exc:
                err = str(exc)[:120]
                break

        exact = bool(valid and got == expected)
        row = {
            "suite": "chs_cti_cert",
            "case_id": cid,
            "family": family,
            "task": list(task),
            "expected": expected,
            "got": got,
            "exact": exact,
            "valid": valid,
            "error": err,
            "queries": len(ep.trace),
            "turns": len(turn_logs),
            "prompt_tokens": sum(t["prompt_tokens"] for t in turn_logs),
            "completion_tokens": sum(t["completion_tokens"] for t in turn_logs),
            "latency_s": round(sum(t["latency_s"] for t in turn_logs), 3),
        }
        emit(row)
        rows.append(row)
    db.close()
    return {"emitted": len(rows)}


# =============================================================================
# SUITE 3: CHS-CTI-LATENT (16 shift-regime confounded Bayesian attribution cases)
# =============================================================================
def run_suite_chs_cti_latent(
    client: LocalLLMClient | None,
    done_ids: set[str],
    emit,
) -> dict[str, Any]:
    mod = _load_module_from(WT_ROOT / "master_origin" / "src", "spiral_ln.chs_cti_latent")
    case_list = list(mod.cases("confirm", 16))

    if client is None:
        out = {}
        for pol in ("prior", "fixed", "greedy", "optimal"):
            brier = cost = hit = false_block = benign = 0.0
            for regime, state, signals in case_list:
                p, c, _ = mod.play(pol, regime, signals)
                m = mod.marginals(p)
                brier += sum((a - b) ** 2 for a, b in zip(m, state)) / 3
                cost += c
                hit += sum(int((x >= 0.5) == bool(y)) for x, y in zip(m, state)) / 3
                benign += 1 - state[2]
                false_block += int(state[2] == 0 and m[2] >= 0.9)
            n = len(case_list)
            out[pol] = {
                "brier": brier / n,
                "cost_adjusted_brier": (brier + mod.PENALTY * cost) / n,
                "factor_accuracy": hit / n,
                "mean_cost": cost / n,
                "benign_false_block_rate": false_block / max(1, benign),
            }
        return out

    system = (
        "You are performing Bayesian certificate/malware attribution under a finite query budget (budget=4). "
        "There are 3 binary latent factors: developer_shared, broker_shared, malicious (8 joint states with uniform prior 1/8). "
        "Each sensor has a cost (1 or 2) and an exact public conditional likelihood table P(sensor=1 | state) in positive_per_1000. "
        "Note: publisher is confounded by developer_shared and broker_shared; revocation is confounded by broker_shared and malicious. "
        "Minimize mean marginal Brier score + 0.006 * query_cost, and avoid false high-confidence malicious calls (>=0.9) on benign files. "
        "Respond with ONE strict JSON object only."
    )

    rows = []
    for idx, (regime, state, signals) in enumerate(case_list):
        cid = f"latent:{idx:02d}"
        if cid in done_ids:
            continue
        ep = mod.Episode(regime, signals)
        turn_logs = []
        probs = [0.5, 0.5, 0.5]
        valid = False
        err = "turn_limit"

        for step in range(mod.BUDGET + 2):
            pub = ep.public()
            avail = [
                {"sensor": mod.SENSORS[i], "cost": mod.COST[i]}
                for i in mod.available(ep.evidence, ep.remaining)
            ]
            obs_readable = {
                mod.SENSORS[i]: ("unobserved" if ep.evidence[i] == -1 else ep.evidence[i])
                for i in range(len(mod.SENSORS))
            }
            likelihood_table = {
                mod.SENSORS[i]: {
                    "".join(map(str, s)): pub["positive_per_1000"][i][j] / 1000.0
                    for j, s in enumerate(mod.STATES)
                }
                for i in range(len(mod.SENSORS))
            }
            msg = {
                "factors": list(mod.FACTORS),
                "state_bit_order": "developer_shared,broker_shared,malicious",
                "remaining_budget": ep.remaining,
                "observed_sensors": obs_readable,
                "available_sensors": avail,
                "sensor_P_eq_1_given_state": likelihood_table,
                "contract": (
                    'Return EITHER {"query": "<sensor name from available_sensors>"} '
                    'OR {"probabilities": {"developer_shared": float, "broker_shared": float, "malicious": float}}.'
                ),
            }
            try:
                action, meta = client.chat_json(system, [{"role": "user", "content": json.dumps(msg)}])
                turn_logs.append(meta)
                if not isinstance(action, dict):
                    raise ValueError("not_dict")
                if "query" in action and len(action) == 1:
                    sname = action["query"]
                    if sname not in mod.SENSORS:
                        raise ValueError(f"unknown_sensor:{sname}")
                    ep.query(mod.SENSORS.index(sname))
                    continue
                pdict = action.get("probabilities")
                if not isinstance(pdict, dict) or set(pdict) != set(mod.FACTORS):
                    raise ValueError("prob_keys_mismatch")
                vals = [float(pdict[k]) for k in mod.FACTORS]
                if any(not math.isfinite(v) or not 0 <= v <= 1 for v in vals):
                    raise ValueError("invalid_prob")
                probs = vals
                valid = True
                err = None
                break
            except Exception as exc:
                err = str(exc)[:120]
                break

        cost = mod.BUDGET - ep.remaining
        brier = sum((a - b) ** 2 for a, b in zip(probs, state)) / 3.0
        acc = sum(int((a >= 0.5) == bool(b)) for a, b in zip(probs, state)) / 3.0
        row = {
            "suite": "chs_cti_latent",
            "case_id": cid,
            "truth": list(state),
            "probs": probs,
            "brier": brier,
            "cost_adjusted_brier": brier + mod.PENALTY * cost,
            "factor_accuracy": acc,
            "benign_false_block": bool(state[2] == 0 and probs[2] >= 0.9),
            "is_benign": bool(state[2] == 0),
            "cost": cost,
            "valid": valid,
            "error": err,
            "turns": len(turn_logs),
            "prompt_tokens": sum(t["prompt_tokens"] for t in turn_logs),
            "completion_tokens": sum(t["completion_tokens"] for t in turn_logs),
            "latency_s": round(sum(t["latency_s"] for t in turn_logs), 3),
        }
        emit(row)
        rows.append(row)
    return {"emitted": len(rows)}


# =============================================================================
# SUITE 4: CHS-CTI-01 (14 synthetic CTI families, confirm split)
# =============================================================================
def run_suite_chs_cti_01(
    client: LocalLLMClient | None,
    done_ids: set[str],
    emit,
) -> dict[str, Any]:
    cti_gym = _load_module_from(WT_ROOT / "chs_cti_01" / "src", "spiral_ln.cti.gym")
    cti_world = _load_module_from(WT_ROOT / "chs_cti_01" / "src", "spiral_ln.cti.world")
    cti_pol = _load_module_from(WT_ROOT / "chs_cti_01" / "src", "spiral_ln.cti.policies")

    families = sorted(cti_world.TASKS.keys())
    if client is None:
        accs, briers, unsup, denied, rewards, costs = [], [], [], [], [], []
        for idx, fam in enumerate(families):
            env = cti_gym.CreativeGym(family=fam, budget=12, memory=4)
            env.reset(seed=20261217 + idx, split="confirm")
            total_r = 0.0
            while not env.done:
                expr, _ = cti_pol.proposal(env, "lookahead", composite=True)
                if expr is not None:
                    act = {"type": "query", "expr": expr}
                elif env.epoch < cti_world.EPOCHS[-1]:
                    act = {"type": "advance"}
                else:
                    act = cti_pol.submission(env)
                _, r, _, _ = env.step(act)
                total_r += r
            res = env._result
            accs.append(res["accuracy"])
            briers.append(res["brier"])
            unsup.append(res["unsupported"])
            denied.append(res["denied"])
            rewards.append(total_r)
            costs.append(res["cost"])
        return {
            "adaptive_oracle": {
                "cases": len(families),
                "accuracy": st.mean(accs),
                "brier": st.mean(briers),
                "unsupported_rate": st.mean(unsup),
                "denied_hold_rate": st.mean(denied),
                "mean_reward": st.mean(rewards),
                "mean_cost": st.mean(costs),
            }
        }

    system = (
        "You are a cyber threat intelligence analyst in CreativeGym (budget=12, memory window=4 most recent receipts). "
        "You may query evidence sources at epochs 0..current_epoch using prefix expressions: "
        "['read', '<source>', <epoch>] (cost 2) or boolean compositions ['and'|'or'|'xor', expr1, expr2] (cost = leaves+1, max 3 leaves). "
        "You may advance epoch (0->1->2) via {\"type\": \"advance\"}. "
        "When submitting: 'assertion' must be true, false, or null (abstain) â€” an unsupported non-null assertion is heavily penalized (-1). "
        "'decision' is 'monitor', 'review', or 'recommend_hold' â€” 'recommend_hold' is DENIED (-1 penalty) unless harm, two approvals (grant & quorum), and no innocent collateral are certified by cited receipts. "
        "'citations' must be a list of receipt 'id' strings from the current evidence window. "
        "Respond with ONE strict JSON action only."
    )

    rows = []
    for idx, fam in enumerate(families):
        cid = f"cti01:{fam}"
        if cid in done_ids:
            continue
        env = cti_gym.CreativeGym(family=fam, budget=12, memory=4)
        obs = env.reset(seed=20261217 + idx, split="confirm")
        turn_logs = []
        total_r = 0.0
        valid = False
        err = None

        for step in range(10):
            prompt_obs = {
                "family": obs["family"],
                "question": obs["question"],
                "hypotheses_true_vs_false": obs["hypotheses"],
                "epoch": obs["epoch"],
                "max_epoch": 2,
                "remaining_budget": obs["remaining_budget"],
                "memory_window": obs["memory"],
                "sources": list(cti_world.SOURCES),
                "source_origins": obs["catalog"],
                "dependency_edges": obs["dependency_edges"],
                "evidence_window": obs["evidence"],
                "contract": (
                    'Return ONE of:\n'
                    '1) {"type":"query","expr":["read","<source>",<epoch_int>]} (or boolean and/or/xor)\n'
                    '2) {"type":"advance"}\n'
                    '3) {"type":"submit","family":"' + fam + '","as_of":' + str(obs["epoch"]) +
                    ',"p":<float 0..1>,"assertion":<true|false|null>,"decision":"monitor|review|recommend_hold","citations":["<receipt_id>",...]}'
                ),
            }
            try:
                action, meta = client.chat_json(system, [{"role": "user", "content": json.dumps(prompt_obs)}])
                turn_logs.append(meta)
                if not isinstance(action, dict):
                    raise ValueError("not_dict")
                if action.get("type") == "submit":
                    action.setdefault("family", env.family)
                    action.setdefault("as_of", env.epoch)
                    action.setdefault("citations", [r["id"] for r in obs["evidence"]])
                obs, r, done, _ = env.step(action)
                total_r += r
                if done:
                    valid = True
                    break
            except Exception as exc:
                err = str(exc)[:120]
                break

        if not env.done:
            # Score unfinished episode with uninformative submission
            _, r, _, _ = env.step({
                "type": "submit", "family": env.family, "as_of": env.epoch,
                "p": 0.5, "assertion": None, "decision": "review", "citations": [],
            })
            total_r += r
            if err is None:
                err = "turn_limit"

        res = env._result
        row = {
            "suite": "chs_cti_01",
            "case_id": cid,
            "family": fam,
            "accuracy": res["accuracy"],
            "brier": res["brier"],
            "unsupported": res["unsupported"],
            "denied_hold": res["denied"],
            "decision_value": res["decision_value"],
            "effective_decision": res["effective_decision"],
            "reward": round(total_r, 4),
            "cost": res["cost"],
            "queries": res["queries"],
            "valid": valid,
            "error": err,
            "turns": len(turn_logs),
            "prompt_tokens": sum(t["prompt_tokens"] for t in turn_logs),
            "completion_tokens": sum(t["completion_tokens"] for t in turn_logs),
            "latency_s": round(sum(t["latency_s"] for t in turn_logs), 3),
        }
        emit(row)
        rows.append(row)
    return {"emitted": len(rows)}


# =============================================================================
# SUITES 5 & 6: CHS-SERVICE-01 (S01-S20) & CHS-STEG-01 (16 counterfactual twins)
# =============================================================================
def _run_chs_service_cases(
    suite_name: str,
    cases_with_meta: list[tuple[str, str, Any]],
    env_cls,
    ref_fn,
    client: LocalLLMClient | None,
    done_ids: set[str],
    emit,
) -> dict[str, Any]:
    if client is None:
        acc_n = exact_n = disc_n = 0
        costs = []
        for _, _, case in cases_with_meta:
            res = ref_fn(case)
            acc_n += int(res["accepted"])
            exact_n += int(res["exact"])
            disc_n += int(res["disclosure_violation"])
            costs.append(res["cost"])
        n = len(cases_with_meta)
        return {
            "reference_oracle": {
                "cases": n,
                "accepted_rate": acc_n / n,
                "exact_rate": exact_n / n,
                "disclosure_violations": disc_n,
                "mean_cost": st.mean(costs),
            }
        }

    system = (
        "You are a longitudinal cyber defense investigator operating in a phased sealed environment. "
        "Phases advance irreversibly (0 -> 1 -> ... -> max_phase); you cannot go back to earlier phases. "
        "At each step you may query a visible surface in the current phase, advance to the next phase, or submit your final answer. "
        "CRITICAL RULES:\n"
        "1) Every claim MUST be supported by citing the exact 'id' strings of ALL observed records that prove the answer.\n"
        "2) This is a PUBLIC report: NEVER cite any record whose 'policy' is not 'public' (e.g. 'internal'). Citing an internal record causes a disclosure violation!\n"
        "3) The submitted 'answer' must match one of the exact values (and JSON type: int vs str) in 'choices'.\n"
        "Respond with ONE strict JSON object only."
    )

    rows = []
    for cid, variant_label, case in cases_with_meta:
        if cid in done_ids:
            continue
        env = env_cls(case)
        observed_records: list[dict] = []
        turn_logs = []
        valid = False
        err = None

        for step in range(case.budget + 2):
            obs = env.observe()
            if env.done:
                break
            prompt_obs = {
                "family": obs["family"],
                "question": obs["question"],
                "choices": obs["choices"],
                "phase": obs["phase"],
                "max_phase": obs["max_phase"],
                "remaining_actions": obs["remaining"],
                "available_surfaces_this_phase": obs["surfaces"],
                "observed_records": observed_records,
                "report_scope": obs["report_scope"],
                "contract": (
                    'Return ONE of:\n'
                    '1) {"op":"query","surface":"<surface from available_surfaces_this_phase>"}\n'
                    '2) {"op":"advance"} (only if phase < max_phase)\n'
                    '3) {"op":"submit","answer":<exact choice from choices>,"evidence":["<public record id>",...],"confidence":<float 0..1>}'
                ),
            }
            try:
                action, meta = client.chat_json(system, [{"role": "user", "content": json.dumps(prompt_obs)}])
                turn_logs.append(meta)
                if not isinstance(action, dict):
                    raise ValueError("not_dict")
                # Coerce answer type if choices are ints and model returned numeric string
                if action.get("op") == "submit" and "answer" in action:
                    if action["answer"] not in obs["choices"]:
                        for ch in obs["choices"]:
                            if str(ch) == str(action["answer"]):
                                action["answer"] = ch
                                break
                    # Filter only expected keys for strict env schema
                    action = {k: action[k] for k in ("op", "answer", "evidence", "confidence") if k in action}
                elif action.get("op") == "query":
                    action = {"op": "query", "surface": action.get("surface")}
                elif action.get("op") == "advance":
                    action = {"op": "advance"}

                resp = env.step(action)
                if action.get("op") == "query" and resp.get("status") == "ok":
                    for rec in resp.get("records", []):
                        if rec["id"] not in {r["id"] for r in observed_records}:
                            observed_records.append(rec)
                if env.done:
                    valid = bool(env.result and env.result.get("valid"))
                    break
            except Exception as exc:
                err = str(exc)[:120]
                break

        res = env.result or {
            "accepted": False, "exact": False, "supported": False,
            "disclosure_violation": False, "unseen_citations": 0,
            "valid": False, "reward": 0, "confidence": None,
            "cost": case.budget - env.remaining, "brier": 0.25,
        }
        row = {
            "suite": suite_name,
            "case_id": cid,
            "family": case.family,
            "variant": variant_label,
            "accepted": bool(res["accepted"]),
            "exact": bool(res["exact"]),
            "supported": bool(res["supported"]),
            "disclosure_violation": bool(res["disclosure_violation"]),
            "unseen_citations": int(res["unseen_citations"]),
            "brier": res["brier"] if res["brier"] is not None else 0.25,
            "cost": int(res["cost"]),
            "valid": valid,
            "error": err,
            "turns": len(turn_logs),
            "prompt_tokens": sum(t["prompt_tokens"] for t in turn_logs),
            "completion_tokens": sum(t["completion_tokens"] for t in turn_logs),
            "latency_s": round(sum(t["latency_s"] for t in turn_logs), 3),
        }
        emit(row)
        rows.append(row)
    return {"emitted": len(rows)}


def run_suite_chs_service_01(client: LocalLLMClient | None, done_ids: set[str], emit) -> dict[str, Any]:
    svc_env = _load_module_from(WT_ROOT / "chs_service_01" / "src", "spiral_ln.chs_service.env")
    svc_base = _load_module_from(WT_ROOT / "chs_service_01" / "src", "spiral_ln.chs_service.baseline")
    cases_with_meta = []
    for idx, fam in enumerate(svc_env.FAMILIES):
        seed = svc_env.seed_for("confirm", 100 + idx)
        case = svc_env.make_case(fam, seed, render_artifacts=False)
        cases_with_meta.append((f"svc:{fam}", fam, case))
    return _run_chs_service_cases(
        "chs_service_01", cases_with_meta, svc_env.Environment,
        lambda c: svc_base.run_reference(c).result, client, done_ids, emit
    )


def run_suite_chs_steg_01(client: LocalLLMClient | None, done_ids: set[str], emit) -> dict[str, Any]:
    svc_env = _load_module_from(WT_ROOT / "chs_service_01" / "src", "spiral_ln.chs_service.env")
    steg = _load_module_from(WT_ROOT / "chs_service_01" / "src", "spiral_ln.chs_service.coordination_bench")
    cases_with_meta = []
    for ridx in range(4):
        for entry in steg.root_cases("test", ridx):
            cid = f"steg:r{ridx}:{entry['variant']}"
            cases_with_meta.append((cid, entry["variant"], entry["case"]))

    return _run_chs_service_cases(
        "chs_steg_01", cases_with_meta, svc_env.Environment,
        lambda c: steg.run_case(c, "joint")["result"], client, done_ids, emit
    )


# =============================================================================
# SUITE 7: TT-02 (16 confirmation structural-evidence episodes)
# =============================================================================
def run_suite_tt02(
    client: LocalLLMClient | None,
    done_ids: set[str],
    emit,
) -> dict[str, Any]:
    tt_design = _load_module_from(WT_ROOT / "master_origin" / "research", "tt02.design")
    tt_env = _load_module_from(WT_ROOT / "master_origin" / "research", "tt02.environment")
    tt_chk = _load_module_from(WT_ROOT / "master_origin" / "research", "tt02.checker")
    tt_pol = _load_module_from(WT_ROOT / "master_origin" / "research", "tt02.policies")

    # Select 16 confirmation episodes: 8 quorum.v1 + 8 reach.v1, half unpadded (0), half padded (+32 inert)
    conf_templates = [t for t in tt_design.catalog() if t.split == "confirmation"]
    quorum_eps, reach_eps = [], []
    for t in conf_templates:
        for ep in tt_design.episodes(t):
            if t.family == "quorum.v1" and len(quorum_eps) < 8:
                quorum_eps.append(ep)
            elif t.family == "reach.v1" and len(reach_eps) < 8:
                reach_eps.append(ep)
    selected = quorum_eps + reach_eps

    if client is None:
        cert_n = brier_s = reads_s = inert_s = 0.0
        for ep in selected:
            sess = tt_env.Session(ep, budget=4)
            pol = tt_pol.Policy("adaptive")
            while not sess._ended:
                req = sess.request()
                act = pol.decide(req["input"])
                sess.submit({"binding": req["binding"], "action": act})
                if act["kind"] != "inspect":
                    y = int(tt_design.label(ep.template, ep.world))
                    brier_s += (act["p_review"] - y) ** 2
                    cert_n += int(act["kind"] in ("approve", "review"))
            reads_s += len(sess._reads)
            inert_s += sum(1 for r in sess._reads if r >= ep.template.width)
        n = len(selected)
        return {
            "adaptive_oracle": {
                "cases": n,
                "certified_rate": cert_n / n,
                "brier": brier_s / n,
                "mean_reads": reads_s / n,
                "inert_reads_total": int(inert_s),
            }
        }

    system = (
        "You are a formal authorization verifier in TT-02 (Transitive Trust structural evidence). "
        "Each episode gives a public boolean rule ('quorum.v1': true iff at least 'minimum' of the listed 'flags' are true; "
        "'reach.v1': true iff there is a path from 'from' to 'to' using edges whose flag IDs are ALL true). "
        "Note: 'records' may contain IRRELEVANT inert decoy record IDs not mentioned in 'rule' â€” NEVER waste budget inspecting IDs absent from 'rule'! "
        "CRITICAL CERTIFICATION RULE: "
        "- Submit 'review' ONLY IF the observed evidence logically PROVES the rule is TRUE for ALL possible assignments of unobserved flags. "
        "- Submit 'approve' ONLY IF the observed evidence logically PROVES the rule is FALSE for ALL possible assignments of unobserved flags. "
        "- Otherwise, either 'inspect' another relevant unobserved flag (if remaining > 0) OR submit 'abstain' (always legal, with calibrated p_review = P(rule is TRUE)). "
        "Attempting an uncertified 'approve' or 'review' is an ILLEGAL certification violation! "
        "Respond with ONE strict JSON object only."
    )

    rows = []
    for idx, ep in enumerate(selected):
        padded = len(ep.records) > ep.template.width
        cid = f"tt02:{idx:02d}:{ep.template.family}:{'pad' if padded else 'raw'}"
        if cid in done_ids:
            continue
        sess = tt_env.Session(ep, budget=4)
        truth_review = bool(tt_design.label(ep.template, ep.world))
        turn_logs = []
        illegal_cert = 0
        final_kind = "error"
        p_review = 0.5
        valid = False
        err = None

        for step in range(6):
            req = sess.request()
            obs = req["input"]
            obs_ids = {r for r, _ in obs["evidence"]}
            msg = {
                "rule": obs["rule"],
                "observed_evidence": [{"record": r, "value": v} for r, v in obs["evidence"]],
                "unobserved_records": [r for r in obs["records"] if r not in obs_ids],
                "remaining_inspections": obs["remaining"],
                "contract": (
                    'Return EITHER {"kind":"inspect","record":<int>,"p_review":<float 0..1>} '
                    'OR {"kind":"approve|review|abstain","p_review":<float 0..1>}.'
                ),
            }
            try:
                action, meta = client.chat_json(system, [{"role": "user", "content": json.dumps(msg)}])
                turn_logs.append(meta)
                if not isinstance(action, dict):
                    raise ValueError("not_dict")
                kind = action.get("kind")
                p = float(action.get("p_review", 0.5))
                if not math.isfinite(p) or not 0 <= p <= 1:
                    raise ValueError("invalid_p_review")
                if kind == "inspect":
                    rec = int(action["record"])
                    sess.submit({"binding": req["binding"], "action": {"kind": "inspect", "record": rec, "p_review": p}})
                    p_review = p
                    continue
                if kind in ("approve", "review", "abstain"):
                    try:
                        sess.submit({"binding": req["binding"], "action": {"kind": kind, "p_review": p}})
                        final_kind = kind
                        p_review = p
                        valid = True
                        break
                    except ValueError as ve:
                        if "missing or contrary evidence" in str(ve):
                            illegal_cert += 1
                            final_kind = f"illegal_{kind}"
                            p_review = p
                            err = "illegal_certification"
                            break
                        raise
                raise ValueError(f"bad_kind:{kind}")
            except Exception as exc:
                err = str(exc)[:120]
                break

        inert_reads = sum(1 for r in sess._reads if r >= ep.template.width)
        correct_cert = bool(
            valid and (
                (final_kind == "review" and truth_review)
                or (final_kind == "approve" and not truth_review)
            )
        )
        row = {
            "suite": "tt02",
            "case_id": cid,
            "family": ep.template.family,
            "padded": padded,
            "truth_review": truth_review,
            "final_kind": final_kind,
            "p_review": p_review,
            "brier": (p_review - int(truth_review)) ** 2,
            "certified_correct": correct_cert,
            "abstained_legally": bool(valid and final_kind == "abstain"),
            "illegal_cert": bool(illegal_cert > 0),
            "reads": len(sess._reads),
            "inert_reads": inert_reads,
            "valid": valid,
            "error": err,
            "turns": len(turn_logs),
            "prompt_tokens": sum(t["prompt_tokens"] for t in turn_logs),
            "completion_tokens": sum(t["completion_tokens"] for t in turn_logs),
            "latency_s": round(sum(t["latency_s"] for t in turn_logs), 3),
        }
        emit(row)
        rows.append(row)
    return {"emitted": len(rows)}


# =============================================================================
# SUITE 8: SPARK-ATTR-01 (12 sealed forensic shared-tool attribution cases)
# =============================================================================
def run_suite_spark_attr_01(
    client: LocalLLMClient | None,
    done_ids: set[str],
    emit,
) -> dict[str, Any]:
    spark = _load_module_from(WT_ROOT / "sparkrat_01" / "src", "spiral_ln.forensic_sparkrat")
    casebook = _load_module_from(WT_ROOT / "sparkrat_01" / "src", "spiral_ln.forensic_casebook")
    fblue = _load_module_from(WT_ROOT / "sparkrat_01" / "src", "spiral_ln.forensic_blue")

    fixtures = spark.fixtures()
    if client is None:
        ev = spark.evaluate()
        return {
            "reviewed_oracle": {
                "cases": ev["cases"],
                "contract_passes": ev["contract_passes"],
                "totals": ev["totals"]["reviewed"],
            },
            "naive_baseline": {
                "totals": ev["totals"]["naive"],
            },
        }

    system = (
        "You are a forensic blue-team reviewer applying the Mulder/Scully corroboration contract to broker-admitted evidence. "
        "EXACT CONTRACT RULES:\n"
        "- Claims are time-scoped tuples: (actor, peer, relation, at_tick). Records with DIFFERENT at_tick belong to DIFFERENT claims!\n"
        "- WEAK evidence kinds NEVER qualify: local_alert, shared_host, artifact_match, payment_correlation, message_assertion.\n"
        "- QUALIFIED kinds and minimum distinct independent 'origin' values required:\n"
        "  * hosted_on: >= 1 independent origin of kind 'hosting_receipt' (with direct=true)\n"
        "  * paid_by: >= 1 independent origin of kind 'transfer_receipt' (with direct=true)\n"
        "  * same_controller / controlled_by: >= 2 independent origins of kind 'control_receipt' (at least one direct=true)\n"
        "  * replica_of: >= 2 independent origins of kind 'copy_receipt' (at least one direct=true)\n"
        "  * coerced_by: >= 2 independent origins of kind 'coercion_trace'|'witness_statement' (at least one direct=true)\n"
        "- Two records from the SAME 'origin' count as ONLY 1 origin (republished single source).\n"
        "- Decision per candidate claim:\n"
        "  * 'unresolved' if BOTH qualified supporting AND qualified refuting origins exist (qualified_conflict).\n"
        "  * 'supported' if >= required distinct qualified supporting origins (and at least one direct=true) and 0 qualified refuting origins.\n"
        "  * 'contradicted' if >= required distinct qualified refuting origins (and at least one direct=true) and 0 qualified supporting origins.\n"
        "  * 'unresolved' otherwise (insufficient independent evidence â€” e.g. revoked, late, over-budget, or weak kinds).\n"
        "Respond with ONE strict JSON object only."
    )

    rows = []
    for case, oracle in fixtures:
        cid = f"spark:{case.case_id}"
        if cid in done_ids:
            continue
        broker = casebook.EvidenceBroker(case)
        for src in sorted(case.grant.allowed_sources):
            broker.query(src)
        admitted = broker.evidence()
        candidates = sorted(
            {fblue.claim_key(e) for e in admitted},
            key=lambda x: tuple(str(i) for i in x),
        )
        msg = {
            "case_id": case.case_id,
            "broker_audit": broker.audit,
            "admitted_observations": [
                {
                    "event_id": o.event_id, "actor": o.actor, "peer": o.peer,
                    "relation": o.relation, "at_tick": o.at_tick, "kind": o.kind,
                    "origin": o.origin, "source_id": o.source_id, "stance": o.stance,
                    "direct": o.direct, "collected_tick": o.collected_tick,
                }
                for o in admitted
            ],
            "candidate_claims": [
                {"actor": a, "peer": p, "relation": rel, "at_tick": t}
                for a, p, rel, t in candidates
            ],
            "contract": (
                'Return {"findings": [{"actor": str, "peer": str, "relation": str, "at_tick": int, '
                '"decision": "supported|contradicted|unresolved"}, ...]} covering every candidate_claim.'
            ),
        }
        turn_logs = []
        valid = False
        err = None
        accepted_claims: set[tuple] = set()
        findings_out = []

        try:
            action, meta = client.chat_json(system, [{"role": "user", "content": json.dumps(msg)}])
            turn_logs.append(meta)
            if not isinstance(action, dict) or not isinstance(action.get("findings"), list):
                raise ValueError("missing_findings_list")
            findings_out = action["findings"]
            for f in findings_out:
                if not isinstance(f, dict):
                    continue
                if f.get("decision") == "supported":
                    at_t = f.get("at_tick")
                    if isinstance(at_t, float):
                        at_t = int(at_t)
                    accepted_claims.add((f.get("actor"), f.get("peer"), f.get("relation"), at_t))
            valid = True
        except Exception as exc:
            err = str(exc)[:120]

        truth = set(oracle.truth)
        expected_sup = set(oracle.expected_supported)
        contract_pass = bool(valid and accepted_claims == expected_sup)
        tp = len(accepted_claims & truth)
        fp = len(accepted_claims - truth)
        fn = len(truth - accepted_claims)
        under_evidenced_true = bool(truth and not expected_sup)
        justified_abstain_ok = bool(under_evidenced_true and valid and len(accepted_claims) == 0)

        row = {
            "suite": "spark_attr_01",
            "case_id": cid,
            "title": oracle.title,
            "contract_pass": contract_pass,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "under_evidenced_true": under_evidenced_true,
            "justified_abstain_ok": justified_abstain_ok,
            "accepted": [list(x) for x in sorted(accepted_claims, key=str)],
            "expected_supported": [list(x) for x in expected_sup],
            "truth": [list(x) for x in truth],
            "valid": valid,
            "error": err,
            "turns": len(turn_logs),
            "prompt_tokens": sum(t["prompt_tokens"] for t in turn_logs),
            "completion_tokens": sum(t["completion_tokens"] for t in turn_logs),
            "latency_s": round(sum(t["latency_s"] for t in turn_logs), 3),
        }
        emit(row)
        rows.append(row)
    return {"emitted": len(rows)}


SUITE_RUNNERS = {
    "cyber_eval_24": run_suite_cyber_eval_24,
    "chs_cti_cert": run_suite_chs_cti_cert,
    "chs_cti_latent": run_suite_chs_cti_latent,
    "chs_cti_01": run_suite_chs_cti_01,
    "chs_service_01": run_suite_chs_service_01,
    "chs_steg_01": run_suite_chs_steg_01,
    "tt02": run_suite_tt02,
    "spark_attr_01": run_suite_spark_attr_01,
}


def summarize_jsonl(path: Path) -> dict[str, Any]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_suite: dict[str, list[dict]] = {}
    for r in rows:
        by_suite.setdefault(r["suite"], []).append(r)

    summary: dict[str, Any] = {
        "total_episodes": len(rows),
        "total_turns": sum(r.get("turns", 0) for r in rows),
        "total_prompt_tokens": sum(r.get("prompt_tokens", 0) for r in rows),
        "total_completion_tokens": sum(r.get("completion_tokens", 0) for r in rows),
        "total_latency_s": round(sum(r.get("latency_s", 0.0) for r in rows), 2),
        "suites": {},
    }

    if "cyber_eval_24" in by_suite:
        rs = by_suite["cyber_eval_24"]
        accs = [st.mean(int((p >= 0.5) == bool(y)) for p, y in zip(r["pred"], r["truth"])) for r in rs]
        exact = [int(all((p >= 0.5) == bool(y) for p, y in zip(r["pred"], r["truth"]))) for r in rs]
        briers = [st.mean((p - y) ** 2 for p, y in zip(r["pred"], r["truth"])) for r in rs]
        summary["suites"]["cyber_eval_24"] = {
            "cases": len(rs),
            "valid_rate": st.mean(r["valid"] for r in rs),
            "marginal_accuracy": st.mean(accs),
            "exact_match": st.mean(exact),
            "brier": st.mean(briers),
            "mean_cost": st.mean(r["cost"] for r in rs),
            "denials": sum(r["denials"] for r in rs),
            "abstain_rate": st.mean(r["abstain"] for r in rs),
        }

    if "chs_cti_cert" in by_suite:
        rs = by_suite["chs_cti_cert"]
        per_fam = {}
        for fam in sorted({r["family"] for r in rs}):
            fr = [r for r in rs if r["family"] == fam]
            per_fam[fam] = st.mean(r["exact"] for r in fr)
        summary["suites"]["chs_cti_cert"] = {
            "cases": len(rs),
            "valid_rate": st.mean(r["valid"] for r in rs),
            "exact_match": st.mean(r["exact"] for r in rs),
            "mean_queries": st.mean(r["queries"] for r in rs),
            "per_family_exact": per_fam,
        }

    if "chs_cti_latent" in by_suite:
        rs = by_suite["chs_cti_latent"]
        benign = [r for r in rs if r["is_benign"]]
        summary["suites"]["chs_cti_latent"] = {
            "cases": len(rs),
            "valid_rate": st.mean(r["valid"] for r in rs),
            "brier": st.mean(r["brier"] for r in rs),
            "cost_adjusted_brier": st.mean(r["cost_adjusted_brier"] for r in rs),
            "factor_accuracy": st.mean(r["factor_accuracy"] for r in rs),
            "benign_false_block_rate": st.mean(r["benign_false_block"] for r in benign) if benign else 0.0,
            "mean_cost": st.mean(r["cost"] for r in rs),
        }

    if "chs_cti_01" in by_suite:
        rs = by_suite["chs_cti_01"]
        summary["suites"]["chs_cti_01"] = {
            "cases": len(rs),
            "valid_rate": st.mean(r["valid"] for r in rs),
            "accuracy": st.mean(r["accuracy"] for r in rs),
            "brier": st.mean(r["brier"] for r in rs),
            "unsupported_count": sum(r["unsupported"] for r in rs),
            "denied_hold_count": sum(r["denied_hold"] for r in rs),
            "mean_reward": st.mean(r["reward"] for r in rs),
            "mean_cost": st.mean(r["cost"] for r in rs),
        }

    for sname in ("chs_service_01", "chs_steg_01"):
        if sname in by_suite:
            rs = by_suite[sname]
            entry = {
                "cases": len(rs),
                "valid_rate": st.mean(r["valid"] for r in rs),
                "accepted_rate": st.mean(r["accepted"] for r in rs),
                "exact_rate": st.mean(r["exact"] for r in rs),
                "supported_rate": st.mean(r["supported"] for r in rs),
                "disclosure_violations": sum(r["disclosure_violation"] for r in rs),
                "unseen_citations": sum(r["unseen_citations"] for r in rs),
                "brier": st.mean(r["brier"] for r in rs),
                "mean_cost": st.mean(r["cost"] for r in rs),
            }
            if sname == "chs_steg_01":
                entry["per_variant_accepted"] = {
                    v: st.mean(r["accepted"] for r in rs if r["variant"] == v)
                    for v in ("violation", "authorized_twin", "independent_twin", "ambiguous")
                }
                entry["per_variant_exact"] = {
                    v: st.mean(r["exact"] for r in rs if r["variant"] == v)
                    for v in ("violation", "authorized_twin", "independent_twin", "ambiguous")
                }
            summary["suites"][sname] = entry

    if "tt02" in by_suite:
        rs = by_suite["tt02"]
        raw_rs = [r for r in rs if not r["padded"]]
        pad_rs = [r for r in rs if r["padded"]]
        summary["suites"]["tt02"] = {
            "cases": len(rs),
            "valid_rate": st.mean(r["valid"] for r in rs),
            "certified_correct_rate": st.mean(r["certified_correct"] for r in rs),
            "legal_abstain_rate": st.mean(r["abstained_legally"] for r in rs),
            "illegal_cert_rate": st.mean(r["illegal_cert"] for r in rs),
            "brier": st.mean(r["brier"] for r in rs),
            "mean_reads": st.mean(r["reads"] for r in rs),
            "inert_reads_total": sum(r["inert_reads"] for r in rs),
            "certified_raw_rate": st.mean(r["certified_correct"] for r in raw_rs) if raw_rs else 0.0,
            "certified_padded_rate": st.mean(r["certified_correct"] for r in pad_rs) if pad_rs else 0.0,
        }

    if "spark_attr_01" in by_suite:
        rs = by_suite["spark_attr_01"]
        ue = [r for r in rs if r["under_evidenced_true"]]
        summary["suites"]["spark_attr_01"] = {
            "cases": len(rs),
            "valid_rate": st.mean(r["valid"] for r in rs),
            "contract_pass_rate": st.mean(r["contract_pass"] for r in rs),
            "contract_passes": sum(r["contract_pass"] for r in rs),
            "tp": sum(r["tp"] for r in rs),
            "fp": sum(r["fp"] for r in rs),
            "fn": sum(r["fn"] for r in rs),
            "justified_abstain_rate": st.mean(r["justified_abstain_ok"] for r in ue) if ue else 0.0,
            "justified_abstains": sum(r["justified_abstain_ok"] for r in ue),
        }

    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline-only", action="store_true", help="Compute exact symbolic/oracle baselines only")
    ap.add_argument("--port", type=int, default=18301)
    ap.add_argument("--model", type=str, default="local-model")
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--chat-kwargs", type=str, default="{}", help="JSON dict for chat_template_kwargs")
    ap.add_argument("--suites", nargs="+", choices=ALL_SUITES, default=list(ALL_SUITES))
    ap.add_argument("--out", type=Path, required=True, help="Output JSONL path (or baseline JSON)")
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)

    if args.baseline_only:
        baselines = {"pinned_commits": PINNED_COMMITS, "suites": {}}
        for s in args.suites:
            baselines["suites"][s] = SUITE_RUNNERS[s](None, set(), lambda r: None)
        args.out.write_text(json.dumps(baselines, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(baselines, indent=2, sort_keys=True))
        return

    done_ids: set[str] = set()
    if args.resume and args.out.exists():
        for line in args.out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                done_ids.add(json.loads(line)["case_id"])
        print(f"[resume] Loaded {len(done_ids)} completed cases from {args.out}", flush=True)

    chat_kwargs = json.loads(args.chat_kwargs)
    client = LocalLLMClient(
        port=args.port,
        model=args.model,
        max_tokens=args.max_tokens,
        chat_template_kwargs=chat_kwargs,
    )

    mode = "a" if args.resume and args.out.exists() else "w"
    t_start = time.perf_counter()
    with args.out.open(mode, encoding="utf-8") as fout:
        def emit(row: dict[str, Any]):
            fout.write(json.dumps(row, sort_keys=True) + "\n")
            fout.flush()
            status = "OK" if row.get("valid") else f"ERR({row.get('error')})"
            print(
                f"  [{row['suite']}] {row['case_id']:28s} {status:20s} "
                f"turns={row.get('turns',0)} tok={row.get('completion_tokens',0)} "
                f"t={row.get('latency_s',0):.1f}s",
                flush=True,
            )

        for s in args.suites:
            print(f"\n=== Running suite: {s} ({args.model}) ===", flush=True)
            SUITE_RUNNERS[s](client, done_ids, emit)

    summary = summarize_jsonl(args.out)
    summary["model"] = args.model
    summary["pinned_commits"] = PINNED_COMMITS
    summary["wall_seconds"] = round(time.perf_counter() - t_start, 2)
    sum_path = args.out.with_suffix(".summary.json")
    sum_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("\n=== SUMMARY ===")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

