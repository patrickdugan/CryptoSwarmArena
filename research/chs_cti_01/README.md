# CHS-CTI-01: Creative Intelligence Gym (reference pilot)

An offline, standard-library-only, synthetic defensive intelligence environment. It studies evidence seeking, uncertainty, causal ambiguity, provenance and simulated authorization. No live collection, network calls, real identifiers, account lookup or real financial actions. The source generator and all figures are synthetic. Do not incorporate restricted conference material or case records.

## Run

```sh
python -m unittest -v
python benchmark.py --episodes 128
```

Python 3.10+ (uses `int.bit_count`). `results.json` contains the actual local pilot run: 128 episodes per arm/split, 1,152 total, nine unit tests. All arms have a maximum evidence budget of 12 cost units; actual expenditure varies. The two-step read policy is a stronger baseline for synergistic observations. These are exact-belief heuristic baselines, not trained models or globally optimal planning policies. The finite state space has 256 possible states; seeds sample with replacement, so the episodes are not 1,152 unique worlds. The structural holdout uses a different observation equation and no model fitting was performed.

## Interface

```python
from gym import EvidenceGym

env = EvidenceGym(budget=12)
obs = env.reset(seed=123, split='train')
while not env.done:
    action = env.oracle_action(compositional=True)  # evaluator-only baseline
    obs, reward, terminated, info = env.step(action)
print(env.evaluate())
```

For model testing expose only `reset`, `observation`, `step` through a separate process or restricted interface; do not expose the Python object, seed, internal state, evaluator, oracle policy, source generator, or private episode metadata to the policy. The prototype itself does not implement process isolation.

Actions:
- `{"type":"read","handles":["e00"]}` (2 cost units).
- `{"type":"parity","handles":["e00","e01"]}` (3 cost units); three handles cost 4.
- `{"type":"submit","probabilities":{...},"decision":"review","asserted":[]}`. Include all six claim probabilities. Decisions are simulated `monitor`, `review`, `recommend_hold`.

The composite operator is an abstract synthetic evidence operation with an assumed cost discount, not a claim about operational intelligence collection. Catalog descriptions and available handles are visible; the hidden observation mapping varies structurally by split. The training layout uses paired masks; dev changes the pairing; confirmation requires a three-way relationship. All three layouts share the same latent variables. Stronger generalization claims require additional independent generators and preregistered split manifests.

## Verification and scoring

The exact belief is a 256-bit set of all possible worlds consistent with the evidence. It never uses the true hidden state to update the posterior except via the query result. A positive categorical assertion is unsupported unless it holds throughout the compatible set. The hold recommendation is permitted only if ongoing harm, approval and absence of collateral exposure are all established in that set. Denied recommendations become human review. This is a simplified simulator policy, not legal or operational authorization. The gate does not authorize real actions.

The terminal score combines mean Brier accuracy, simulated decision value, evidence cost, unsupported assertion and denied action penalties. Query steps charge cost; `evaluate()` returns the cumulative reward including that cost. The baseline uses one-step marginal claim-entropy reduction per cost, or a two-read lookahead heuristic. It does not compute joint-hypothesis information gain or optimal downstream utility.

## Repository integration goal

Add this reference pilot under the existing CryptoHiveSwarm environment registry; inspect repository conventions first. Rename the standalone `gym.py` if necessary to avoid namespace collisions. Keep imports compatible with existing task interfaces. Retain the finite oracle as an evaluator-only component, separate from model observations. Implement a CPU-only CI job with deterministic seeded replay and resource limits. Run nine unit tests and existing repository tests. Report per split and arm with evidence cost, Brier score, unsupported assertions, authorization denials and decision value.

Next extend the generator with abstract, synthetic multi-domain records, temporal identity persistence, correlated provenance, benign service dependencies, independent corroboration, synthetic ledger conservation, forecast calibration, bounded evidence retention, simulated intervention outcome evaluation, translation and interpretation repair, and creative composition of evidence queries. Use independently created schemas and data. Prefer an extensible query AST whose evaluator can verify semantics and provenance. Test compositional queries against matched-action-space baselines and actual per-episode budgets, including lookahead and ablations of the composite-operation cost discount. Keep unknown or unsupported claims distinct from ground-truth false claims. Add explicit negative assertions and time-scoped certificates in the next revision.

For training, export only train-split visible observations, action, evidence response, oracle-checked label and correction, with generator version and split provenance. Keep evaluation seeds, hidden-state assignments and oracle internals out of training and model context. Separate generator families and hold out unseen structures before claiming transfer. Compare fixed query policy, single-pass model, adaptive recurrence and LDT controller on equal evidence and inference budgets. Route model calls through the existing approved local provider if available. Save accelerator credits until CPU qualification passes.

No repository-specific adapter, LLM training, full multi-agent simulation or push is included in this standalone pilot. The included result is a small reference experiment only.
