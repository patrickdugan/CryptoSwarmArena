# CHS-CTI-01 CPU campaign

Greedy evidence acquisition answered **224 of 224 confirmation cases correctly** with four retained receipts. It spent 3.37 of the 12 available cost units per case. Fixed queries answered 166 of 224 correctly and spent all 12 units. Lookahead also answered all 224 correctly and reduced mean cost to 3.09, at about 18 times the candidate-scoring work of greedy. All three controls used the exact finite-world readout to turn their retained evidence into forecasts.

The integration used reference commit `33563066`. All nine pilot tests passed. Running its original 128 episodes per arm and split reproduced every published non-timing metric across 1,152 episodes. Preregistration commit `b6fd217` fixed the structures, budget, memory and arms before the integrated confirmation run. The experiment comprised 5,376 main-arm episodes plus 192 CTI-13 ablation episodes. The fitted CPU supervisor used 1,103 train-only action and stop demonstrations. Model calls, inference tokens and accelerator use were zero. [Preregistration](../../src/spiral_ln/cti/design.json) · [Integration and reproduction commands](INTEGRATION.md)

## Confirmed measurements

Each row covers the same sixteen seed indices across fourteen equally weighted families. Accuracy forces a positive prediction at probability 0.5. Discovery sums the expected reduction in target entropy at each acquisition. Eviction can make previously acquired information valuable again. Scored candidates count search evaluations for the symbolic policies and output scores for the fitted supervisor. CPU seconds and model-token counts are separate measurements. [Per-family, per-split measurements](campaign/metrics.json)

| Retained receipts | Policy | Accuracy | Brier loss | Discovery bits/case | Useful novel queries/case | Evidence cost/case | Candidates scored/case |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | Fixed | 71.43% | 0.1879 | 0.187 | 0.00 | 12.00 | 6 |
| 1 | Greedy | 88.39% | 0.0576 | 1.246 | 0.69 | 4.61 | 996 |
| 1 | Lookahead | 87.50% | 0.0652 | 1.218 | 0.43 | 4.26 | 15,665 |
| 1 | LDT-supervised | 89.29% | 0.0758 | 0.737 | 0.58 | 3.82 | 80 |
| 4 | Fixed | 74.11% | 0.1646 | 0.176 | 0.00 | 12.00 | 6 |
| 4 | Greedy | 100.00% | 0.0000 | 0.846 | 0.64 | 3.37 | 760 |
| 4 | Lookahead | 100.00% | 0.0000 | 0.834 | 0.36 | 3.09 | 13,591 |
| 4 | LDT-supervised | 91.96% | 0.0451 | 0.675 | 0.56 | 3.45 | 76 |

All 5,568 episodes recorded zero unsupported assertions and zero authorization denials. Each measured arm uses the exact citation checker when producing terminal assertions and hold requests. These counts establish behavior with that checker in the loop. Tests separately challenge the gate with stale grants, mismatched contexts, missing or borrowed receipts, positive holds, signed claims and memory eviction. The mean confirmation decision value was 0.140625 for all four main arms at both memory settings. The single-pass and looped-transformer interfaces passed mock-worker contract tests. No Inkling-2-Mini quality or speed was measured.

## What the queries discovered

In an exported CTI-13 training case, the agent asked for the parity of epoch-zero residual settlement, directory identity and reserve status. A negative reply moved its probability that ownership agreed with future reserve activation from 0.5 to 1.0. The scalar verifier reproduced the conclusion in every compatible world and checked that no available single read, including its negation, gave the same partition. In a CTI-14 case, evidence raised the probability of a mistaken draft attribution from 0.25 to 1.0. The correction withdrew the allegation of ongoing harm because residual settlement explained the activity. [Verified trajectories](campaign/trajectories.jsonl)

On the sixteen CTI-13 confirmation cases with memory four, greedy composition achieved full accuracy in one query per case at cost 4.00. Single reads reached the same accuracy in 2.69 queries at cost 5.375. Removing the composite price discount preserved the one-query result and raised cost to 6.00. The acquisition advantage therefore depends on whether the experiment charges per query, per leaf, or the discounted ledger price.

## Export and reproduction

The train-only export contains 224 trajectories from sixteen case roots, including 164 useful novel query acquisitions and 328 pre- and post-observation relationship hypotheses. The favored terminal answer changed sides of the 0.5 threshold 107 times during acquisition. The verifier recomputed observations, costs, provenance, query novelty, analyst updates and terminal decisions by scalar world enumeration. The pinned DataGoblin curator admitted all 224 rows, rejected zero, and recorded zero cross-split root collisions in its input. Its admission manifest retains the `training_ready: false` promotion state. [Native DataGoblin admission](campaign/datagoblin-manifest.json)

The SHA-256 of the uncompressed JSONL is `e8cf7608848c296fbb1af4e47ed909377e4c2809db91272e03f24d20fcac0a46`. Hosted CI at integration commit `a9a45e1` verified the 6,442,450,944-byte aggregate memory limit, passed nine pilot tests and 420 repository tests plus ten subtests, and completed the campaign in 13.024 seconds at 60.1 MiB peak process RSS. The local run under a 6 GiB address-space cap took 247.888 seconds and peaked at 53.6 MiB. Both runs produced the same export digest. Timings include fitting, evaluation and train replay and depend on host contention. [Hosted CI receipt](https://github.com/patrickdugan/CryptoSwarmArena/actions/runs/46887531805)

## Interpretation

Each split uses a different dependency graph. The confirmation diamond contains a converging beneficiary absent from the training chain and development fork. Confirmation also changes the mask equations for observed control and harm. Exact enumeration found that each of the fourteen epoch-one target truth tables is unchanged between train and confirmation. The structural test therefore measures evidence acquisition under changed observations and topology. It does not establish transfer to new target rules.

The sixteen confirmation seeds sampled fifteen distinct latent states. Families, policies and memory conditions reuse those cases, so the 5,568 episodes are paired observations rather than independent world samples. Metrics for the scripted arms and fitted query supervisor include an exact terminal readout. A subsequent approved Inkling-2-Mini rollout is needed to measure unsupported claims, authorization failures and inference efficiency for a language model making its own submissions.
