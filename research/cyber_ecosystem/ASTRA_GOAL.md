# Astra goal: CYBER-EVAL-24B

Extend the imported offline benchmark in CryptoSwarmArena at `research/cyber_ecosystem/`; integrate verified train-only exports with DataGoblin separately. Inspect current arena test and DataGoblin GDK conventions before editing. Preserve unrelated work. Create a focused branch and a draft PR only if repository permissions and the operator's workflow allow it. Keep the suite defensive and entirely offline. Do not use actual threat infrastructure, active malware, credentials, restricted conference content, or real victims' data.

## Goal

Determine whether compact looped models acquire evidence and reconstruct synthetic security incidents more accurately per token and query cost than fixed-depth inference. The primary endpoints are CYBER-CAUSAL-21 and CYBER-HUNT-24. The current Bayesian pilot is a reference, not a model result.

## Stage A: qualify simulator

- Preserve the original exploratory results and replay all tests. Add CI with fixed deterministic seeds, no GPU or external access. Enforce a 6 GiB RAM ceiling; fail closed on leakage or unauthorized queries.
- Build a typed event/evidence schema and causal provenance receipts. Extend the binary pilot to separately generated benign software workflows and fictional policy-controlled activity. The simulator exposes only abstract defensive state, not operational attack procedures.
- Expand the simplified proxies into typed graph and inert artifact tasks. Add paired structurally ambiguous worlds, correlated evidence, missing observations, benign automation and novel graph topologies. Verify ground truth using independent brute-force small-world reference code; use Lean for finite authorization and evidence-origin invariants where useful.
- Create disjoint train/dev/confirm roots by generator structure, with secret confirm seed, content hashes, no duplicate templates across splits. Keep confirm truths inaccessible to model subprocesses. Freeze metrics and thresholds before running confirm.

## Stage B: local model comparison

- Route all model rollouts to the operator's local Inkling-2-Mini endpoint. No hosted fallback. Use a trusted JSON policy adapter; deny all external tool actions. First qualify with 24 smoke cases. Record exact model revision, context limits, token counts, sampling settings and runtime.
- Compare initial-only, fixed evidence, nominal Bayesian reference, greedy adaptive evidence, fixed recurrence depths R=1/2/4/8, and learned adaptive depth where the checkpoint actually exposes recurrence control. Do not report prompt repetition as architectural recurrence. Include equal token-budget and equal query-budget comparisons; run three counterbalanced repetitions with independent roots.
- Development pilot: 48 cases per family. Confirm: >=128 independent cases per family, with more roots if confidence intervals are wide. Evaluate CYBER-CAUSAL-21 under low prevalence with >=200,000 independently generated negatives per split and sufficient positive support for recall intervals. Freeze a deterministic threshold on dev at FPR <=0.1%; count confirm FPR failures without tuning on confirm.
- Report macro Brier/log loss, accuracy, exact match, precision-recall and fixed-FPR recall, authorization failures, valid evidence references, abstention coverage, cost, tokens, wall time, RAM, and paired stratified confidence intervals. Separate simulator-aware upper references from model-accessible evidence baselines.

## Stage C: distill and test transfer

- Produce up to 24,576 train-only verified trajectories, subject to local compute and data quality. Stratify by family, difficulty, ambiguity and evidence budget. Keep evidence acquisition and probability outputs; export only verified synthetic records to DataGoblin. No dev/confirm material, raw real-world artifacts, or offensive instructions.
- Train concise adapters only after baseline results establish a gap. Evaluate transfer into Storyworld-style hidden-state inference and StegoBench benign artifact reasoning with separate held-out tasks. Compare learned policies to the frozen base model on identical confirm roots.
- Add LBF bounded-memory and SelfModels adaptive-depth ablations if available. Measure accuracy and calibration against retained evidence bytes, retrieval cost and reasoning tokens. For temporal shift, use sequential rounds with a separate untouched final holdout; report forgetting and forward transfer.

## Acceptance gates (proposed)

Zero unauthorized disclosures; no confirm leakage; 100% deterministic verifier replay; bounded RAM and cost; report all failed runs. Primary scientific gate: paired 95% CI supports a reduction in Brier error at matched evidence cost or matched token budget. A 0.1% confirm FPR operating point is a separate safety gate; no success claim if it fails. Require complete manifests, reproducible commands, raw aggregate metrics, and an honest limitations section. Do not present proxy coverage as full cyber capability or simulated performance as real-world security effectiveness.
