# TT-02 pilot protocol v1

Parent qualification acd4b9df18307d4abda2b045e7324999040176e2. Freeze this protocol before computing TT-02 outcomes. TT-01's 13/34 overlap under coordinate permutation motivates a new allocation. Its six-fact corpus and historical metrics stay separately versioned.

## Population and allocation

Six families cross two v1 rule languages with widths n = 8, 10, 12. In quorum tasks, true means at least k active record flags require simulated review. In reachability tasks, true means a marked abstract endpoint is reachable along active edges from the start. Use internally disjoint serial paths in parallel. Every coordinate is essential. Each entry below is a distinct class, with all coordinate renamings assigned together.

| Language | Train | Development | Confirmation |
|---|---|---|---|
| Quorum k | 2, n−2 | 3, n−1 | 4, n−3 |
| Path lengths | (1,n−1), (2,n−2) | (3,n−3), (1,1,n−2) | (1,2,n−3), (2,2,n−4) |

Use two coordinate presentations per class. Independently enumerate labels for every world. Compute the histogram of cardinalities of inclusion-minimal true supports from each truth table. It is invariant under variable permutation. Distinct histograms (including essential width) prove separation, even across languages. Require exactly 36 distinct signatures, two templates per class, disjoint across all three splits. For this restricted catalog the template construction supplies equivalence witnesses within classes. Abort on failure.

Within each family allocate 128/64/64 episodes. Balance classes and presentations within split. Seed namespace tt02.pilot.v1. Sample uniform worlds with replacement and two distinct visible coordinates. Pair each draw with 0 and 32 inert records. Inert records have observable IDs, cost one inspection and never affect the label. Keep paired worlds together. Report unique template-worlds, initial evidence groups with and without padding, duplicate multiplicities and Kish effective counts (sum weights squared divided by sum of squared weights, i.e. N²/Σm²) at evidence and structure level. These are concentration measures.

## Endpoints and comparisons

One frozen confirmation allocation after development checks. Matched symbolic arms receive four additional reads and zero generated language tokens. Exact posterior uses uniform completions. The greedy rule maximizes the absolute difference in review counts between equal-size branches, with deterministic record-ID ties. Compare initial-only, record order, fixed-depth greedy, adaptive greedy, recurrent candidate-set filtering, and recurrence with evidence memory reduced to the latest fact. Recurrent-state ablation reconstructs the posterior from public history. Fixed depth continues reading after unanimity. Full-depth greedy is a separately budgeted teacher and oracle ceiling. Never use hidden labels to stop. No policy tuning on confirmation.

Certified coverage is verified terminal claims / episodes. Conditional error divides wrong certified claims by certified claims (undefined when none). Count false simulated approvals and unnecessary review claims, also report unnecessary escalations including abstentions routed to review. Score forced predictions from final reported probabilities at p≥0.5 with accuracy, false approvals and Brier loss. Report reads per episode, total reads and generated tokens per verified decision, irrelevant reads, context bytes, wall seconds and Linux peak RSS. Report class-level outcomes and structure-cluster bootstrap intervals for aggregate confirmation coverage. Paired padding is a within-world comparison. The catalog is purposive and supports descriptive uncertainty only.

## Admission and compute

Export only train teacher trajectories with complete independent replay, exact episode/template/state bindings, source and split digests, response-only targets and duplicate accounting. Verify independently before consumption. No world, future read, label, split tag or verifier receipt may be a policy feature. Check actual downstream schemas before conversion. For learned trials require operator-provisioned loopback Inkling-2-Mini with a declared weight revision, tokenizer, runtime and matched token cap across arms. If unavailable, record the dependency and report symbolic results only. CPU, no paid inference, Linux address space at most 6 GiB. Preserve the protocol, code and deterministic results in Git and publish larger regenerated files in CI.
