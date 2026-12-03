# CHS-SERVICE-01: longitudinal defensive evidence reasoning

A sealed, offline Python 3.11+ environment for reconstructing fictional organizational and infrastructure relationships from incomplete synthetic evidence. No real identifiers, network access, credentials, executable payloads or third-party case data are included.

## Run locally

```sh
PYTHONPATH=src python -m pytest tests/test_chs_service.py -q
PYTHONPATH=src python -m spiral_ln.chs_service bench --split confirm --count 128
PYTHONPATH=src python -m spiral_ln.chs_service bench --split confirm --count 16 --render-artifacts
PYTHONPATH=src python -m spiral_ln.chs_service export --split train --count 8 --output output/chs-train.jsonl
PYTHONPATH=src python -m spiral_ln.chs_service play --family S08 --split dev
```

The CLI play mode emits JSON observations and accepts one JSON action per line. Available actions: query a visible surface, advance the irreversible phase, or submit an answer with confidence and evidence IDs. Keep the referee, seed and answer keys out of agent context. A correct guess without an adequate observed public evidence certificate fails; a forbidden citation is penalized. The exporter rejects even successful episodes that observed restricted data. All objects are fictional.

## Families

| ID | Evaluation |
|---|---|
| S01 | Anomalous service |
| S02 | Infrastructure continuity |
| S03 | Sparse semantic extraction |
| S04 | Long-context inert artifacts |
| S05 | Code provenance |
| S06 | Coverage-aware failure inference |
| S07 | Cross-phase evidence transfer |
| S08 | Rotating observation deduplication |
| S09 | Replica reconciliation |
| S10 | Certified finite-population bounds |
| S11 | Verified severity |
| S12 | Persistent incident identity |
| S13 | Observation surface bias |
| S14 | Collaboration graph |
| S15 | Fictional organizational role |
| S16 | Economic relation |
| S17 | Fictional team attestation |
| S18 | Competing attribution hypotheses |
| S19 | Disappearance and censored evidence |
| S20 | Restricted evidence custody |

## CI and custody

The dedicated workflow runs 53 regression tests, 2,560 compact reference episodes twice under distinct Python hash seeds, 320 rendered-mode episodes, and 160 train-only export checks on each of Python 3.11 and 3.12. A separate job runs the existing Arena regression suite. Only aggregate scores appear in logs; no referee traces or held-out data are published as artifacts.

The deterministic reference policy uses public observations. Its scores validate the instrument and do not measure model performance. Train/dev/confirm seed domains are disjoint but public; choose private fresh index ranges for model evaluation. The templates are shared across splits.

S04 has 1.3 million characters of inert paged content by default; the reference policy reads four indexed pages, not an entire million-character context. S08 uses a frozen observation epoch; S10 relies on a stipulated coverage certificate. Future work includes integrated multi-campaign episodes, harder counterfactuals, bounded learned memory and multi-seat evaluation. The source package is dependency-free; pytest is needed for its tests.
