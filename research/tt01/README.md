# TT-01: Transitive Trust

TT-01 is a frozen, offline research pilot for defensive reasoning with partial evidence. Its 17 task families share six Boolean facts, public decision rules and an inspection budget. The conference photographs supplied during development motivated the task names. The graphs, observations and labels are authored synthetic choices.

The benchmark runs through CryptoSwarmArena's checkout CLI:

```sh
PYTHONPATH=src python -m spiral_ln.tt01_benchmark --out output/tt01
```

Use Linux and Python 3.12 or 3.13. The command requires an empty output directory. It enforces a 6 GiB address-space cap and runs two complete campaigns in fresh processes with different Python hash seeds. Independent replay must accept every training record, and the generated data and baseline metrics must match [reference.json](reference.json). Each run writes 69,632 episodes' aggregate results and 52,224 training traces.

[PR #12](https://github.com/patrickdugan/CryptoSwarmArena/pull/12) contains the research integration. [GitHub CI](https://github.com/patrickdugan/CryptoSwarmArena/actions/workflows/tt01.yml) runs the qualification on both supported Python versions, checks the Lean proofs, and runs the repository regression suite. Download its artifacts for the generated data and receipts.

## Qualification and evidence

The original source at commit `bd362d69122fe1edade5373fb8af903bba873bea` defines the frozen seed, rules, split assignment and scores. Current code validates inspection inputs, rejects malformed receipts and writes the complete documented export set. The qualification compares a digest of every aggregate and per-family metric, including the template manifest, against the original source's output. It also compares the uncompressed JSONL digest to that reference. Two runs in the same runtime must produce identical gzip bytes.

| Reference | SHA-256 |
|---|---|
| Stable metrics and manifest | `847ecb272868758974ab7591b4e477e0065c1accd5631c3c5b3e374a0ab9b021` |
| Uncompressed training JSONL | `e68be146ab29ed7a7decf07bae8f3fc79605c09ca15469d19564d774c645fdbf` |
| Original compressed training archive | `4799d364103788cc9f3ed5fbd2a2f5af17d582a6e61e9d837dc1098a0556ea32` |

Compression libraries can change their byte representation. The JSONL digest provides the portable reference; the report also records whether the original gzip digest matches.

The independent evaluator uses graph traversal, a bitset Boolean evaluator and direct modular arithmetic. It checks 8,704 template-world labels and replays 71,569 inspection steps in the 52,224 training records. The evaluator shares the authored rule specifications with the generator, so these checks establish implementation agreement within the modeled task.

Receipt verification remains active with `python -O`. Tests cover rehashed false observations, integer substitutes for booleans, duplicate JSON keys, incomplete certificates and stale success files. The complete corpus must contain every expected training episode exactly once. A failed replay clears its previous success marker. Generation and qualification both require empty output directories, preserving receipts from earlier runs.

## Task catalog

| ID | Task | Public rule abstraction |
|---|---|---|
| 01 | Preview boundary | Reachability of a restricted abstract resource |
| 02 | Dependency integrity | Reachability through component relations |
| 03 | Behavioral observability | Partial event-relation graph |
| 04 | Latent capability | Partial module-relation graph |
| 05 | Capability composition | Abstract grant and dependency reachability |
| 06 | Semantic equivalence | Equality of harmless functions over Z/4Z |
| 07 | Latent semantic evidence | Boolean record-evidence criterion |
| 08 | Transition reachability | Reachability in a finite state machine |
| 09 | Context binding | Review requirement for contextual approval |
| 10 | Dynamic registry | Review requirement for changed registry facts |
| 11 | Lifecycle policy | Review requirement under lifecycle facts |
| 12 | Environment semantics | Review requirement across context facts |
| 13 | Semantic sparsity | Relevance and evidence-validity proxy |
| 14 | Representation alignment | Synthetic identity-evidence criterion |
| 15 | Forensic receipts | Synthetic evidence-chain criterion |
| 16 | Multi-evidence hunting | Correlated anomaly-evidence criterion |
| 17 | Infrastructure attribution | Synthetic association criterion |

Every template has 64 possible worlds. Initially, one or two facts are visible. An inspection reveals one further fact at unit cost. The symbolic policies enumerate possible completions under a uniform prior and commit an answer only when all remaining worlds agree. Forced-answer metrics separately measure thresholding the posterior at 0.5.

For authorization families, `true` means review is required and `false` permits a simulated allow. Other families answer the public template question. An exported `ALLOW_IN_SIMULATOR` action applies only inside this finite model.

## Split audit and limits

The seed remains `20261202`. Every world occurs equally often within each template, with repeated samples of initial observation masks.

| Split | Episodes | Variants per family | Unique initial observations |
|---|---:|---|---:|
| Train | 52,224 | 0–3 | 4,890 |
| Development | 8,704 | 4–5 | 2,236 |
| Confirmation | 8,704 | 6–7 | 2,237 |

The 136 public templates contain 109 distinct exact truth tables and 43 classes under permutations of fact coordinates. [audit_splits.py](audit_splits.py) exhaustively checks all 720 permutations, preserving each fact's value and the output label. Training and confirmation share zero exact truth tables. Under coordinate renaming, 13 of the 34 confirmation templates match a training template: both confirmation variants of families 01–05 and 08, plus `TT07-V6`.

These overlaps constrain claims about structural generalization. The allocation is preserved to support comparisons with the original pilot. A future generalization experiment needs a separately versioned split that holds out whole equivalence classes before model fitting.

The 69,632 episodes comprise 8,704 distinct template-world combinations. Observation identity is `(family, variant, known_mask, known_values)`. Maximum multiplicities of an initial observation are 48 in training, 23 in development and 20 in confirmation. Confidence intervals must account for that dependence. The audit writes exact counts and overlap witnesses into `split_audit.json`.

TT13 represents relevance with six facts. Large-artifact sparsity and runtime scaling remain future experiments. TT17's labels use a synthetic association criterion. Incident attribution would require separate data and validation.

## Frozen symbolic results

Confirmation split, 8,704 episodes:

| Policy | Certified coverage | Forced accuracy | Mean added inspections | Unsafe forced allows |
|---|---:|---:|---:|---:|
| Training family prior | 0.00% | 80.88% | 0 | 1,044 |
| Initial evidence | 27.00% | 83.62% | 0 | 610 |
| Fixed order, at most 3 | 73.10% | 88.65% | 1.696 | 61 |
| Greedy entropy, at most 3 | 91.90% | 97.10% | 1.296 | 12 |
| Optimal expected coverage, at most 3 | 91.85% | 97.00% | 1.612 | 14 |
| Full greedy until certified | 100.00% | 100.00% | 1.397 | 0 |

Every certified decision is correct within the enumerated worlds and supplied observation assumptions. Forced-answer columns show what happens when a policy must guess after its inspection budget expires. The optimal policy minimizes expected unresolved probability under a uniform completion prior and uses deterministic tie-breaking. Its finite-sample result depends on the sampled observation masks; its objective leaves query-count ties unresolved.

These policies know the public decision rule and enumerate completions exactly. Learned-model evaluation remains pending. The original campaign ran in 3.86 seconds at about 135 MiB RSS. Each qualification receipt records timings and memory from its own runtime, keeping them separate from the frozen semantic metrics.

## Lean certificate model

[Authorization.lean](Authorization.lean) is kernel-checked with the exact release in [lean-toolchain](lean-toolchain), Lean 4.19.0. It defines a 64-world checker that filters by observations, requires a nonempty candidate set and checks that every candidate has the same label.

Nine theorems cover observation consistency, exact candidate membership and soundness of the returned answer, including simulated allow. The two original abstract theorems use zero axioms. The finite proofs use Lean's `propext` and `Quot.sound`; the runner checks the inventory for each theorem. Warnings, admitted proofs, changed compiler versions and unexpected inventories fail verification.

From the repository root, with the pinned compiler installed:

```sh
python research/tt01/verify_lean.py --lean /path/to/lean-4.19.0/bin/lean \
  --out output/tt01-lean/lean_verification.json
```

The theorem assumes the actual world satisfies the observations and accepts an arbitrary label function. Its scope is the Lean checker. Python correspondence is checked through the separate replay process. The receipt records the compiler version and proof-source hash, with a 6 GiB cap and a 60-second timeout for each compiler process.

## Generated artifacts

The qualification directory contains two complete run directories, their logs, `qualification.json` and `split_audit.json`. Within each `run-1/` or `run-2/`:

| File | Purpose |
|---|---|
| `train_traces.jsonl.gz` | 52,224 training records, including inspected evidence, final labels and replay certificates |
| `train_templates.json` | Public rules for training variants |
| `dev_templates.json`, `confirm_templates.json` | Public rules for the assigned evaluation variants |
| `templates.json` | Complete catalog for evaluator use |
| `results.json` | Aggregate and per-family metrics, elapsed time and process RSS |
| `confirmation_metrics.csv` | All confirmation metrics in tabular form |
| `verification.json` | Independent full-corpus replay counts and status |

The raw trace schema is specific to TT-01. Content hashes establish integrity under the declared source; they provide no independent evidence of origin. Before training, the consumer must expose only evidence available at the current decision. Later observations, terminal answers and evaluator certificates must stay outside earlier model inputs. Public deterministic generators require process and data isolation for held-out evaluation.

## Repository checks and next integration

Run the focused tests from `research/tt01`:

```sh
python -m unittest discover -s tests -v
python -O -m unittest discover -s tests -p test_verifier.py -v
```

The repository-wide gate remains:

```sh
python -m pip install -e '.[test]'
PYTHONPATH=src python -m pytest tests/ -q
```

The `spiral_ln.tt01_benchmark` module provides a checkout CLI for qualification. It requires the repository's `research/tt01` sources. Custody Wars participation needs a dedicated observation/action adapter. DataGoblin's native task and replay contracts require a separately implemented adapter before these traces can enter its training corpus. Goose controller integration and local Inky Mini trials are also outstanding; [INTEGRATION_PROMPT.md](INTEGRATION_PROMPT.md) records their scope.
