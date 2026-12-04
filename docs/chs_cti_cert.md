# CHS-CTI-CERT: sealed certificate intelligence pilot

Seven evidence-acquisition families from a conference talk about defensive
certificate abuse investigations. The transcript and photographed slides were
partially intelligible; the generator and metrics are research proposals rather
than a reproduction of the speaker's dataset. All identifiers, timestamps and
labels are invented. No real certificates, malware, feeds, network calls or
external reputation services are involved.

| Task | Expected response |
| --- | --- |
| mixed | Counts of benign, malicious and unknown behavior among signed files |
| roles | Shared lineage and corroborated broker-report equality, or null for missing broker evidence |
| latency | Hours from confirmation to revocation, revocation to enforcement, and a simulated 24h flag |
| complement | File behavior and certificate revocation as separate evidence |
| join | Behavior-confirmed malicious records sharing the seed file's lineage |
| stream | File IDs affected by a synthetic certificate status update |
| triage | Behavior, revocation and modeled signing chronology as separate labels |

The 24-hour flag is an experiment parameter, not a compliance assessment.
The simulated signing clock is treated as reliable; real timestamp and platform
trust behavior is beyond this pilot.

## Reproduce

    PYTHONPATH=src python -m unittest discover -s tests -p test_chs_cti_cert.py -v
    PYTHONPATH=src python -m spiral_ln.chs_cti_cert --files 3000 --seeds 5
    PYTHONPATH=src python -m spiral_ln.chs_cti_cert --files 30000 --seeds 3

The model-facing interface is Episode.query(kind, ident) with four queries per
task. The task tuple alone is the initial prompt. Keep the database, seed,
expected response and replay oracle on the harness side; never expose the
Python object or unrestricted SQL to an agent. The scripted baseline uses
only the permitted actions. Expected answers are computed separately from
the generated Python records. Exact response equality is the acceptance gate.
The stream experiment checks indexed invalidation against a complete SQL join
after every distinct update; duplicate events are ignored.

## Local pilot measurements

| Files per world | Seeds | Correct / tasks | Evidence queries | Sparse / full rows |
| ---: | ---: | ---: | ---: | ---: |
| 3000 | 5 | 280 / 280 | 520 | 1556 / 240000 |
| 30000 | 3 | 168 / 168 | 312 | 955 / 1440000 |

Row counts measure affected records versus full recomputation, not wall-clock
speedup. The reference harness deliberately runs the full scan as a correctness
check. These are scripted-policy results only.

## Next experiments

- Add hidden developer/broker factors, ambiguous evidence, independent noisy
  metadata channels, multi-signature records and counterfactual twins.
- Add evidence ablations and row/token cost budgets, and evaluate calibrated
  attribution and benign collateral harm separately.
- Add chronological feed fixtures with confirmation corrections and out-of-order
  updates; model platform trust enforcement independently of revocation.
- Compare adaptive loop-depth agents to the reference with disjoint world
  seeds and structural holdouts. Export verifier-approved trajectories for
  distillation. The current pilot supplies no model calls or training results.
- Scale the sparse experiment toward 300K and 3M rows after profiling memory;
  full-scan parity checks should remain a separate test arm.

## Stage 2: latent attribution and adaptive evidence acquisition

The finite model in `src/spiral_ln/chs_cti_latent.py` has eight hypotheses
(shared developer, shared signing intermediary, malicious file; each binary).
Six noisy binary evidence channels carry distinct costs. Publisher evidence
is confounded by both roles; revocation has imperfect association with both
signing provenance and file behavior. The joint likelihood table is public
and synthetic. Conditional independence holds by construction.

The public observation includes only revealed evidence, a prior, likelihood
table and remaining budget. Unrevealed outcomes and ground truth stay with
the referee. Four units of query cost are available; the teacher can stop.
Exact integer likelihood weights produce the posterior, checked against an
independent Fraction enumeration over 729 evidence states in each regime.
The dynamic program minimizes expected mean marginal Brier risk plus
0.006 per query-cost unit; ties preserve the first deterministic action.

Baselines: prior, file-only, certificate-only, fixed query order, greedy
one-step risk reduction per cost, and optimal finite-horizon policy.
The latter three share the same total budget. Compare marginal Brier loss,
joint negative log likelihood, factor accuracy, mean query cost, cost-adjusted
Brier and benign false-block rate at a 0.9 posterior threshold. The threshold
is a synthetic scoring convention, not a deployed security policy.

    PYTHONPATH=src python -m unittest discover -s tests -p test_chs_cti_latent.py -v
    PYTHONPATH=src python -m spiral_ln.chs_cti_latent --cases 1024 --export-train cert_train.jsonl

The seed blocks are train=1000, dev=2000, confirm=3000. Confirmation changes
the public sensor likelihoods; this is a known-model calibration shift, not
an unknown distribution shift. Each policy sees the same latent cases and
potential signals within a split. The training export contains observation,
teacher action and posterior for every visited decision. It contains no seed,
latent truth, or future evidence in the model input. The CI artifact includes
the export and metrics. The export is a teacher trajectory format rather than
a completed SFT or RL run.

Limits: finite pairwise hypotheses do not yet recover a multi-actor graph.
Repeated public observation patterns across splits are possible; seed separation
alone does not imply structural disjointness. Multi-signature records,
counterfactual graph twins, corrected feed events, real calibration and
looped-transformer training remain separate future experiments.

## Stage 2 results and budget sweep

CI run 47046769867 passed all nine unit tests (four original, five latent).
The 1024-case dev and confirm samples yielded Brier losses:

| Policy | Dev | Confirm |
| --- | ---: | ---: |
| Prior | .25000 | .25000 |
| Certificate only | .17438 | .20386 |
| File only | .12072 | .16500 |
| Fixed | .17139 | .19181 |
| Greedy | .13407 | .16500 |
| Optimal | .12072 | .16500 |

The exact budget sweep (CI 47046935166) found no incremental certificate
gain at four units. At six units, expected Brier loss decreased from
.12667 to .06787 in the base calibration and from .17063 to .13433 under
the shifted calibration. This is a property of the chosen likelihood
model, not evidence of real-world effectiveness. The four-unit teacher
export contains just four unique episode paths and seven unique public
observations despite 1024 sampled episodes. It is a regression fixture,
not a useful standalone training corpus.

    PYTHONPATH=src python -m spiral_ln.chs_cti_budget

## Stage 4: diverse calibrated teacher

    PYTHONPATH=src python -m spiral_ln.chs_cti_varied --train 512 --eval 128 --output cert_varied.jsonl

Each case has a distinct synthetic calibration table and a budget from
one to nine units. The confirm generator introduces interaction terms
in the publisher and revocation likelihoods. The likelihood table is
provided to the agent, so this evaluates transfer to new known
calibrations rather than inference of unknown sensor reliability.
The training export uses schema chs-cti-posterior-v2; the earlier v1
export remains a regression fixture. Per-world caches are cleared to
bound memory. Exact expected policy scores and sample Brier scores are
reported separately. The teacher produces action and posterior targets,
with no true state or unrevealed outcome in the observation.

The varied export is still a small synthetic pilot. Distinct likelihood
tables guarantee distinct inputs, not distinct reasoning structures;
later work should include larger hypothesis spaces, multi-actor graphs,
independent verifier implementations for custom tables and model
rollouts with strict train/dev/confirm separation.
