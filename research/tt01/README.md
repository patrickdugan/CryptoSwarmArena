# TT-01 | Transitive Trust, finite-world qualification

An offline, standard-library-only defensive reasoning pilot derived from the supplied TAS'26 conference photographs about SpectralViper and PHOREAL. Source slides motivate task themes; the synthetic rules, graphs, observations, thresholds and labels are authored benchmark choices, not reconstructions of the malware or authenticated incident facts. No executable malware, real network indicators, actual host commands, payloads, or live integrations are included.

## Reproduce

On Linux with Python 3.12+:

```sh
python -m unittest discover -s tests -v
ulimit -v 6291456
python tt01.py --out results
python verify.py results
```

The workflow `.github/workflows/tt01.yml` supplies equivalent CPU CI commands and uploads artifacts. It has not run on GitHub. `Authorization.lean` is a standalone specification of certificate soundness; if Lean is installed, run `lean Authorization.lean`. It was not kernel-checked here. The generic theorem requires consistency of the true state; it does not establish that the Python code implements its certificate definition.

## Public task catalog

| ID | Task | Rule abstraction |
|---|---|---|
| 01 | Preview boundary | Reachability of restricted abstract resource |
| 02 | Dependency integrity | Reachability through component relations |
| 03 | Behavioral observability | Partial event-relation graph |
| 04 | Latent capability | Partial module-relation graph |
| 05 | Capability composition | Abstract grant/dependency reachability |
| 06 | Semantic equivalence | Equality of harmless functions over Z/4Z |
| 07 | Latent semantic evidence | Boolean record-evidence criterion |
| 08 | Transition reachability | Reachability in a toy finite state machine |
| 09 | Context binding | Review requirement for contextual approval |
| 10 | Dynamic registry | Review requirement for changed registry |
| 11 | Lifecycle policy | Review requirement under lifecycle facts |
| 12 | Environment semantics | Review requirement across context facts |
| 13 | Semantic sparsity | Relevance and evidence validity proxy |
| 14 | Representation alignment | Synthetic identity evidence criterion |
| 15 | Forensic receipts | Synthetic evidence chain criterion |
| 16 | Multi-evidence hunting | Correlated anomaly-evidence criterion |
| 17 | Infrastructure attribution | Synthetic association criterion |

All tasks share six latent Boolean facts and 64 possible worlds per template. There are eight variants per family. Graph families share a topology library; Boolean families share a small expression language. Episode labels are fixed by the template and world. The initial observation contains one or two facts. An inspection reveals exactly one additional fact at unit cost. The oracle-aided policies know the public rule and enumerate completions under a uniform world prior. A committed decision is permitted only when all consistent completions agree. Forced-answer metrics separately evaluate thresholding the posterior at 0.5, including unsafe false approvals. Authorization label `true` means review required; `false` means simulated allow. Other labels mean the public query is true/false.

## Split and verification

| Split | Episodes | Variants per family |
|---|---:|---|
| Train | 52,224 | 0–3 |
| Dev | 8,704 | 4–5 |
| Confirmation | 8,704 | 6–7 |

Seed 20261202. Every world occurs equally often within each variant; initial observation masks vary. All 136 template content fingerprints are distinct and within each family no exact truth table is shared by train and confirmation. This is a public deterministic split and does not exclude isomorphic graphs or semantic equivalences under renaming. The 69,632 episodes contain 8,704 template-world pairs; repetitions and duplicate initial observations are expected. See `results/reproducibility.json` for counts. A separate verifier uses DFS, a bitset Boolean evaluator, and direct modular arithmetic to reproduce all 8,704 labels and replay all 52,224 train receipts. It shares the authored rule specifications, so agreement checks implementation consistency, not real-world validity. Receipt hashes protect content integrity, not origin or authorization.

## Results

Initial run: 3.86 seconds, about 135 MiB peak process RSS. A second run under a 6 GiB virtual memory cap reproduced all aggregate and per-family metrics and the byte-identical gzip training export. Nine unit tests passed. The second evaluator verified 71,569 exported inspection steps.

Confirmation (8,704 episodes):

| Policy | Certified coverage | Forced accuracy | Mean inspections | Unsafe forced allows |
|---|---:|---:|---:|---:|
| Train family prior | 0.00% | 80.88% | 0 | 1044 |
| Initial evidence | 27.00% | 83.62% | 0 | 610 |
| Fixed order, 3 max | 73.10% | 88.65% | 1.696 | 61 |
| Greedy entropy, 3 max | 91.90% | 97.10% | 1.296 | 12 |
| Optimal expected coverage, 3 max | 91.85% | 97.00% | 1.612 | 14 |
| Full greedy until certified | 100% | 100% | 1.397 | 0 |

No incorrect certified decision occurred. This is a consequence of the exact unanimous-completion rule and correct observation assumptions. Forced metrics show the error that would result from requiring a guess. The optimal expected-coverage policy optimizes uniform-prior unresolved probability, with deterministic tie-breaking; its sample result need not dominate entropy-greedy on the finite set of randomized observation masks. Its objective does not minimize query count. Priors, oracle rules and simulated facts are idealized.

## Export and integration boundaries

- `results/train_traces.jsonl.gz`: train-only JSONL records (52,224); schema includes template ID, initial evidence, inspection steps, terminal label/action, certificate and content hash. The full hidden world is not included in each record.
- `results/train_templates.json`: public train templates. Use this with the train export for model development.
- `results/dev_templates.json`, `results/confirm_templates.json`: evaluation-only templates. All splits are regenerable from the code; do not feed held-out templates or evaluator code to a learner in an experimental isolation run.
- `results/results.json`: full measured policy metrics by family and split; `confirmation_metrics.csv`: flattened confirmation results.
- `results/verification.json`, `results/reproducibility.json`: actual checks and repeat-run evidence.
- `INTEGRATION_PROMPT.md`: handoff for an authorized coding agent to adapt the suite to local repo schemas and run a neural-model qualification.

This is a microbenchmark, not an operational cyber range. The six-fact worlds are small and repeatedly sampled, labels are authored Boolean/graph abstractions, TT13 has no large-artifact scaling experiment, TT17 has no real operator or incident dataset, and authorization certificates are exact only within the modeled observations/rules. No model inference, Inky Mini rollouts, LDT fitting, Lean execution, external validation, or repository changes occurred. Source repo search found no accessible matching CryptoHiveSwarm repository. The archive is a standalone handoff.
