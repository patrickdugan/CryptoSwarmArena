# TT-01 follow-up integration

Continue from `research/tt01` in `patrickdugan/CryptoSwarmArena`, PR #12, branch `research/tt01-transitive-trust`. Preserve the finite-world reference at source commit `bd362d69122fe1edade5373fb8af903bba873bea` and its `reference.json` hashes. Read the repository's AGENTS.md and the current README before editing. Use the current qualification CLI and pinned Lean checks to establish the starting state.

## Current implemented boundary

`PYTHONPATH=src python -m spiral_ln.tt01_benchmark --out output/tt01` runs two full campaigns, checks all labels and training receipts, reproduces frozen metrics and data, and emits the split audit. The Lean runner checks the 64-world certificate model. This CLI requires a checkout containing `research/tt01`.

The existing split has 13 of 34 confirmation templates equivalent to a training template under fact-coordinate renaming. Training contains 4,890 distinct initial observations across 52,224 episodes. Preserve this pilot for historical comparison and preregister a separate split by semantic equivalence class before claiming structural generalization.

## Arena adapter

CryptoSwarmArena has separate benchmark commands and a seat-specific Custody Wars harness. Inspect `src/spiral_ln/forensic_benchmark.py`, `src/spiral_ln/custody_wars/contract.py`, `src/spiral_ln/custody_wars/trace.py` and the existing research RTG bridge. Define a TT observation and action contract with stepwise evidence reads, a bounded inspection budget and simulated terminal actions. Keep the evaluator's label and later observations outside the model's current input. Verify stale context, changed template identity, duplicate inspection and incomplete evidence cases before exposing the adapter to a model.

## DataGoblin admission

The reviewed DataGoblin source is commit `1661b14bd63d2ce47db8d912b24407343a7c22b1`. Re-read its current contracts before implementation:

- `src/datagoblin/training_gym/rlt_gym/tasks.py` validates native task families, exact fields, split names and suite bindings.
- `src/datagoblin/training_gym/rlt_gym/corpus.py` admits records through bound replay or supported teacher-import receipts and checks lineage isolation.
- `src/datagoblin/training_gym/rlt_gym/inkling.py` defines the local inference contract.

TT-01's current records use their own schema and `train`/`dev`/`confirm` split names. Implement and test a supported consumer and verifier before declaring native compatibility. Export only eligible training lineages, with source hashes, the mapping version, rejection counts and duplicate groups. Limit the current change to CryptoSwarmArena unless work in another repository is authorized.

## Model and controller qualification

Use an operator-started local Inky Mini service with a declared weight revision and runtime settings. Check the current runner's loopback rules and model contract. Start with a small train/development pilot, then evaluate once on the frozen confirmation allocation. Match evidence and token budgets across fixed-depth and recurrent policies. Report certified coverage, forced-answer accuracy, unsafe simulated approvals, Brier score, inspection count, elapsed time and RSS, with uncertainty grouped by task structure.

A Goose adapter needs its versioned action schema and controller interface before trace conversion. Keep real operations outside this sealed simulator. When required interfaces or the local model service are unavailable, record the exact dependency and preserve the independently verified symbolic result.

Acceptance includes actual CI run URLs, qualification receipts, checked schema compatibility and measured model outcomes where a configured runner exists. Every result should identify the commit, source manifest and model configuration used.
