# SPARK-ATTR-01: shared-tool attribution

SparkRAT motivates a sealed forensic extension to the Arena's native
Mulder/Scully casebook. Public reports describe adoption of the same
open-source family across distinct incidents. SentinelLabs explicitly
distinguished DragonSpark from separately reported activity.

Sources (research context only):
- SentinelLabs, 2023-01-24: https://www.sentinelone.com/labs/dragonspark-attacks-evade-detection-with-sparkrat-and-golang-source-code-interpretation/
- F5 Labs, 2025-08-06: https://www.f5.com/labs/articles/sparkrat-exploiting-architectural-weaknesses-in-open-source-offensive-tools

The 12 hand-authored fictional cases distinguish software lineage, hosting,
and same-controller evidence. They cover common-tool collisions, duplicated
provenance, different event times, qualified conflicts, refutation, revocation,
collection cutoff, query budgets and weak payment correlations. Verified
control means a scoped synthetic relationship; it says nothing about malicious
intent or a real actor. No actual malware, network access, real indicators,
identities, protocol emulation or operational instructions are included.

Run:
```sh
PYTHONPATH=src python -m spiral_ln.forensic_sparkrat
PYTHONPATH=src python -m unittest discover -s tests -p 'test_forensic_sparkrat.py' -v
```

The reviewer consumes only broker-admitted evidence. The evaluator scores
against separate truth after reports are frozen. The naive baseline accepts
every positive claim. Report exact contract recovery and TP/FP/FN separately
from model capability. Three true controller relationships deliberately lack
sufficient admissible evidence, so abstention is correct for the contract
even though raw truth recall decreases. This is a small instrument regression,
not a trained-model benchmark or evidence of real-world detection accuracy.

Future evaluation: hold out case structures and anonymize identifiers before
giving only broker observations to an agent; measure source-query cost,
false attribution, supported-relation recall, and justified abstention.
