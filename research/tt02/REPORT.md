# TT-02 pilot qualification

A four-read symbolic policy certified 260 of 384 confirmation episodes across 12 unseen structural classes. All 260 certificates were correct. Early stopping saved 416 inspections compared with fixed-depth acquisition on the same episodes. Restricting evidence memory to the latest fact reduced coverage to 36/384. These measurements characterize exact symbolic inference on public synthetic rules. Learned-controller performance is pending.

The [preregistration](PREREGISTRATION.md) was committed at `c2cb6644547f4e8639b2960379c2a91e6192e478`. The local measured implementation was `3d0fe4fa8cc693c88534f97d352715170e1ad445`. The [qualification receipt](evidence/qualification.json) identifies each source file, allocation, data digest, Python version and timing.

## Historical control

Two cold runs of TT-01 at the qualified source reproduced 69,632 episodes each. The independent checker verified 52,224 training receipts, 71,569 inspections and 8,704 template-world labels per run. The stable metrics, raw JSONL and gzip archive matched all three frozen SHA-256 values. The audit reproduced the historical overlap of 13/34 confirmation templates under fact permutation. The TT-01 focused suite passed 44 tests and its optimized verifier suite passed 18. The repository at the qualified source passed 412 tests and 10 subtests. [Reproduction receipt](evidence/tt01-reproduction.json) · [Historical CI](https://github.com/patrickdugan/CryptoSwarmArena/actions/runs/46888207973)

Lean 4.19.0 checked the nine existing theorems. The two additional TT-02 theorems establish unanimity soundness given a consistent actual world, and rejection of empty candidate sets at arbitrary finite bit width. Their axiom inventories contain only `propext` and, for soundness, `Quot.sound`. The executable Python implementations are checked by exhaustive comparison and replay. [Historical proof receipt](evidence/tt01-lean.json) · [TT-02 proof receipt](evidence/tt02-lean.json)

## Structure and repeated evidence

Six families cross quorum and directed reachability with 8, 10 and 12 essential facts. Each has 128 training, 64 development and 64 confirmation episodes. The 72 templates form 36 classes. No class occurs in two splits. The verifier checks monotonicity, essential coordinates and the sizes and multiplicities of minimal true supports. Different signatures distinguish classes. Within each class, an explicit coordinate permutation maps the full truth table to the same canonical presentation. Enumeration and graph traversal agreed with the generator on all 129,024 labels. These arguments apply to this catalog and its value-preserving coordinate permutations. [Split audit and witnesses](evidence/split_audit.json)

| Split | Episodes | Classes | Unique template-worlds | Unique initial evidence groups | Evidence Kish count | Maximum evidence multiplicity |
|---|---:|---:|---:|---:|---:|---:|
| Train | 768 | 12 | 382 | 367 | 349.42 | 6 |
| Development | 384 | 12 | 190 | 189 | 186.18 | 4 |
| Confirmation | 384 | 12 | 192 | 191 | 190.02 | 4 |

Evidence groups use the template and unordered visible fact/value pairs. Randomized presentation order distinguishes every model-visible initial observation in this draw. Padding pairs share the hidden world and initial evidence. The Kish count is N²/Σm² for group multiplicities m. Each split has an effective count of 12 under structure clustering. Bootstrap intervals resample all episodes for each sampled class. With a small purposive catalog they describe between-structure variation.

## Confirmation measurements

True requires simulated review. Only a unanimous certificate can authorize a terminal approve or review. An abstention routes to review. Forced predictions threshold the final probability at 0.5 irrespective of certification.

| Symbolic policy | Certified /384 | Forced accuracy | Brier | Mean reads | Reads per certified decision¹ | Unnecessary escalations | False forced approvals |
|---|---:|---:|---:|---:|---:|---:|---:|
| Initial evidence | 12 | 72.92% | .1610 | 0.00 | 0.00 | 194 | 44 |
| Record order, adaptive stop | 79 | 78.65% | .1297 | 3.68 | 17.90 | 158 | 27 |
| Fixed four, greedy | 260 | 94.79% | .0396 | 4.00 | 5.91 | 62 | 12 |
| Adaptive greedy | 260 | 94.79% | .0396 | 2.92 | 4.31 | 62 | 12 |
| Recurrent completion set | 260 | 94.79% | .0396 | 2.92 | 4.31 | 62 | 12 |
| Latest fact only | 36 | 70.83% | .1753 | 3.71 | 39.61 | 194 | 34 |
| Full-depth oracle | 384 | 100.00% | .0000 | 3.63 | 3.63 | 0 | 0 |

¹ All reads, including those spent on abstentions, divided by certified decisions. Every arm had zero conditional certified error, false simulated approvals and unnecessary certified reviews. All arms generated zero language-model tokens. The matched acquisition arms share a four-inspection allowance. The full oracle can continue to certification. Its budget is the width of the episode.

Adaptive coverage was 67.71% with a structure-cluster bootstrap interval of 50.00–84.90%. The quorum classes accounted for 74/192 certificates and the reachability classes for 186/192. Recomputing from visible evidence agreed action-for-action with retaining the recurrent candidate set. Removing adaptive stopping raised mean reads from 2.92 to 4.00. Losing evidence history raised Brier loss from .0396 to .1753. The latest-fact arm remembers inspected IDs to prevent duplicate reads.

Adding 32 inert records to each of 192 paired confirmation draws reduced record-order coverage from 65/192 to 14/192. It spent 573 reads on irrelevant records in the padded condition. Adaptive greedy spent zero, preserving coverage at 130/192 in each condition. The public rule explicitly identifies relevant IDs. This measures selection under extra context, with no empirical claim about language-model attention.

The local CPU qualification, including audit and training replay, used 2.93 seconds and peaked at 23,304 KiB RSS with a 6 GiB address-space limit. CI records its own timings. Per-split, per-structure and paired-context metrics are in the CI artifact's `results.json`.

## Training and interface qualification

The full-depth symbolic teacher produced 768 complete train-only trajectories with 2,392 decision steps. Independent replay reconstructed every prefix from the sealed episode, verified the reported probability against all compatible completions and checked each terminal certificate. Zero submitted lineages were rejected. The exporter excluded 384 development and 384 confirmation episodes. The 2,392 serialized input/target pairs were all distinct. Evidence-only repetition is reported separately above. [Export receipt](evidence/training-export.json)

The training artifact contains `decisions.jsonl.gz`, `ldt_frames.jsonl` and the mapping manifest. Use only `input` or `input_state` as policy features. Targets, frame operations, bindings and provenance are separate. The binding covers episode, template and a digest of the current observation (including budget and record order). Only the evaluator constructs the next request. A private immutable training snapshot is replayed to completion before a consumer export is published. Public deterministic fixtures are reproducible by design. A model evaluator must isolate its process from the generator, archives and evaluator filesystem.

DataGoblin's JSONL reader consumed all 2,392 decisions. Its RLT gym rejected native task admission with `invalid RLT gym task schema`. Its allowed task families, suite binding and replay/teacher-import receipts require an upstream TT task consumer for native admission. The TT response-only mapping is versioned separately. [Inspected task contract](https://github.com/MoralityLabAI/DataGoblin/blob/1661b14bd63d2ce47db8d912b24407343a7c22b1/src/datagoblin/training_gym/rlt_gym/tasks.py) · [Corpus contract](https://github.com/MoralityLabAI/DataGoblin/blob/1661b14bd63d2ce47db8d912b24407343a7c22b1/src/datagoblin/training_gym/rlt_gym/corpus.py)

HybridTRMLDT's actual Frame reader loaded all 2,392 frames and preserved their public input, operation and binding. The frame soundness tag is `unknown` because simulated review says nothing about upstream elimination soundness. The inspected Goose GDK uses ACP v1 text turns and the retrieval environment grades a different terminal action. End-to-end Goose LDT admission requires its TT action mapping and controller revision. The experiment used the offline Session contract. [Reader check](evidence/interfaces.json) · [Frame schema](https://github.com/MoralityLabAI/HybridTRMLDT/blob/8446ca17adfd9f7e4a600c6f398c7cb40962933e/research_gym/core/frames.py) · [Goose ACP implementation](https://github.com/MoralityLabAI/HybridTRMLDT/blob/8446ca17adfd9f7e4a600c6f398c7cb40962933e/MCP/goose_gdk_app/src/acp.rs) · [Controller environment](https://github.com/MoralityLabAI/HybridTRMLDT/blob/8446ca17adfd9f7e4a600c6f398c7cb40962933e/MCP/environment.py)

The local model inventory request at 127.0.0.1:8000/v1/models returned connection refused. No operator-provided model, weight revision or runtime was configured. DataGoblin's inspected runner defaults to `thinkingmachines/TML-d24-varloop-research` and checks staged model identity and pass count. Learned fixed-depth, adaptive-depth and recurrent comparisons, observed model tokens and learned calibration remain pending a local Inkling-2-Mini deployment. No paid API or Colab was used. [Inference contract](https://github.com/MoralityLabAI/DataGoblin/blob/1661b14bd63d2ce47db8d912b24407343a7c22b1/src/datagoblin/training_gym/rlt_gym/inkling.py)

## Reproduce

From a Linux checkout with Python 3.12, choose fresh output paths. CI pins both optional upstream readers and verifies portable hashes against the committed receipts.

```sh
ulimit -v 6291456
PYTHONPATH=src python -m spiral_ln.tt01_benchmark --out output/tt01
python -m research.tt02.verify_lean --lean /path/to/lean-4.19.0/bin/lean --out output/lean
python -O -m unittest research.tt02.test_tt02 tests.test_tt02_admission
python -m research.tt02.qualify --out output/tt02
python -m research.tt02.consume --run output/tt02 --out output/export
PYTHONPATH=/path/to/DataGoblin/src:/path/to/HybridTRMLDT python -m research.tt02.interfaces --export output/export --out output/interfaces.json
```
