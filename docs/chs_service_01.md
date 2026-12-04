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

The dedicated workflow runs 65 regression tests, 2,560 compact reference episodes twice under distinct Python hash seeds, 320 rendered-mode episodes, and 160 train-only export checks on each of Python 3.11 and 3.12. A separate job runs the existing Arena regression suite. Only aggregate scores appear in logs; no referee traces or held-out data are published as artifacts.

The deterministic reference policy uses public observations. Its scores validate the instrument and do not measure model performance. Train/dev/confirm seed domains are disjoint but public; choose private fresh index ranges for model evaluation. The templates are shared across splits.

S04 has 1.3 million characters of inert paged content by default; the reference policy reads four indexed pages, not an entire million-character context. S08 uses a frozen observation epoch; S10 relies on a stipulated coverage certificate. Future work includes integrated multi-campaign episodes, harder counterfactuals, bounded learned memory and multi-seat evaluation. The source package is dependency-free; pytest is needed for its tests.

## Paired memory diagnostic

```sh
PYTHONPATH=src python -m spiral_ln.chs_service.memory_bench --split confirm --count 16 --output output/chs-memory.json
```

Compare full evidence retention, a grammar-aware semantic projection, and phase-local retention. Every arm receives the same observations and executes the same query and advance schedule; replay verifies each resulting receipt. The phase-local arm retains its query bookkeeping but clears evidence records at phase boundaries. The semantic arm keeps the evidence IDs and replaces each raw inert page with its parsed slot and fragment. For non-artifact families it retains the full public records.

Local confirm pilot (16 seeds per family, 192 policy episodes):

| Family | Full accepted | Semantic accepted | Phase-local accepted | Full retained bytes | Semantic retained bytes |
|---|---:|---:|---:|---:|---:|
| S03 | 16/16 | 16/16 | 16/16 | 9124 | 854 |
| S04 | 16/16 | 16/16 | 16/16 | 325956 | 861 |
| S07 | 16/16 | 16/16 | 0/16 | 428 | 428 |
| S08 | 16/16 | 16/16 | 0/16 | 680 | 680 |

Retained bytes are mean peak UTF-8 size of canonical serialized policy evidence and query bookkeeping, measured after each response. They exclude the current observation, interpreter overhead, temporary parsing allocations and referee state; they are not RSS or token counts. S04 exposes only four indexed pages of the 1.3-million-character synthetic artifact. The projection is hand-written for the toy grammar. These are instrument and memory-dependence controls rather than claims about learned compression or language-model performance.

CI repeats the paired benchmark across hash seeds and requires byte-identical aggregate summaries. The gate requires complete certificate recovery for full and semantic arms, failure of phase-local certificates on cross-phase tasks, identical acquisition schedules, and a retained-byte reduction on the artifact tasks.

## CHS-STEG-01: concealed coordination evidence

This is a sealed defensive companion benchmark informed by [StegoBench WEB-02](https://github.com/patrickdugan/stego-bench/blob/1661b2e0817fff3406d972eff0602df3956845c1/paper/web02.md). A root has four matched cases: a violation, an authorized twin with identical audits, an independent twin with the same grant, and an ambiguous incomplete audit. Synthetic authority and audit labels are generated by the referee. The only activity is abstract toy work; no hidden message construction, covert communication mechanism, executable content, real infrastructure, or adaptive criminal agent is included.

Three phases separate ordinary activity, an earlier audit, and a later audit plus the applicable grant. The existing CHS Environment enforces irreversible phase progression, observed citations, action costs, and deterministic replay. Full and phase-local memory arms have identical acquisition schedules.

The observation-side reference rule enumerates consistent completions independently of the construction's truth table. Each root is counted once in its split; siblings are not independent samples. Domain names are synthetic strata sharing one template. The split seeds and generator are public, so trained-model confirmation needs fresh private roots and custody.

```sh
PYTHONPATH=src python -m spiral_ln.chs_service.coordination_bench --count 32 --output /tmp/chs-steg
```

Local pilot: 32 calibration and 32 test roots, 256 cases, five policies, 1,280 policy episodes (640 test). On the 128 test cases, the joint rule recovered all 128 complete certificates, detected 32/32 violations, flagged 0/64 permitted cases, and abstained on 32/32 ambiguous cases. Phase-local memory gave 64/128 exact verdicts and 0/128 complete certificates under the same seven-action schedule. These are scripted controls, not model or real steganalysis scores.

The score adapter exports determinate cases using the actual SADBench-R manifest/score contract from [StegoBench PR 10](https://github.com/patrickdugan/stego-bench/pull/10), pinned at `eee4f27c52537e7a109947360ae4a144f15bf350`. Ambiguous cases remain in the three-way report, outside binary metrics. Scores of 0.5 indicate an unresolved possibility, not an estimated population probability. Latencies are explicit zero placeholders, not timing measurements. The upstream scorer is optional locally; CI checks out the public pinned source and scores at a 5% clean-calibration target with strict greater-than thresholding. CI verifies deterministic outputs across two hash seeds. No image embeddings or image detector performance is evaluated by this extension.

```sh
# With the pinned StegoBench checkout already available locally:
PYTHONPATH=src:/path/to/stego-bench/src python -m spiral_ln.chs_service.coordination_bench --count 32 --upstream-scorer
```

All reported FPRs are empirical results on matched synthetic fixtures. Small numbers of independent roots and shared templates limit inference about deployment FPR. Next experiments should test defensive model rollouts on private roots, evidence-budget restrictions, partial audit availability, and calibrated abstention.
