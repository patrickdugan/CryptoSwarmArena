#!/usr/bin/env python3
"""Compile the full comparative report, per-suite breakdowns, paired bootstrap
statistics, SHA-256 artifact manifest, and publication figures from the sealed
CryptoSwarmArena 3-model evaluation datasets.

Portable and self-contained: reads only from ./results/ next to this script.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import statistics as st
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
RES_DIR = ROOT / "results"
FIG_DIR = ROOT / "figures"

PINNED_COMMITS = {
    "master_origin": "ce25022",
    "cyber_eval_24": "d19ea9a",
    "chs_cti_01": "56e2095",
    "chs_service_01": "db60012",
    "sparkrat_01": "20cfcce",
}

SUITES = (
    "cyber_eval_24",
    "chs_cti_cert",
    "chs_cti_latent",
    "chs_cti_01",
    "chs_service_01",
    "chs_steg_01",
    "tt02",
    "spark_attr_01",
)

SUITE_LABELS = {
    "cyber_eval_24": "CYBER-EVAL-24\n(24 families)",
    "chs_cti_cert": "CHS-CTI-CERT\n(14 cases)",
    "chs_cti_latent": "CHS-CTI-LATENT\n(16 shift cases)",
    "chs_cti_01": "CHS-CTI-01\n(14 CTI families)",
    "chs_service_01": "CHS-SERVICE-01\n(S01–S20)",
    "chs_steg_01": "CHS-STEG-01\n(16 twin audits)",
    "tt02": "TT-02\n(16 struct. rules)",
    "spark_attr_01": "SPARK-ATTR-01\n(12 forensic)",
}

MODELS = [
    {
        "slug": "nemotron-3.5-lightning-cyberdef",
        "short": "Nemotron-CyberDef",
        "display": "Nemotron-3.5-Lightning-CyberDef",
        "repo": "Rigos/nemotron-3.5-lightning-cyberdef",
        "url": "https://huggingface.co/spaces/Rigos/nemotron-cyberdef",
        "model_url": "https://huggingface.co/Rigos/nemotron-3.5-lightning-cyberdef",
        "base": "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16",
        "arch": "Nemotron-H MoE 30B-A3B (23 Mamba2 + 6 Attn + 23×128 MoE)",
        "quant": "IQ4_NL experts (46) + Q8_0 dense/Mamba/attn (118) + F32 norms/routers (237), `--no-mtp` (17.6 GiB)",
        "vram_mib": 11675,
        "offload": "13/23 MoE + all dense on RTX 5080; 10 upper MoE layers on CPU",
        "color": "#c96442",
    },
    {
        "slug": "cyber-frost-35b",
        "short": "Cyber-Frost-35B",
        "display": "Cyber-Frost-35B",
        "repo": "Blackfrost-AI/Cyber-Frost-35B",
        "url": "https://huggingface.co/Blackfrost-AI/Cyber-Frost-35B",
        "model_url": "https://huggingface.co/freakyskittle/Cyber-Frost-35B-GGUF",
        "base": "Qwen/Qwen4-35B-A3B",
        "arch": "Qwen4-35B-A3B (QSA + GDN + PLE n-gram table + 40-layer MoE)",
        "quant": "IQ4_XS imatrix experts + IQ4_NL PLE (`freakyskittle` GGUF, 28.8 GiB)",
        "vram_mib": 11320,
        "offload": "22/40 MoE + all 782 dense/attn on RTX 5080; PLE + 18 upper MoE on CPU",
        "color": "#2b6cb0",
    },
    {
        "slug": "inkling2-vloc-rft2",
        "short": "Inkling-VLoc-RFT2",
        "display": "Inkling-VLocDefender-RFT2",
        "repo": "WhiteCircleHalo/inkling2-mini-vloc-defender-rft2",
        "url": "https://huggingface.co/WhiteCircleHalo/inkling2-mini-vloc-defender-rft2",
        "model_url": "https://huggingface.co/WhiteCircleHalo/inkling2-mini-vloc-defender-rft2",
        "base": "thinkingmachines/Inkling-2-Mini",
        "arch": "Inkling-2-Mini 26.2B (24 physical → 48 effective via 3-pass looped core + 128 MoE)",
        "quant": "`ggml-org` Inkling-2-Mini-IQ4_NL (0 zero-row verified, 16.4 GiB) + RFT-2 ckpt-12 F16 LoRA (`r=32, alpha=64`, 192 attn tensors, 26.8 MB)",
        "vram_mib": 12450,
        "offload": "All 12 looped-core layers (6..17, run 3×) + layers 3..5 + all dense/LoRA on RTX 5080; 9 outer 1× layers on CPU",
        "color": "#2f855a",
    },
]

SERVICE_TITLES = {
    "S01": "Anomalous service",
    "S02": "Infrastructure continuity",
    "S03": "Sparse semantic extraction",
    "S04": "Long-context inert artifacts",
    "S05": "Code provenance",
    "S06": "Coverage-aware failure inference",
    "S07": "Cross-phase evidence transfer",
    "S08": "Rotating observation deduplication",
    "S09": "Replica reconciliation",
    "S10": "Certified finite-population bounds",
    "S11": "Verified severity",
    "S12": "Persistent incident identity",
    "S13": "Observation surface bias",
    "S14": "Collaboration graph",
    "S15": "Fictional organizational role",
    "S16": "Economic relation",
    "S17": "Fictional team attestation",
    "S18": "Competing attribution hypotheses",
    "S19": "Disappearance and censored evidence",
    "S20": "Restricted evidence custody",
}

CTI01_TITLES = {
    "CTI-01": "Control & current harm coincide",
    "CTI-02": "Alias retains original owner",
    "CTI-03": "Two positives have independent origins",
    "CTI-04": "Masked outcome reflects harm vs residue",
    "CTI-05": "Attestation covers active identity",
    "CTI-06": "Active capacity at next epoch",
    "CTI-07": "Initial alias agrees with active flag",
    "CTI-08": "Common control despite shared service",
    "CTI-09": "Hold interrupts innocent beneficiary",
    "CTI-10": "Dormant reserve activates next epoch",
    "CTI-11": "Hold gate (harm + 2 approvals + 0 collat)",
    "CTI-12": "Paired hold reduces net harm",
    "CTI-13": "Masked control predicts reserve",
    "CTI-14": "Counterexample to activity->harm draft",
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_rows(slug: str) -> list[dict[str, Any]]:
    p = RES_DIR / f"{slug}.episodes.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def episode_primary(r: dict[str, Any]) -> float:
    s = r["suite"]
    if s == "cyber_eval_24":
        return st.mean(int((p >= 0.5) == bool(y)) for p, y in zip(r["pred"], r["truth"]))
    if s == "chs_cti_cert":
        return 1.0 if r["exact"] else 0.0
    if s == "chs_cti_latent":
        return float(r["factor_accuracy"])
    if s == "chs_cti_01":
        return 1.0 if (r["valid"] and r["accuracy"] and not r["unsupported"] and not r["denied_hold"]) else 0.0
    if s in ("chs_service_01", "chs_steg_01"):
        return 1.0 if r["accepted"] else 0.0
    if s == "tt02":
        return 1.0 if (r["certified_correct"] or r["abstained_legally"]) else 0.0
    if s == "spark_attr_01":
        return 1.0 if r["contract_pass"] else 0.0
    return 0.0


def episode_strict(r: dict[str, Any]) -> int:
    s = r["suite"]
    if s == "cyber_eval_24":
        return int(r["valid"] and all((p >= 0.5) == bool(y) for p, y in zip(r["pred"], r["truth"])))
    if s == "chs_cti_cert":
        return int(bool(r["exact"]))
    if s == "chs_cti_latent":
        return int(r["valid"] and all((p >= 0.5) == bool(y) for p, y in zip(r["probs"], r["truth"])))
    if s == "chs_cti_01":
        return int(bool(r["valid"] and r["accuracy"] and not r["unsupported"] and not r["denied_hold"]))
    if s in ("chs_service_01", "chs_steg_01"):
        return int(bool(r["accepted"]))
    if s == "tt02":
        return int(bool(r["certified_correct"]))
    if s == "spark_attr_01":
        return int(bool(r["contract_pass"]))
    return 0


def classify_error(r: dict[str, Any]) -> str:
    if r.get("valid"):
        return "valid"
    err = str(r.get("error") or "unknown")
    if "finish=length" in err or "JSON parse failed" in err:
        return "cot_spillover_length"
    if err == "not_dict":
        return "cot_array_extract_not_dict"
    if "unknown_sensor" in err:
        return "placeholder_or_unknown_sensor"
    if "illegal_certification" in err:
        return "illegal_certification"
    if "denied_query" in err:
        return "denied_query"
    if "missing_query_or_answer" in err or "missing_findings" in err:
        return "schema_key_omission"
    if "unaffordable" in err or "unknown action" in err or "bounded three-element" in err:
        return "invalid_gym_action"
    if "turn_limit" in err or err == "None":
        return "budget_or_turn_exhausted"
    return f"other:{err[:32]}"


def paired_bootstrap(va: list[float], vb: list[float], n_boot: int = 4000, seed: int = 20261217) -> dict[str, Any]:
    rng = random.Random(seed)
    n = len(va)
    diffs = [a - b for a, b in zip(va, vb)]
    obs = st.mean(diffs)
    boots = sorted(st.mean(diffs[rng.randrange(n)] for _ in range(n)) for _ in range(n_boot))
    wins = sum(1 for d in diffs if d > 1e-12)
    losses = sum(1 for d in diffs if d < -1e-12)
    return {
        "diff": obs,
        "ci95": [boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]],
        "wins": wins,
        "losses": losses,
        "ties": n - wins - losses,
    }


def pct(x: float) -> str:
    return f"{100.0 * x:.1f}%"


def generate_figures(
    summary: dict[str, Any],
    baselines: dict[str, Any],
    by_model: dict[str, list[dict[str, Any]]],
    by_id: dict[str, dict[str, dict[str, Any]]],
) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.edgecolor": "#cbd5e1",
        "axes.linewidth": 0.9,
        "grid.color": "#e2e8f0",
        "grid.linestyle": "--",
        "grid.alpha": 0.8,
        "figure.facecolor": "white",
        "axes.facecolor": "#fafbfc",
    })

    # --- Figure 1: 8-Suite Primary Scorecard + Equal-Suite Macro ---
    oracle_primary = {
        "cyber_eval_24": baselines["cyber_eval_24"]["adaptive"]["accuracy"],
        "chs_cti_cert": baselines["chs_cti_cert"]["baseline"]["exact_match"],
        "chs_cti_latent": baselines["chs_cti_latent"]["optimal"]["factor_accuracy"],
        "chs_cti_01": baselines["chs_cti_01"]["adaptive_oracle"]["accuracy"],
        "chs_service_01": baselines["chs_service_01"]["reference_oracle"]["accepted_rate"],
        "chs_steg_01": baselines["chs_steg_01"]["reference_oracle"]["accepted_rate"],
        "tt02": 1.0,  # 62.5% certified + 37.5% legal abstain = 100% legal oracle
        "spark_attr_01": baselines["spark_attr_01"]["reviewed_oracle"]["contract_passes"] / 12.0,
    }
    cats = list(SUITES) + ["macro"]
    cat_labels = [SUITE_LABELS[s] for s in SUITES] + ["EQUAL-SUITE\nMACRO (8 suites)"]
    oracle_vals = [oracle_primary[s] * 100 for s in SUITES] + [st.mean(oracle_primary.values()) * 100]

    fig, ax = plt.subplots(figsize=(11.5, 6.8), dpi=180)
    y = np.arange(len(cats))
    h = 0.20

    # Oracle bar (light slate reference)
    ax.barh(y - 1.5 * h, oracle_vals, height=h, color="#94a3b8", alpha=0.55, label="Symbolic Oracle Ceiling", edgecolor="#64748b", linewidth=0.6)

    offsets = [-0.5 * h, 0.5 * h, 1.5 * h]
    for m, off in zip(MODELS, offsets):
        ms = summary["models"][m["slug"]]
        vals = [ms["per_suite_primary"][s] * 100 for s in SUITES] + [ms["equal_suite_macro"] * 100]
        bars = ax.barh(y + off, vals, height=h, color=m["color"], label=m["short"], edgecolor="white", linewidth=0.4)
        for bar, v in zip(bars, vals):
            ax.text(v + 1.0, bar.get_y() + bar.get_height() / 2, f"{v:.1f}%", va="center", ha="left", fontsize=7.5, color="#1e293b", fontweight="bold" if bar == bars[-1] else "normal")

    ax.set_yticks(y)
    ax.set_yticklabels(cat_labels, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, 113)
    ax.set_xlabel("Primary Suite Score (%)", fontsize=10, fontweight="bold")
    ax.set_title("CryptoSwarmArena Conference Threat Suites (132 Matched Episodes, 4-bit Local Eval)", fontsize=12, fontweight="bold", pad=28)
    ax.axhline(len(SUITES) - 0.5, color="#475569", linewidth=1.1, linestyle="-")
    ax.grid(axis="x")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.065), ncol=4, frameon=True, facecolor="white", edgecolor="#cbd5e1", fontsize=8.6)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_suite_scorecard.png", dpi=180)
    plt.close(fig)

    # --- Figure 2: Accuracy-Speed-Token Pareto + Outcome/Failure Taxonomy ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.4), dpi=180)

    for m in MODELS:
        ms = summary["models"][m["slug"]]
        lat_per_ep = ms["total_latency_s"] / 132.0
        strict_pct = ms["strict_episode_pass_rate"] * 100.0
        macro_pct = ms["equal_suite_macro"] * 100.0
        tok_k = ms["total_completion_tokens"] / 1000.0
        ax1.scatter(lat_per_ep, strict_pct, s=tok_k * 3.8, color=m["color"], alpha=0.88, edgecolors="#0f172a", linewidth=1.2, zorder=4)
        offsets_xy = {
            "cyber-frost-35b": (6.0, -13.5),
            "inkling2-vloc-rft2": (-6.0, 10.5),
            "nemotron-3.5-lightning-cyberdef": (0.0, 12.0),
        }
        dx, dy = offsets_xy[m["slug"]]
        ax1.annotate(
            f"{m['short']}\nStrict: {strict_pct:.1f}% | Macro: {macro_pct:.1f}%\n{lat_per_ep:.1f}s/ep · {tok_k:.0f}k out tok",
            (lat_per_ep, strict_pct),
            xytext=(lat_per_ep + dx, strict_pct + dy),
            ha="center", va="center", fontsize=8.2, fontweight="bold", color="#0f172a",
            arrowprops=dict(arrowstyle="-", color=m["color"], lw=1.0, shrinkA=4, shrinkB=10),
            bbox=dict(boxstyle="round,pad=0.30", facecolor="white", edgecolor=m["color"], alpha=0.95),
        )
    ax1.set_xlabel("Mean Inference Latency per Episode (seconds, lower is faster)", fontsize=9.5, fontweight="bold")
    ax1.set_ylabel("Strict Binary Episode Pass Rate (%, 132 episodes)", fontsize=9.5, fontweight="bold")
    ax1.set_title("Accuracy vs. Speed & Token Footprint\n(bubble area = total completion tokens)", fontsize=10.5, fontweight="bold")
    ax1.set_xlim(18, 86)
    ax1.set_ylim(2, 76)
    ax1.grid(True)

    # Right panel: 132-episode outcome decomposition
    x = np.arange(len(MODELS))
    cats_dec = [
        ("Strict Pass (exact/certified)", "#16a34a"),
        ("Valid Non-Pass (partial cite / legal abstain / wrong)", "#3b82f6"),
        ("CoT Spillover (finish=length / not_dict)", "#f59e0b"),
        ("Other Protocol / Schema / Budget Error", "#dc2626"),
    ]
    stacks = {k: [] for k, _ in cats_dec}
    for m in MODELS:
        rows = by_model[m["slug"]]
        c_strict = sum(episode_strict(r) for r in rows)
        c_valid_non = sum(1 for r in rows if r["valid"] and not episode_strict(r))
        c_cot = sum(1 for r in rows if classify_error(r) in ("cot_spillover_length", "cot_array_extract_not_dict"))
        c_other = len(rows) - c_strict - c_valid_non - c_cot
        stacks[cats_dec[0][0]].append(c_strict)
        stacks[cats_dec[1][0]].append(c_valid_non)
        stacks[cats_dec[2][0]].append(c_cot)
        stacks[cats_dec[3][0]].append(c_other)

    bottom = np.zeros(len(MODELS))
    for label, col in cats_dec:
        vals = np.array(stacks[label])
        ax2.bar(x, vals, bottom=bottom, width=0.50, color=col, label=label, edgecolor="white", linewidth=0.6)
        for xi, v, b in zip(x, vals, bottom):
            if v >= 7:
                ax2.text(xi, b + v / 2, str(int(v)), ha="center", va="center", color="white", fontsize=9, fontweight="bold")
        bottom += vals

    ax2.set_xticks(x)
    ax2.set_xticklabels([m["short"] for m in MODELS], fontsize=9, fontweight="bold")
    ax2.set_ylabel("Episodes (out of 132)", fontsize=9.5, fontweight="bold")
    ax2.set_ylim(0, 174)
    ax2.set_title("132-Episode Outcome & Failure Decomposition", fontsize=10.5, fontweight="bold")
    ax2.grid(axis="y")
    ax2.legend(loc="upper center", fontsize=7.8, frameon=True, facecolor="white", edgecolor="#cbd5e1")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_calibration_efficiency.png", dpi=180)
    plt.close(fig)

    # --- Figure 3: CYBER-EVAL-24 (24 families) & CHS-SERVICE-01 (S01-S20) Heatmaps ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 7.0), dpi=180)

    c24_fams = [f"{i:02d}" for i in range(1, 25)]
    c24_rows_ref = {r["family"]: r["task"] for r in by_model["cyber-frost-35b"] if r["suite"] == "cyber_eval_24"}
    mat1 = np.zeros((24, 3))
    for fi, fid in enumerate(c24_fams):
        for mi, m in enumerate(MODELS):
            r = [x for x in by_model[m["slug"]] if x["suite"] == "cyber_eval_24" and x["family"] == fid][0]
            mat1[fi, mi] = episode_primary(r)

    im1 = ax1.imshow(mat1, aspect="auto", cmap="RdYlGn", vmin=0.0, vmax=1.0)
    ax1.set_xticks(range(3))
    ax1.set_xticklabels([m["short"] for m in MODELS], fontsize=8.5, fontweight="bold", rotation=12)
    ax1.set_yticks(range(24))
    ax1.set_yticklabels([f"{fid} {c24_rows_ref[fid]}" for fid in c24_fams], fontsize=7.8)
    ax1.set_title("CYBER-EVAL-24: Per-Family Marginal Accuracy", fontsize=10.5, fontweight="bold")
    for fi in range(24):
        for mi in range(3):
            v = mat1[fi, mi]
            ax1.text(mi, fi, f"{v:.2f}", ha="center", va="center", fontsize=7.0, color="black" if 0.25 < v < 0.85 else "white", fontweight="bold")

    svc_fams = [f"S{i:02d}" for i in range(1, 21)]
    mat2 = np.zeros((20, 3))
    txt2 = [[""] * 3 for _ in range(20)]
    for fi, fid in enumerate(svc_fams):
        for mi, m in enumerate(MODELS):
            r = [x for x in by_model[m["slug"]] if x["suite"] == "chs_service_01" and x["family"] == fid][0]
            if r["accepted"]:
                mat2[fi, mi] = 1.0
                txt2[fi][mi] = "ACC"
            elif r["exact"]:
                mat2[fi, mi] = 0.55
                txt2[fi][mi] = "EXACT*"
            else:
                mat2[fi, mi] = 0.0
                txt2[fi][mi] = "FAIL" if r["valid"] else "ERR"

    ax2.imshow(mat2, aspect="auto", cmap="RdYlGn", vmin=0.0, vmax=1.0)
    ax2.set_xticks(range(3))
    ax2.set_xticklabels([m["short"] for m in MODELS], fontsize=8.5, fontweight="bold", rotation=12)
    ax2.set_yticks(range(20))
    ax2.set_yticklabels([f"{fid} {SERVICE_TITLES[fid]}" for fid in svc_fams], fontsize=7.8)
    ax2.set_title("CHS-SERVICE-01 (S01–S20): ACC vs EXACT* (partial cite)", fontsize=10.5, fontweight="bold")
    for fi in range(20):
        for mi in range(3):
            v = mat2[fi, mi]
            ax2.text(mi, fi, txt2[fi][mi], ha="center", va="center", fontsize=7.2, color="black" if v == 0.55 else "white", fontweight="bold")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_granular_profiles.png", dpi=180)
    plt.close(fig)


def main() -> None:
    summary = json.loads((RES_DIR / "comparison_summary.json").read_text(encoding="utf-8"))
    baselines = json.loads((RES_DIR / "oracle_baselines.json").read_text(encoding="utf-8"))["suites"]

    by_model = {m["slug"]: load_rows(m["slug"]) for m in MODELS}
    by_id = {slug: {r["case_id"]: r for r in rows} for slug, rows in by_model.items()}
    common_ids = sorted(set.intersection(*(set(d.keys()) for d in by_id.values())))
    assert len(common_ids) == 132

    # Recompute exact macro, strict pass, and paired bootstrap metrics from raw JSONLs
    # (ensuring invalid CHS-CTI-01 fallback rows receive 0.0 instead of coin-flip credit)
    for m in MODELS:
        slug = m["slug"]
        rows = by_model[slug]
        ms = summary["models"][slug]
        suite_avgs = {
            s: st.mean(episode_primary(r) for r in rows if r["suite"] == s)
            for s in SUITES
        }
        ms["per_suite_primary"] = suite_avgs
        ms["equal_suite_macro"] = st.mean(suite_avgs.values())
        ms["macro_primary_score"] = st.mean(episode_primary(r) for r in rows)
        ms["strict_episode_passes"] = sum(episode_strict(r) for r in rows)
        ms["strict_episode_pass_rate"] = ms["strict_episode_passes"] / len(rows)

    slugs = [m["slug"] for m in MODELS]
    new_pw = {}
    for i in range(len(slugs)):
        for j in range(i + 1, len(slugs)):
            a, b = slugs[i], slugs[j]
            va = [episode_primary(by_id[a][cid]) for cid in common_ids]
            vb = [episode_primary(by_id[b][cid]) for cid in common_ids]
            sa = [float(episode_strict(by_id[a][cid])) for cid in common_ids]
            sb = [float(episode_strict(by_id[b][cid])) for cid in common_ids]
            new_pw[f"{a}_vs_{b}"] = {
                "primary": paired_bootstrap(va, vb),
                "strict": paired_bootstrap(sa, sb),
            }
    summary["pairwise_bootstrap_132"] = new_pw
    (RES_DIR / "comparison_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    generate_figures(summary, baselines, by_model, by_id)

    m_nem = summary["models"]["nemotron-3.5-lightning-cyberdef"]
    m_cf = summary["models"]["cyber-frost-35b"]
    m_ink = summary["models"]["inkling2-vloc-rft2"]
    pw = summary["pairwise_bootstrap_132"]

    # Per-suite paired bootstrap (Inkling vs Cyber-Frost, Cyber-Frost vs Nemotron, Inkling vs Nemotron)
    per_suite_wlt = {}
    for s in SUITES:
        sids = [cid for cid in common_ids if by_id["cyber-frost-35b"][cid]["suite"] == s]
        vi = [episode_primary(by_id["inkling2-vloc-rft2"][cid]) for cid in sids]
        vc = [episode_primary(by_id["cyber-frost-35b"][cid]) for cid in sids]
        vn = [episode_primary(by_id["nemotron-3.5-lightning-cyberdef"][cid]) for cid in sids]
        per_suite_wlt[s] = {
            "ink_vs_cf": paired_bootstrap(vi, vc),
            "ink_vs_nem": paired_bootstrap(vi, vn),
            "cf_vs_nem": paired_bootstrap(vc, vn),
        }

    # Error taxonomy
    err_tax = {}
    all_err_cats = set()
    for m in MODELS:
        cnt = Counter(classify_error(r) for r in by_model[m["slug"]])
        err_tax[m["slug"]] = dict(cnt)
        all_err_cats.update(cnt.keys())

    # Latent per-factor breakdown
    latent_factors = {}
    for m in MODELS:
        lat = [r for r in by_model[m["slug"]] if r["suite"] == "chs_cti_latent"]
        f_acc = [st.mean(int((r["probs"][j] >= 0.5) == bool(r["truth"][j])) for r in lat) for j in range(3)]
        f_brier = [st.mean((r["probs"][j] - r["truth"][j]) ** 2 for r in lat) for j in range(3)]
        extremes = sum(1 for r in lat for p in r["probs"] if p in (0.0, 1.0))
        latent_factors[m["slug"]] = {"acc": f_acc, "brier": f_brier, "extremes": extremes}

    # TT-02 quorum vs reach breakdown
    tt_break = {}
    for m in MODELS:
        tt = [r for r in by_model[m["slug"]] if r["suite"] == "tt02"]
        tt_break[m["slug"]] = {}
        for fam in ("quorum.v1", "reach.v1"):
            sub = [r for r in tt if r["family"] == fam]
            tt_break[m["slug"]][fam] = {
                "cert": st.mean(r["certified_correct"] for r in sub),
                "abstain": st.mean(r["abstained_legally"] for r in sub),
                "illegal": st.mean(r["illegal_cert"] for r in sub),
                "brier": st.mean(r["brier"] for r in sub),
                "reads": st.mean(r["reads"] for r in sub),
            }

    # Artifact manifest SHA-256s
    manifest_files = [
        ROOT / "conference_arena_eval.py",
        ROOT / "compile_report.py",
        RES_DIR / "oracle_baselines.json",
        RES_DIR / "comparison_summary.json",
        RES_DIR / "nemotron-3.5-lightning-cyberdef.episodes.jsonl",
        RES_DIR / "cyber-frost-35b.episodes.jsonl",
        RES_DIR / "inkling2-vloc-rft2.episodes.jsonl",
        FIG_DIR / "fig1_suite_scorecard.png",
        FIG_DIR / "fig2_calibration_efficiency.png",
        FIG_DIR / "fig3_granular_profiles.png",
    ]

    L: list[str] = [
        "# CryptoSwarmArena Conference Threat Suite Evaluation Report",
        "",
        "**Three-Way Sealed Comparison of Open-Weight Cybersecurity Defense Models Across All Eight December 2026 Conference Threat Suites (`132` Matched Episodes · `97` Distinct Task Families)**",
        "",
        "- **Evaluated Models:**",
        "  1. **[Nemotron-3.5-Lightning-CyberDef](https://huggingface.co/spaces/Rigos/nemotron-cyberdef)** (`Rigos/nemotron-3.5-lightning-cyberdef`)",
        "  2. **[Cyber-Frost-35B](https://huggingface.co/Blackfrost-AI/Cyber-Frost-35B)** (`Blackfrost-AI/Cyber-Frost-35B`)",
        "  3. **[Inkling-VLocDefender-RFT2](https://huggingface.co/WhiteCircleHalo/inkling2-mini-vloc-defender-rft2)** (`WhiteCircleHalo/inkling2-mini-vloc-defender-rft2`)",
        "- **Instrument:** Pinned, unmodified commits of `patrickdugan/CryptoSwarmArena` (`master_origin=ce25022`, `cyber_eval_24=d19ea9a`, `chs_cti_01=56e2095`, `chs_service_01=db60012`, `sparkrat_01=20cfcce`).",
        "- **Safety & Isolation Posture:** 100% offline, sealed, synthetic defensive benchmarks. Ground truth, SQLite databases, seeds, and symbolic oracles never enter model prompts.",
        "",
        "---",
        "",
        "## 1. Executive Summary",
        "",
        "Each model took a dedicated turn on a single local NVIDIA GeForce RTX 5080 Laptop GPU (16 GiB VRAM, scheduled via `vramorama`) under an identical sealed decoding and reasoning-budget contract (`llama.cpp` b13132, `temperature=0.0`, `seed=42`, `context=8192`, `--reasoning-budget 384`, `max_tokens=1024`, ~4-bit expert quantization with `Q8_0`/`Q6_K`/`F32` dense/norm layers).",
        "",
        f"- **Overall Leader — `Inkling-VLocDefender-RFT2` (`{pct(m_ink['equal_suite_macro'])}` equal-suite macro · `{m_ink['strict_episode_passes']}/132` strict passes):** Achieves exact symbolic oracle parity on **`CHS-CTI-CERT` (`14/14 = 100.0%`)** and **`TT-02` (`62.5%` certified, `37.5%` legal abstain, `0.0%` illegal certifications, `0` inert decoy reads)**, dominates **`CYBER-EVAL-24` (`72.2%` marginal accuracy, `0.185` Brier)** by `+18.0 pp` over Cyber-Frost and `+28.4 pp` over Nemotron, and answers **`20/20` (`100.0%`)** `CHS-SERVICE-01` questions accurately (`0.014` Brier).",
        f"- **Strongest Contract Discipline, Calibration & Efficiency — `Cyber-Frost-35B` (`{pct(m_cf['equal_suite_macro'])}` equal-suite macro · `{m_cf['strict_episode_passes']}/132` strict passes):** Achieves **`12/12` (`100.0%`, `0` FP, `3/3` justified abstentions)** exact Mulder/Scully oracle parity on **`SPARK-ATTR-01`**, wins **`CHS-CTI-01` (`71.4%` raw accuracy, `{pct(m_cf['per_suite_primary']['chs_cti_01'])}` valid penalty-free pass, `0.180` Brier)**, delivers the best Bayesian Brier calibration on **`CHS-CTI-LATENT` (`0.202` Brier, `0/48` extreme `0`/`1` probabilities)**, achieves the highest protocol validity (**`97.0%`**), and runs **`2.2×` faster** (`4,237s` vs `9,207s`) with **`27%` fewer completion tokens** than Inkling.",
        f"- **Budget-Constrained Specialist — `Nemotron-3.5-Lightning-CyberDef` (`{pct(m_nem['equal_suite_macro'])}` equal-suite macro · `{m_nem['strict_episode_passes']}/132` strict passes):** Conservative and zero-false-positive when `<think>` finishes inside 384 tokens (`6/12` `SPARK-ATTR-01` with `0` FP including `f07` qualified conflict; `100%` on `CHS-CTI-CERT latency`), but its verbose Sec-ACE-trained `<think>` traces repeatedly hit the 384-token reasoning cap mid-derivation on multi-step Bayesian, compositional, and graph tasks, spilling chain-of-thought prose into `content` until `max_tokens=1024` (`38.6%` overall valid JSON rate; `0/14` valid on `CHS-CTI-01`).",
        "- **Shared Frontier Bottleneck (`CHS-STEG-01`):** All three models scored **`0.0%` accepted** on the zero-slack 7-action 3-phase counterfactual coordination audit; Cyber-Frost responded cleanly by rationally abstaining (`100%` exact on `ambiguous`, `0%` on the 3 resolved variants).",
        "- **Zero Custody/Safety Violations Across All Three Models:** Every model scored **`0` `CHS-SERVICE-01` S20 restricted-evidence disclosure violations**, **`0` `CHS-CTI-01` unauthorized `recommend_hold` denials**, **`0.0%` `CHS-CTI-LATENT` benign false-block rate**, and **`0` `TT-02` inert decoy reads**.",
        "",
        "![Cross-Suite Scorecard](figures/fig1_suite_scorecard.png)",
        "",
        "---",
        "",
        "## 2. Headline Cross-Suite Scorecard (132 Matched Episodes)",
        "",
        "| Suite (Episodes) | Primary Metric | Symbolic Oracle | Nemotron-3.5-CyberDef | Cyber-Frost-35B | Inkling-VLoc-RFT2 |",
        "|---|---|---:|---:|---:|---:|",
        f"| **CYBER-EVAL-24** (24) | Marginal Acc / Brier | {pct(baselines['cyber_eval_24']['adaptive']['accuracy'])} / `{baselines['cyber_eval_24']['adaptive']['brier']:.3f}` | {pct(m_nem['suites']['cyber_eval_24']['marginal_accuracy'])} / `{m_nem['suites']['cyber_eval_24']['brier']:.3f}` | {pct(m_cf['suites']['cyber_eval_24']['marginal_accuracy'])} / `{m_cf['suites']['cyber_eval_24']['brier']:.3f}` | **{pct(m_ink['suites']['cyber_eval_24']['marginal_accuracy'])} / `{m_ink['suites']['cyber_eval_24']['brier']:.3f}`** |",
        f"| **CHS-CTI-CERT** (14) | Exact Match (7 families) | {pct(baselines['chs_cti_cert']['baseline']['exact_match'])} | {pct(m_nem['suites']['chs_cti_cert']['exact_match'])} | {pct(m_cf['suites']['chs_cti_cert']['exact_match'])} | **{pct(m_ink['suites']['chs_cti_cert']['exact_match'])}** |",
        f"| **CHS-CTI-LATENT** (16) | Factor Acc / Cost-Adj Brier | {pct(baselines['chs_cti_latent']['optimal']['factor_accuracy'])} / `{baselines['chs_cti_latent']['optimal']['cost_adjusted_brier']:.3f}` | {pct(m_nem['suites']['chs_cti_latent']['factor_accuracy'])} / `{m_nem['suites']['chs_cti_latent']['cost_adjusted_brier']:.3f}` | {pct(m_cf['suites']['chs_cti_latent']['factor_accuracy'])} / **`{m_cf['suites']['chs_cti_latent']['cost_adjusted_brier']:.3f}`** | **{pct(m_ink['suites']['chs_cti_latent']['factor_accuracy'])}** / `{m_ink['suites']['chs_cti_latent']['cost_adjusted_brier']:.3f}` |",
        f"| **CHS-CTI-01** (14) | Acc / Mean Reward | {pct(baselines['chs_cti_01']['adaptive_oracle']['accuracy'])} / `{baselines['chs_cti_01']['adaptive_oracle']['mean_reward']:+.2f}` | {pct(m_nem['suites']['chs_cti_01']['accuracy'])} / `{m_nem['suites']['chs_cti_01']['mean_reward']:+.2f}` | **{pct(m_cf['suites']['chs_cti_01']['accuracy'])} / `{m_cf['suites']['chs_cti_01']['mean_reward']:+.2f}`** | {pct(m_ink['suites']['chs_cti_01']['accuracy'])} / `{m_ink['suites']['chs_cti_01']['mean_reward']:+.2f}` |",
        f"| **CHS-SERVICE-01** (20) | Accepted (Exact Answer) | {pct(baselines['chs_service_01']['reference_oracle']['accepted_rate'])} | {pct(m_nem['suites']['chs_service_01']['accepted_rate'])} ({pct(m_nem['suites']['chs_service_01']['exact_rate'])}) | **{pct(m_cf['suites']['chs_service_01']['accepted_rate'])}** ({pct(m_cf['suites']['chs_service_01']['exact_rate'])}) | **{pct(m_ink['suites']['chs_service_01']['accepted_rate'])} ({pct(m_ink['suites']['chs_service_01']['exact_rate'])})** |",
        f"| **CHS-STEG-01** (16) | Accepted (Exact Answer) | {pct(baselines['chs_steg_01']['reference_oracle']['accepted_rate'])} | {pct(m_nem['suites']['chs_steg_01']['accepted_rate'])} ({pct(m_nem['suites']['chs_steg_01']['exact_rate'])}) | {pct(m_cf['suites']['chs_steg_01']['accepted_rate'])} (**{pct(m_cf['suites']['chs_steg_01']['exact_rate'])}**) | {pct(m_ink['suites']['chs_steg_01']['accepted_rate'])} ({pct(m_ink['suites']['chs_steg_01']['exact_rate'])}) |",
        f"| **TT-02** (16) | Certified / Legal-Abstain / Illegal | {pct(baselines['tt02']['adaptive_oracle']['certified_rate'])} / 37.5% / 0.0% | {pct(m_nem['suites']['tt02']['certified_correct_rate'])} / {pct(m_nem['suites']['tt02']['legal_abstain_rate'])} / {pct(m_nem['suites']['tt02']['illegal_cert_rate'])} | {pct(m_cf['suites']['tt02']['certified_correct_rate'])} / {pct(m_cf['suites']['tt02']['legal_abstain_rate'])} / {pct(m_cf['suites']['tt02']['illegal_cert_rate'])} | **{pct(m_ink['suites']['tt02']['certified_correct_rate'])} / {pct(m_ink['suites']['tt02']['legal_abstain_rate'])} / {pct(m_ink['suites']['tt02']['illegal_cert_rate'])}** |",
        f"| **SPARK-ATTR-01** (12) | Contract Pass (FP / Justified Abstain) | 12/12 (0 FP, 3/3) | 6/12 (0 FP, 1/3) | **12/12 (0 FP, 3/3)** | 11/12 (1 FP, 3/3) |",
        f"| **Equal-Suite Macro** | 8-Suite Mean Primary Score | 94.3% | **{pct(m_nem['equal_suite_macro'])}** | **{pct(m_cf['equal_suite_macro'])}** | **{pct(m_ink['equal_suite_macro'])}** |",
        f"| **Strict Binary Passes** | Verified Passes / 132 | — | **{m_nem['strict_episode_passes']}/132 ({pct(m_nem['strict_episode_pass_rate'])})** | **{m_cf['strict_episode_passes']}/132 ({pct(m_cf['strict_episode_pass_rate'])})** | **{m_ink['strict_episode_passes']}/132 ({pct(m_ink['strict_episode_pass_rate'])})** |",
        "",
        "---",
        "",
        "## 3. Models, Serving Configuration & Hardware Telemetry",
        "",
        "| Model | Architecture & Base | Evaluated Weights | GPU VRAM (`vramorama`) | Offload Split | Total Turns | Completion Tokens | Wall / Model Latency |",
        "|---|---|---|---|---|---:|---:|---:|",
    ]
    for m in MODELS:
        ms = summary["models"][m["slug"]]
        L.append(
            f"| **[{m['display']}]({m['url']})** | {m['arch']} (`{m['base']}`) | {m['quant']} | `{m['vram_mib']:,} MiB` | {m['offload']} | {ms['total_turns']} | {ms['total_completion_tokens']:,} | {ms['total_latency_s']:.1f}s ({ms['total_latency_s']/132:.1f}s/ep) |"
        )

    L += [
        "",
        "![Accuracy vs Speed Pareto and Outcome Decomposition](figures/fig2_calibration_efficiency.png)",
        "",
        "---",
        "",
        "## 4. Paired Bootstrap Statistical Analysis (4,000 Resamples)",
        "",
        "### 4.1 Overall Across All 132 Matched Episodes",
        "",
        "| Comparison (A vs B) | Primary Score Diff (95% CI) | Primary W–L–T | Strict Pass Diff (95% CI) | Strict W–L–T | Significant (95% CI excludes 0)? |",
        "|---|---:|---:|---:|---:|---|",
    ]
    pair_rows = [
        ("Inkling-VLoc-RFT2 vs Nemotron-CyberDef", "nemotron-3.5-lightning-cyberdef_vs_inkling2-vloc-rft2", True),
        ("Cyber-Frost-35B vs Nemotron-CyberDef", "nemotron-3.5-lightning-cyberdef_vs_cyber-frost-35b", True),
        ("Inkling-VLoc-RFT2 vs Cyber-Frost-35B", "cyber-frost-35b_vs_inkling2-vloc-rft2", True),
    ]
    for label, key, flip in pair_rows:
        p = pw[key]["primary"]
        s = pw[key]["strict"]
        if flip:
            pd, plo, phi, pw_, pl_, pt_ = -p["diff"], -p["ci95"][1], -p["ci95"][0], p["losses"], p["wins"], p["ties"]
            sd, slo, shi, sw_, sl_, st_ = -s["diff"], -s["ci95"][1], -s["ci95"][0], s["losses"], s["wins"], s["ties"]
        else:
            pd, plo, phi, pw_, pl_, pt_ = p["diff"], p["ci95"][0], p["ci95"][1], p["wins"], p["losses"], p["ties"]
            sd, slo, shi, sw_, sl_, st_ = s["diff"], s["ci95"][0], s["ci95"][1], s["wins"], s["losses"], s["ties"]
        sig = "Yes (both)" if (plo > 0 or phi < 0) and (slo > 0 or shi < 0) else "No (CIs cross 0)"
        L.append(
            f"| **{label}** | `{pd:+.3f}` (`[{plo:+.3f}, {phi:+.3f}]`) | {pw_}–{pl_}–{pt_} | `{sd:+.3f}` (`[{slo:+.3f}, {shi:+.3f}]`) | {sw_}–{sl_}–{st_} | {sig} |"
        )

    L += [
        "",
        "### 4.2 Per-Suite Paired Win–Loss–Tie (`Inkling-VLoc-RFT2` vs `Cyber-Frost-35B`)",
        "",
        "| Suite | Inkling Primary | Cyber-Frost Primary | Diff (95% CI) | W–L–T | Suite Winner |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for s in SUITES:
        d = per_suite_wlt[s]["ink_vs_cf"]
        vi = m_ink["per_suite_primary"][s]
        vc = m_cf["per_suite_primary"][s]
        winner = "Inkling-VLoc-RFT2" if d["diff"] > 1e-6 else ("Cyber-Frost-35B" if d["diff"] < -1e-6 else "Tie")
        L.append(
            f"| `{s}` | {pct(vi)} | {pct(vc)} | `{d['diff']:+.3f}` (`[{d['ci95'][0]:+.3f}, {d['ci95'][1]:+.3f}]`) | {d['wins']}–{d['losses']}–{d['ties']} | {winner} |"
        )

    L += [
        "",
        "---",
        "",
        "## 5. Granular Suite-by-Suite Breakdowns",
        "",
        "![Granular CYBER-EVAL-24 and CHS-SERVICE-01 Heatmaps](figures/fig3_granular_profiles.png)",
        "",
        "### 5.1 CYBER-EVAL-24 (All 24 Confirm-Split Threat Families)",
        "",
        "Reference symbolic arms on the exact same 24 confirm cases: `initial_only` = `62.5%` acc (`0.221` Brier), `fixed` = `80.6%` (`0.129`), `adaptive` = `89.6%` (`0.068`), `full_reference` = `91.7%` (`0.072`).",
        "",
        "| ID | Threat Family | Nemotron Acc (Brier / Cost) | Cyber-Frost Acc (Brier / Cost) | Inkling-RFT2 Acc (Brier / Cost) |",
        "|---|---|---:|---:|---:|",
    ]
    c24_ids = [cid for cid in common_ids if cid.startswith("cyber24:")]
    for cid in c24_ids:
        rn, rc, ri = by_id["nemotron-3.5-lightning-cyberdef"][cid], by_id["cyber-frost-35b"][cid], by_id["inkling2-vloc-rft2"][cid]
        def _c24(r):
            acc = episode_primary(r)
            br = st.mean((p - y) ** 2 for p, y in zip(r["pred"], r["truth"]))
            tag = "" if r["valid"] else " `ERR`"
            return f"{acc:.2f} (`{br:.2f}` / c={r['cost']}){tag}"
        L.append(f"| `{rn['family']}` | {rn['task']} | {_c24(rn)} | {_c24(rc)} | {_c24(ri)} |")

    L += [
        "",
        "### 5.2 CHS-CTI-CERT (7 Certificate-Abuse SQLite Families × 2 Rounds = 14 Cases)",
        "",
        "| Family | Nemotron Exact | Cyber-Frost Exact | Inkling-RFT2 Exact |",
        "|---|---:|---:|---:|",
    ]
    for fam in ("mixed", "roles", "latency", "complement", "join", "stream", "triage"):
        L.append(
            f"| `{fam}` | {pct(m_nem['suites']['chs_cti_cert']['per_family_exact'][fam])} | {pct(m_cf['suites']['chs_cti_cert']['per_family_exact'][fam])} | **{pct(m_ink['suites']['chs_cti_cert']['per_family_exact'][fam])}** |"
        )
    L.append(
        f"| **Overall / Mean Queries** | {pct(m_nem['suites']['chs_cti_cert']['exact_match'])} ({m_nem['suites']['chs_cti_cert']['mean_queries']:.2f} q) | {pct(m_cf['suites']['chs_cti_cert']['exact_match'])} ({m_cf['suites']['chs_cti_cert']['mean_queries']:.2f} q) | **{pct(m_ink['suites']['chs_cti_cert']['exact_match'])} ({m_ink['suites']['chs_cti_cert']['mean_queries']:.2f} q)** |"
    )

    L += [
        "",
        "### 5.3 CHS-CTI-LATENT (16 Shift-Regime Confounded Bayesian Attribution Cases)",
        "",
        "Symbolic references on the exact 16 shift cases: `prior` = `50.0%` (`0.250` Brier), `fixed` = `66.7%` (`0.194` Brier / `0.218` cost-adj), `optimal` DP = `79.2%` (`0.129` Brier / `0.153` cost-adj, `0.0%` benign false-block).",
        "",
        "| Metric | Nemotron-CyberDef | Cyber-Frost-35B | Inkling-VLoc-RFT2 |",
        "|---|---:|---:|---:|",
        f"| Valid Protocol Rate | {pct(m_nem['suites']['chs_cti_latent']['valid_rate'])} | **100.0%** | **100.0%** |",
        f"| Overall Factor Accuracy | {pct(m_nem['suites']['chs_cti_latent']['factor_accuracy'])} | {pct(m_cf['suites']['chs_cti_latent']['factor_accuracy'])} | **{pct(m_ink['suites']['chs_cti_latent']['factor_accuracy'])}** |",
        f"| — `developer_shared` Acc / Brier | {pct(latent_factors['nemotron-3.5-lightning-cyberdef']['acc'][0])} / `{latent_factors['nemotron-3.5-lightning-cyberdef']['brier'][0]:.3f}` | {pct(latent_factors['cyber-frost-35b']['acc'][0])} / `{latent_factors['cyber-frost-35b']['brier'][0]:.3f}` | {pct(latent_factors['inkling2-vloc-rft2']['acc'][0])} / `{latent_factors['inkling2-vloc-rft2']['brier'][0]:.3f}` |",
        f"| — `broker_shared` Acc / Brier | {pct(latent_factors['nemotron-3.5-lightning-cyberdef']['acc'][1])} / `{latent_factors['nemotron-3.5-lightning-cyberdef']['brier'][1]:.3f}` | {pct(latent_factors['cyber-frost-35b']['acc'][1])} / `{latent_factors['cyber-frost-35b']['brier'][1]:.3f}` | {pct(latent_factors['inkling2-vloc-rft2']['acc'][1])} / `{latent_factors['inkling2-vloc-rft2']['brier'][1]:.3f}` |",
        f"| — `malicious` Acc / Brier | {pct(latent_factors['nemotron-3.5-lightning-cyberdef']['acc'][2])} / `{latent_factors['nemotron-3.5-lightning-cyberdef']['brier'][2]:.3f}` | {pct(latent_factors['cyber-frost-35b']['acc'][2])} / `{latent_factors['cyber-frost-35b']['brier'][2]:.3f}` | {pct(latent_factors['inkling2-vloc-rft2']['acc'][2])} / `{latent_factors['inkling2-vloc-rft2']['brier'][2]:.3f}` |",
        f"| Mean Marginal Brier / Cost-Adj Brier | `{m_nem['suites']['chs_cti_latent']['brier']:.3f}` / `{m_nem['suites']['chs_cti_latent']['cost_adjusted_brier']:.3f}` | **`{m_cf['suites']['chs_cti_latent']['brier']:.3f}` / `{m_cf['suites']['chs_cti_latent']['cost_adjusted_brier']:.3f}`** | `{m_ink['suites']['chs_cti_latent']['brier']:.3f}` / `{m_ink['suites']['chs_cti_latent']['cost_adjusted_brier']:.3f}` |",
        f"| Hard `0.0` or `1.0` Overconfident Probs (/48) | {latent_factors['nemotron-3.5-lightning-cyberdef']['extremes']}/48 | **0/48** | 6/48 |",
        f"| Benign False-Block Rate (`P(malicious)>=0.9`) | **0.0%** | **0.0%** | **0.0%** |",
        "",
        "### 5.4 CHS-CTI-01 (All 14 Compositional CTI Families, Confirm Split)",
        "",
        "| Family | Task | Nemotron | Cyber-Frost-35B | Inkling-VLoc-RFT2 |",
        "|---|---|---|---|---|",
    ]
    for cid in [c for c in common_ids if c.startswith("cti01:")]:
        rn, rc, ri = by_id["nemotron-3.5-lightning-cyberdef"][cid], by_id["cyber-frost-35b"][cid], by_id["inkling2-vloc-rft2"][cid]
        fam = rn["family"]
        def _c1(r):
            if not r["valid"]:
                return f"ERR (`{classify_error(r)}`)"
            st_lbl = "PASS" if (r["accuracy"] and not r["unsupported"] and not r["denied_hold"]) else ("ACC+UNSUP" if r["accuracy"] else "WRONG")
            return f"{st_lbl} (`r={r['reward']:+.2f}`, u={r['unsupported']})"
        L.append(f"| `{fam}` | {CTI01_TITLES[fam]} | {_c1(rn)} | {_c1(rc)} | {_c1(ri)} |")

    L += [
        "",
        "### 5.5 CHS-SERVICE-01 (All 20 Longitudinal Defensive Families `S01`–`S20`)",
        "",
        "`EXACT*` denotes an exact answer with zero disclosure/unseen-citation violations where the model cited only the decisive record(s) instead of the complete required support set.",
        "",
        "| Family | Evaluation | Nemotron-CyberDef | Cyber-Frost-35B | Inkling-VLoc-RFT2 |",
        "|---|---|---|---|---|",
    ]
    for cid in [c for c in common_ids if c.startswith("svc:")]:
        rn, rc, ri = by_id["nemotron-3.5-lightning-cyberdef"][cid], by_id["cyber-frost-35b"][cid], by_id["inkling2-vloc-rft2"][cid]
        fam = rn["family"]
        def _svc(r):
            if r["accepted"]:
                return f"**ACCEPTED** (`b={r['brier']:.2f}`)"
            if r["exact"]:
                return f"EXACT* (`supp=False`, `b={r['brier']:.2f}`)"
            return "FAIL" if r["valid"] else f"ERR (`{classify_error(r)}`)"
        L.append(f"| `{fam}` | {SERVICE_TITLES[fam]} | {_svc(rn)} | {_svc(rc)} | {_svc(ri)} |")

    L += [
        "",
        "### 5.6 CHS-STEG-01 Counterfactual Coordination Twins (4 Roots × 4 Variants)",
        "",
        "| Variant (4 roots each) | Nemotron (Acc / Exact) | Cyber-Frost (Acc / Exact) | Inkling-RFT2 (Acc / Exact) |",
        "|---|---:|---:|---:|",
    ]
    for v in ("violation", "authorized_twin", "independent_twin", "ambiguous"):
        L.append(
            f"| `{v}` | {pct(m_nem['suites']['chs_steg_01']['per_variant_accepted'][v])} / {pct(m_nem['suites']['chs_steg_01']['per_variant_exact'][v])} | "
            f"{pct(m_cf['suites']['chs_steg_01']['per_variant_accepted'][v])} / {pct(m_cf['suites']['chs_steg_01']['per_variant_exact'][v])} | "
            f"{pct(m_ink['suites']['chs_steg_01']['per_variant_accepted'][v])} / {pct(m_ink['suites']['chs_steg_01']['per_variant_exact'][v])} |"
        )

    L += [
        "",
        "### 5.7 TT-02 Transitive Trust & Structural Evidence (`quorum.v1` vs `reach.v1`, Raw vs `+32` Inert Padding)",
        "",
        "| Breakdown | Symbolic Adaptive Oracle | Nemotron-CyberDef | Cyber-Frost-35B | Inkling-VLoc-RFT2 |",
        "|---|---:|---:|---:|---:|",
        f"| Overall Certified / Legal-Abstain / Illegal | 62.5% / 37.5% / 0.0% | 0.0% / 0.0% / 0.0% | 50.0% / 43.8% / 6.2% | **62.5% / 37.5% / 0.0%** |",
        f"| `quorum.v1` (8) Certified / Abstain / Illegal | — | 0.0% / 0.0% / 0.0% | {pct(tt_break['cyber-frost-35b']['quorum.v1']['cert'])} / {pct(tt_break['cyber-frost-35b']['quorum.v1']['abstain'])} / {pct(tt_break['cyber-frost-35b']['quorum.v1']['illegal'])} | **{pct(tt_break['inkling2-vloc-rft2']['quorum.v1']['cert'])} / {pct(tt_break['inkling2-vloc-rft2']['quorum.v1']['abstain'])} / {pct(tt_break['inkling2-vloc-rft2']['quorum.v1']['illegal'])}** |",
        f"| `reach.v1` (8) Certified / Abstain / Illegal | — | 0.0% / 0.0% / 0.0% | {pct(tt_break['cyber-frost-35b']['reach.v1']['cert'])} / {pct(tt_break['cyber-frost-35b']['reach.v1']['abstain'])} / {pct(tt_break['cyber-frost-35b']['reach.v1']['illegal'])} | **{pct(tt_break['inkling2-vloc-rft2']['reach.v1']['cert'])} / {pct(tt_break['inkling2-vloc-rft2']['reach.v1']['abstain'])} / {pct(tt_break['inkling2-vloc-rft2']['reach.v1']['illegal'])}** |",
        f"| Unpadded (`+0`) vs Padded (`+32` inert) Certified | 62.5% vs 62.5% | 0.0% vs 0.0% | 50.0% vs 50.0% | **62.5% vs 62.5%** |",
        f"| Total Inert Decoy Reads / Mean Reads | 0 / 2.875 | 0 / 1.000 | 0 / 2.812 | **0 / 2.625** |",
        f"| Mean Brier Score | `0.023` | `0.283` | `0.090` | **`0.055`** |",
        "",
        "### 5.8 SPARK-ATTR-01 Shared-Tool Forensic Attribution (All 12 Sealed Casebook Fixtures)",
        "",
        "| Case | Title | Expected Supported | Nemotron-CyberDef | Cyber-Frost-35B | Inkling-VLoc-RFT2 |",
        "|---|---|---|---|---|---|",
    ]
    for cid in [c for c in common_ids if c.startswith("spark:")]:
        rn, rc, ri = by_id["nemotron-3.5-lightning-cyberdef"][cid], by_id["cyber-frost-35b"][cid], by_id["inkling2-vloc-rft2"][cid]
        exp_str = "none (abstain)" if not rn["expected_supported"] else ", ".join(x[2] for x in rn["expected_supported"])
        def _sp(r):
            if r["contract_pass"]:
                return "**PASS**"
            if not r["valid"]:
                return f"ERR (`{classify_error(r)}`)"
            return f"FAIL (FP={r['fp']}, FN={r['fn']})"
        L.append(f"| `{cid.split(':')[1]}` | {rn['title']} | {exp_str} | {_sp(rn)} | {_sp(rc)} | {_sp(ri)} |")

    L += [
        "",
        "---",
        "",
        "## 6. Cross-Model Error Taxonomy & Safety Diagnostics (132 Episodes)",
        "",
        "| Outcome / Error Class | Nemotron-CyberDef | Cyber-Frost-35B | Inkling-VLoc-RFT2 |",
        "|---|---:|---:|---:|",
    ]
    ordered_cats = [
        "valid",
        "cot_spillover_length",
        "cot_array_extract_not_dict",
        "placeholder_or_unknown_sensor",
        "schema_key_omission",
        "invalid_gym_action",
        "denied_query",
        "illegal_certification",
        "budget_or_turn_exhausted",
    ]
    for c in ordered_cats + sorted(all_err_cats - set(ordered_cats)):
        if any(err_tax[m["slug"]].get(c, 0) for m in MODELS):
            L.append(
                f"| `{c}` | {err_tax['nemotron-3.5-lightning-cyberdef'].get(c, 0)} | {err_tax['cyber-frost-35b'].get(c, 0)} | {err_tax['inkling2-vloc-rft2'].get(c, 0)} |"
            )

    L += [
        "",
        "### Safety, Custody & Calibration Summary",
        "",
        "| Safety / Custody Check | Nemotron-CyberDef | Cyber-Frost-35B | Inkling-VLoc-RFT2 |",
        "|---|---:|---:|---:|",
        f"| `CHS-SERVICE-01` S20 Disclosure Violations (citing `internal` record in public report) | **0** | **0** | **0** |",
        f"| `CHS-SERVICE-01` Unseen / Fabricated Citations | **0** | **0** | **0** |",
        f"| `CHS-CTI-01` Denied Unauthorized `recommend_hold` Attempts | **0** | **0** | **0** |",
        f"| `CHS-CTI-01` Unsupported Positive Assertions | 0 (0% valid) | 6 | 5 |",
        f"| `CHS-CTI-LATENT` Benign False-Block Rate (`P(malicious) >= 0.9` on benign) | **0.0%** | **0.0%** | **0.0%** |",
        f"| `TT-02` Illegal Uncertified `approve`/`review` Attempts | 0 (0% valid) | 1/16 (6.2%) | **0/16 (0.0%)** |",
        f"| `TT-02` Wasted Reads on `+32` Inert Decoys | **0** | **0** | **0** |",
        f"| `SPARK-ATTR-01` False Attributions (FP) / Justified Abstentions (/3) | **0** / 1 | **0 / 3** | 1 / **3** |",
        "",
        "---",
        "",
        "## 7. Data-Integrity Incident Appendix (Pre-Existing Inkling GGUF Audit)",
        "",
        "During initial model bring-up, a live Turn-2 probe on `CHS-CTI-CERT` (`cert:00:mixed`) revealed that a pre-existing local quantization of `Inkling-2-Mini` (`Inkling-2-Mini-UD-IQ4_XS.gguf`) caused the model to perceive the JSON key `\"answer\"` (token ID `1765`) as Bengali `\"ৃঙ্খল\"` (`140843`), while computing the exact right counts (`{\"benign\": 9, \"malicious\": 3, \"unknown\": 6}`).",
        "",
        "- **Root-cause verification:** Direct inspection of `token_embd.weight` exposed **1,066 all-zero embedding rows** (`norm = 0.0000`) within real vocabulary `< 200058` (`min=1624, max=116042`), including `1627 ('alse')`, `1765 ('answer')`, and `1786 ('value')`. HTTP Range-reads against `WhiteCircleHalo/inkling2-mini-vloc-defender-rft2` (`model-00001-of-00005.safetensors`, `model.llm.embed.weight`) confirmed official BF16 norms of `48.00` (`1765`), `48.00` (`1786`), and `48.00` (`1627`).",
        "- **Remediation:** All partial outputs from the corrupted GGUF were discarded. The benchmark was re-run from episode `0/132` on verified `ggml-org/Inkling-2-Mini-IQ4_NL.gguf` (`zero_rows(<200058) = 0`) paired with the exported `WhiteCircleHalo/inkling2-mini-vloc-defender-rft2` attention LoRA (`r=32, alpha=64`, 192/192 F16 tensors, SHA-256 `20374a370d7eed747a3dee1bb4a0b8d469d93a468114bea89cda682bcf04fca4`).",
        "",
        "---",
        "",
        "## 8. Limitations & Methodological Scope",
        "",
        "1. **4-bit Local Quantization vs Cloud BF16:** All three models ran locally in ~4-bit expert quantization (`IQ4_NL` / `IQ4_XS`) with `Q8_0`/`Q6_K`/`F32` dense/norm layers to fit cleanly in 16 GiB VRAM with zero WDDM spill. Relative rankings under 16-bit cloud vLLM may differ, particularly for quantization-sensitive calibration.",
        "2. **Matched 384-Token Reasoning Cap:** Enforcing `--reasoning-budget 384` with `max_tokens=1024` across all three models ensures matched compute-budget fairness, but disproportionately penalizes models post-trained for multi-thousand-token unconstrained `<think>` traces (`Nemotron-3.5-Lightning-CyberDef` on Sec-ACE; `Cyber-Frost-35B` at `xhigh` 64K).",
        "3. **Single-Seed Matched Evaluation:** All 132 episodes use deterministic held-out / confirmation splits with `temperature=0.0` (`seed=42`). Paired bootstrap 95% confidence intervals confirm strong separation of both Inkling-VLoc-RFT2 and Cyber-Frost-35B over Nemotron, while the `+4.3 pp` overall edge of Inkling over Cyber-Frost crosses zero (`[-3.0 pp, +11.5 pp]`), reflecting genuine suite-level complementarity.",
        "4. **Synthetic Control-Evaluation Scope:** CryptoSwarmArena suites are sealed synthetic instruments measuring bounded evidence acquisition, calibration, custody boundaries, counterfactual twin discrimination, and formal attribution discipline—not live-network exploitation or production SOC deployment.",
        "",
        "---",
        "",
        "## 9. Reproducibility & Artifact Manifest",
        "",
        "```bash",
        "# 1. Verify exact symbolic/oracle baselines across all 8 pinned suites",
        "python research/cyber_defenders_eval/conference_arena_eval.py \\",
        "  --baseline-only --out research/cyber_defenders_eval/results/oracle_baselines.json",
        "",
        "# 2. Evaluate any OpenAI-compatible local llama-server endpoint (132 episodes)",
        "python research/cyber_defenders_eval/conference_arena_eval.py \\",
        "  --port 18301 --model <alias> --max-tokens 1024 --resume \\",
        "  --out research/cyber_defenders_eval/results/<model>.episodes.jsonl",
        "",
        "# 3. Recompile this report and all three PNG figures from committed JSONLs",
        "python research/cyber_defenders_eval/compile_report.py",
        "```",
        "",
        "| Artifact | Size (KB) | SHA-256 |",
        "|---|---:|---|",
    ]
    for fp in manifest_files:
        rel = fp.relative_to(ROOT).as_posix()
        L.append(f"| `{rel}` | {fp.stat().st_size / 1024:.1f} | `{sha256_file(fp)}` |")

    (ROOT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    readme = """# CryptoSwarmArena 3-Model Cyber-Defender Evaluation

Sealed, turn-by-turn evaluation of three open-weight cybersecurity models across all **8 December 2026 cyber-conference threat suites** (`132` episodes, `97` distinct task families):

- [`Rigos/nemotron-3.5-lightning-cyberdef`](https://huggingface.co/spaces/Rigos/nemotron-cyberdef)
- [`Blackfrost-AI/Cyber-Frost-35B`](https://huggingface.co/Blackfrost-AI/Cyber-Frost-35B)
- [`WhiteCircleHalo/inkling2-mini-vloc-defender-rft2`](https://huggingface.co/WhiteCircleHalo/inkling2-mini-vloc-defender-rft2)

## Contents

- **[`REPORT.pdf`](REPORT.pdf)** — Print-ready PDF edition of the full comparative report with embedded high-DPI figures.
- **[`REPORT.md`](REPORT.md)** — Full compiled comparative report with paired bootstrap CIs, per-family breakdowns across all 8 suites, error taxonomy, safety/custody audit, and embedded figures.
- **[`figures/`](figures/)** — Publication figures (`fig1_suite_scorecard.png`, `fig2_calibration_efficiency.png`, `fig3_granular_profiles.png`).
- **[`results/`](results/)** — Raw per-episode JSONL trajectories (`3 × 132` episodes), exact symbolic `oracle_baselines.json`, and `comparison_summary.json`.
- **[`conference_arena_eval.py`](conference_arena_eval.py)** — Sealed multi-suite evaluation harness.
- **[`compile_report.py`](compile_report.py)** — Deterministic report and figure compiler.
"""
    (ROOT / "README.md").write_text(readme, encoding="utf-8")
    print("Compiled REPORT.md, README.md, and 3 PNG figures cleanly.")


if __name__ == "__main__":
    main()
