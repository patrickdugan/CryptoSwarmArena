# CYBER-EVAL-24B-A: public synthetic qualification replay

Follow-up to the exploratory rare-event detector that exceeded 0.1% FPR under shift. The nominal scorer is unchanged. Choose the maximum of the three development-only thresholds, each constrained by a 0.075% point target and a marginal Wilson 95% upper bound of 0.1%. Freeze before evaluation. All regimes and seed 241202 are public; these are independent draws from known generator structures, not a blinded or real-world result.

Six regimes of 220,000 draws each: 1,320,000 total. Both detector arms see paired cases. Local runtime 7.04 s, peak RSS 250152 KiB, Python standard library. 21/21 unit tests passed, including independent receipt replay on 72 generated histories, altered-value and rehashed-tampering rejection, origin deduplication and denial rejection.

| Regime | Arm | TP | FP | TN | FN | Recall | FPR | Marginal 95% FPR upper |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| held1 | policy | 108 | 87 | 219304 | 501 | 17.734% | 0.03966% | 0.04891% |
| held1 | joint | 282 | 127 | 219264 | 327 | 46.305% | 0.05789% | 0.06886% |
| held2 | policy | 118 | 111 | 219267 | 504 | 18.971% | 0.05060% | 0.06092% |
| held2 | joint | 284 | 163 | 219215 | 338 | 45.659% | 0.07430% | 0.08661% |
| held3 | policy | 68 | 108 | 219478 | 346 | 16.425% | 0.04918% | 0.05937% |
| held3 | joint | 199 | 140 | 219446 | 215 | 48.068% | 0.06376% | 0.07522% |

Both arms passed the prescribed synthetic support and FPR gates in all three evaluation regimes. Frozen thresholds: policy 0.41826606859723336, joint 0.41253275677784634.

Reproduce from this directory:

```sh
python -m unittest -v
python qualify_24b.py --n 220000 --seed 241202 --out results/24b
```

The local generated freeze and qualification JSON Git blob hashes were f50b48e9f72a4357a2f2cbb1e09b32330660c381 and 98963f22e5b50cdece39f85f58c9f03281a1787b respectively. The JSON can be regenerated with the commands above; this report preserves aggregate outcomes. Floating point implementation differences may affect byte-level reproducibility.

The typed receipt module independently replays accepted Session queries against private synthetic case data. Its hash chain is an integrity witness, not a signature, trusted timestamp or completeness guarantee. Denied attempts remain a separate counter; the verifier is not a sandbox. Integration with the arena mandate kernel, full graph tasks, blind split custody, Lean proof checks and local Inkling-2-Mini model runs remain outstanding. There are no model performance claims.
