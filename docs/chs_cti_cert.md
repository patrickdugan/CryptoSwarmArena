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
