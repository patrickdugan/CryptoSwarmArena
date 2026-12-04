# CYBER-EVAL-24: Adaptive Defensive Intelligence

The [24C campaign report](CAMPAIGN_24C.md) contains the integrated mandate and custody results, kernel-checked proofs, verified training export, independent transfer experiments and measured local Inkling runs.

Standalone CPU-only research pilot for authorized synthetic security investigations. No real accounts, infrastructure, restricted conference material, malware executables, live scanning or network traffic. The implementation provides 24 task views over one 128-state binary latent graph, not 24 independently developed operational simulators.

## Run

Python 3.10+; no dependencies or GPU.

```sh
python -m unittest -v
python eval.py --n 48 --out results
python rare_event.py --n 200000 --out results/rare_event_coarse.json
python rare_fine.py --n 200000 --out results/rare_event_fine.json
python model_runner.py --policy-cmd 'python smoke_policy.py' --family 21 --n 2 --out smoke_results
```

`eval.py` records per-case predictions, per-family summaries, Brier scores, log loss, marginal accuracy, joint exact match, ECE and evidence costs. `rare_event.py` freezes thresholds using dev only and evaluates the same thresholds on shifted data. `rare_fine.py` is an exploratory, independently regenerated follow-up adding a continuous synthetic authorization signal after the coarse detector had zero recall at the prescribed operating point. Its parameters are synthetic design decisions, not empirical estimates of real-world telemetry.

## Evidence model

The latent variables are authorization, policy-controlled operation, common developer, common tool, common lineage, common operator, and monitoring gap. A violation means a policy-controlled operation occurred without authorization. Binary observations have known conditional likelihoods. The novel split changes the dependency of operator and monitoring gap, and changes sensor noise. The mirrored commit observation has the same evidence origin as the original. The exact posterior deduplicates the two. Queries are limited to an explicit allowlist and finite cost budget; denied queries disclose no observation.

The task registry maps all 24 proposals to binary or multi-label target sets, with task-specific available evidence and budgets. Families 07, 11, 17, 18, 23 and 24 are particularly simplified proxies; actual modular composition, byte-exact transformation recovery, blast-radius graphs, multiscale streaming, sequential adaptation and open-world reconstruction remain future work. Family 14 is represented in the common pilot at ordinary prevalence and qualified separately in the rare-event scripts. Family 20's ambiguity unit test is illustrative; a complete paired-world generator remains unimplemented.

## Results: reproducible exploratory pilot

2,304 cases (48 per family per dev/confirm split), five main arms, 14 unit tests. Measured 5.65 seconds wall and 137,100 KiB peak RSS for the common pilot. Exact-reference and fixed arms know the correct generator for each split; the nominal adaptive arm uses the standard generator throughout. The full reference ignores the finite acquisition budget, while respecting the query allowlist. The adaptive policy greedily optimizes mean target-marginal entropy reduction per evidence cost; it is not a globally optimal POMDP solver.

| Confirm arm | Marginal accuracy | Brier | Mean query cost |
|---|---:|---:|---:|
| Initial only | 79.32% | 0.1522 | 0 |
| Fixed | 90.94% | 0.0675 | 5.20 |
| Nominal adaptive | 92.06% | 0.0624 | 5.12 |
| Exact-model adaptive | 92.24% | 0.0564 | 5.06 |
| Full reference | 93.53% | 0.0482 | 9.18 |

Paired case bootstrap stratified by family (2,000 draws) for exact adaptive vs fixed: accuracy difference 95% interval +0.32 to +2.31 percentage points; Brier difference -0.0164 to -0.0059. These exploratory intervals do not establish external validity.

Rare-event follow-up, 200,000 dev + 200,000 shifted cases, fixed nominal scoring model and dev-frozen thresholds: joint detector recalled 58.68% of violations on the shifted split, with FPR 0.1434% (95% Wilson interval 0.1277% to 0.1610%). The prespecified 0.1% target failed. Policy-only: recall 23.58%, FPR 0.0642%. Coarse deterministic detectors had no alerts at the frozen threshold. Neither experiment validates real-world deployment.

## Local model protocol

Supply a trusted operator-written command that reads a JSON request on stdin and emits one JSON action on stdout. `model_runner.py` accepts either an authorized query identifier or a complete probability vector, evidence references, and an abstention flag. Fabricated references, out-of-budget queries and invalid probabilities fail the case. All cases are scored; invalid output receives probability 0.5 per target. Abstention coverage is reported separately. Evidence-reference checks establish existence, not logical entailment.

Use a local-only Inkling-2-Mini adapter for this protocol, with model inference settings held constant across arms. The included smoke policy tests the interface and has no predictive skill. No local or hosted language model was run in the pilot.

For genuine blinded model evaluation: use private generator seeds, keep labels and evaluation code outside the model process, isolate the trusted adapter's filesystem/network permissions, freeze split manifests and scorer versions before confirmatory scoring, and avoid exposing any dev/confirm labels or reference trajectories to training. The included public seed and outputs support reproduction, not blinded custody. Do not train on the included `results/predictions.jsonl` or smoke output. The subprocess runner is not a security sandbox.

## Next steps

See `ASTRA_GOAL.md` for the integration and research campaign. This standalone pilot is now imported into CryptoSwarmArena under research/cyber_ecosystem/. Run the commands above from that directory. The original raw per-case output and public examples are reproducible using the public seed and are intentionally omitted from the repository; aggregate pilot results are retained. This import is not yet connected to the arena's mandate oracle or Custody Wars. All acceptance thresholds and model configurations in that document are proposed, not measured.
