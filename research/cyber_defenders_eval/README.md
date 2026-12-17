# CryptoSwarmArena 3-Model Cyber-Defender Evaluation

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
