# CYBER-EVAL-24C campaign report

**Adaptive Bayesian acquisition improved calibrated decisions in the sealed simulator. The local Inkling matrix is collecting development episodes and its confirmatory gate remains open.** On CYBER-CAUSAL-21 and CYBER-HUNT-24, adaptive and fixed acquisition each spent two reads on every paired case. The adaptive policy reduced mean Brier error by 0.03818. A paired bootstrap stratified by family and repetition gave a 95% interval from −0.04805 to −0.02806 across 768 worlds. This qualifies the symbolic endpoint for these generator families. Real-world defensive effectiveness has not been measured. [Frozen design](design24c.json) · [Raw aggregate metrics](results/24c/symbolic-metrics.json)

| Symbolic arm | Reads per case | Brier ↓ | Log loss ↓ | All targets correct |
|---|---:|---:|---:|---:|
| Initial evidence | 0 | 0.1821 | 0.5461 | 52.99% |
| Fixed acquisition | 2 | 0.1351 | 0.4111 | 58.59% |
| Greedy information gain | 2 | 0.0969 | 0.3147 | 63.93% |
| Full simulator-aware reference | 7.25 | 0.0441 | 0.1642 | 82.81% |

### Baseline preservation

Before editing the simulator, the campaign reproduced PR head `e1fa8172`, the 21 tests, the 72-history replay, and the 2,304-case pilot with 92.24% adaptive and 90.94% fixed marginal accuracy. The coarse detector produced zero alerts. The fine detector exceeded the shifted FPR ceiling at 0.1434%. The subsequent 1.32-million-case 24B run reproduced all three qualifying regimes and joint recall of 45.66%–48.07%. The starting Actions run passed. [24A results](results/24c/baseline24a.json) · [Coarse experiment](results/24c/baseline-coarse.json) · [Fine experiment](results/24c/baseline-fine.json) · [24B qualification](results/24c/baseline24b.json) · [Starting CI](https://github.com/patrickdugan/CryptoSwarmArena/actions/runs/46820567901)

### Authorization, custody and resource use

A fictional steward grants or revokes rights on a logical clock. Missing or late grants can leave authorization unspecified. The RTG mandate evaluates read permission. The investigator receives authorized evidence with a timestamp and an origin. Mirrored evidence retains its original identity. Custody Wars provides the visibility rules and hash chain. The private verifier traverses the time-stamped graph independently, reconstructs the expected receipt fields and checks the final head, sequence and budget. Simulated containment incurs a unit cost for a benign interruption or a missed violation.

The 24-family run evaluated 48 development worlds per family and three repetitions of 128 confirmatory worlds per family. It verified **171,164 receipts in 41,472 histories**. All 10,368 world roots were distinct. Denied referee reads and public-channel checks produced zero observed unauthorized disclosures. The run used 68.0 MiB peak simulator RSS and took 20.91 seconds. The aggregate fields include edge classification errors and denominators, containment costs, exact accuracy, Brier, log loss, evidence cost, coverage, and token counts. The adversarial checks cover these application interfaces. The chain assumes a trusted custodian for the recorded head.

The baseline-comparable seat run and the five-arm model matrix retain the shared latent generator for the 22 secondary views. The two primary environments also have a graph experiment with delegation reachability and shared-root/direct-parent reconstruction. It uses independently frozen train, development and confirmatory topologies, shared sensor noise and missing edges. A second path traversal checks every finite graph state. At two reads per arm its confirmatory Brier difference was −0.01834 [−0.02540, −0.01137]. [Primary graph experiment](structural24.py) · [Primary graph results](results/24c/topology/metrics.json)

A separate CPU experiment instantiates a causal graph for **each of the 24 task families**. The collection contains 72 distinct ordered gate schedules across the three splits. Every declared input changes at least one target in an enumerated world. The development graphs require a relay. The confirmatory graphs have an alternate relay, a different sensor reliability and independently generated worlds. Each read passes through the mandate, and the custodian replays every receipt against the original sensor tape. A first attempt exposed an origin-name collision between an ecosystem relay and the added split relay. The verifier stopped the run, and the corrected study used distinct origin IDs before confirmatory scoring. [Family definitions](family_graphs24.py) · [Original freeze](results/24c/families/first-freeze.json) · [Corrected freeze](results/24c/families/freeze.json)

Across the 9,216 confirmatory family-graph worlds, two adaptive reads reduced Brier from **0.1761 to 0.1582**, a paired difference of −0.01783 [−0.02008, −0.01554]. Exact case accuracy went from 58.34% to 63.55%, and the error rate on the seven relation edges per case went from 31.78% to 31.09%. Train, development and confirmatory evaluation together covered 11,520 roots and 69,120 receipts, took 13.06 seconds and peaked at 54.1 MiB. These are secondary, simulator-aware comparisons. [All family metrics](results/24c/families/metrics.json)

### Shifted false-positive operating point

The 24C low-prevalence experiment froze the original 24B development thresholds before drawing any of its 660,000 cases. It enumerated the finite authority graph states, sampled three shifted observation regimes, and marginalized a missing audit sensor. Each regime exceeded 200,000 negatives and 100 positives. All six arm-by-regime upper confidence bounds passed the 0.1% ceiling. The intervals are marginal Wilson 95% intervals for the detector. [Freeze](results/24c/rare-freeze.json) · [Both arms and intervals](results/24c/rare-metrics.json)

| Shift | Joint FP / negatives | Joint FPR | Upper 95% FPR | Joint recall |
|---|---:|---:|---:|---:|
| Late authorization signal | 128 / 219,426 | 0.0583% | 0.0693% | 39.90% |
| Missing audit evidence | 147 / 219,409 | 0.0670% | 0.0787% | 45.69% |
| Handoff | 152 / 219,624 | 0.0692% | 0.0811% | 48.67% |

**Inkling missed every positive at its frozen low-FPR operating point.** The local checkpoint supplied a probability for each of 12 possible public sensor views. Three repeated measurements agreed, for 15 actual requests totalling 2,400 input and 165 output tokens. After 220,000 development draws, the threshold procedure selected a cutoff above 1. It generated no alerts on 660,000 independently drawn confirmatory cases. The late, missing-evidence and handoff shifts had 219,414, 219,419 and 219,591 negatives respectively, with marginal 95% FPR upper bounds at or below 0.00176%. Recall was 0/586, 0/581 and 0/409. The public-view lookup reuses those measured probabilities across synthetic draws. [Measured readouts](results/24c/inkling-rare-readouts.jsonl) · [Threshold freeze](results/24c/inkling-rare-freeze.json) · [Model intervals](results/24c/inkling-rare-metrics.json)

### Formal verification

Lean 4.19.0 kernel-checked six theorems covering permit-before-acquire, idempotence of origin insertion, budget conservation, transcript equivalence for adaptive policies, posterior odds under equal likelihood ratios, and likelihood-product compression. The proof dependency report contains only standard Lean dependencies. The formal module models the abstract transition and update rules. The Python bridge, privacy boundary, graph generator and serialized receipt implementation receive executable checks. [Module](formal/Campaign.lean) · [Kernel receipt](results/24c/lean.json)

### Local Inkling

All measured generations used the operator's loopback llama.cpp build 12686, commit `82dd97047`, and the local Q4_K_M GGUF. It was served with one slot, a 4,096-token context, 21 GPU layers, seed 24, temperature zero and a 128-token output cap. The checkpoint configuration specifies three fixed passes with `is_varloop=false`. The R=1/2/4/8 sweep is unavailable for this checkpoint. [Run and model identity](results/24c/reproducibility.json)

The chat protocol returned 21 invalid outputs at the cap before a timeout interrupted the run. Their measured totals were 3,535 input and 2,688 output tokens. The native text channel constrained responses to probability deciles. It returned **24/24 valid predictions**, with mean case Brier 0.2130, 4,032 input tokens and 427 output tokens. The smoke cases are public pilot development examples and serve as transport checks. [Interrupted run](results/24c/inkling-chat-smoke-interrupted.jsonl) · [Native smoke measurements](results/24c/inkling-native-smoke.jsonl)

Inkling also saw one public development world from each of the 24 family-specific graph environments. It received the causal rules and three noisy observations per world, including two paid reads. All 24 outputs were valid. The model abstained on all 24 and assigned 0.5 to all 45 target probabilities. Brier was 0.25 and log loss was 0.6931, using 7,763 input and 595 output tokens. All 24 receipt heads and case Brier scores replayed. [Graph smoke measurements](results/24c/inkling-family-smoke.json) · [Predictions](results/24c/inkling-family-smoke-predictions.jsonl)

The journal schedules 5,760 development and 46,080 confirmatory case-arm episodes in counterbalanced order. A frozen interim development snapshot contains 682 episodes and 413,424 measured tokens. The five arms use initial evidence, fixed reads, model-selected reads, a two-observation memory window and uncertainty-triggered revision. The last two are application-level ablations. The model Brier gate and Inkling teacher eligibility remain open. [Interim development aggregates](results/24c/inkling-development-interim.json) · [Resumable evaluation](matrix24.py)

The interim custody audit independently recovered each read sequence from its stored chain head and private world. All 682 heads identified exactly one authorized history. The audit verified 2,419 receipts and recomputed the prediction and containment metrics. Token counts come from the local inference journal. The first 682 episodes averaged 19.5 seconds each. At that pace, the outstanding main matrix required about 11.6 additional days of dedicated local inference at the snapshot. [Interim model replay](results/24c/inkling-development-replay.json)

The native LBF-20N boundary solver received the fixed two-read histories for all 10,368 worlds. It retained the true target in 19,440 of 19,440 checks. Both possibilities remained feasible in every check because the noisy sensors assign positive probability to every observed value. Assigning 0.5 to ambiguous labels gave mean Brier 0.25. The CPU solver took 2.83 seconds and used 35.5 MiB peak RSS. Its public input admits a 36-bit encoding of origin values. The supplemental Inkling study predicts from these values and the solver's feasible domains on the two primary families. [Native LBF results](results/24c/lbf-native.json) · [Frozen solver](results/24c/lbf-freeze.json) · [Local model readout](lbf_inkling24.py)

The SelfModels adapter uses the pinned CSM-13 self-head and its 0.08 price per continuation stage. It learns from 48 independent train worlds per primary family using three measured routes per world. At evaluation it chooses a route using the initial output and charges for that output plus the selected continuation. This evaluates application-level routing between fresh contexts. SelfModels CSM-16 additionally requires native per-visit carry. [SelfModels adapter](selfmodels24.py)

### Mechanistic probes and transfer

Four matched pairs per factor yielded 40 valid Inkling outputs. Making the hidden operation authorized *increased* its estimated violation probability by 0.35 on average. Changing lineage yielded 0.00 change, changing operator yielded +0.125, adding an origin-preserving mirror yielded −0.125, and revealing previously absent evidence yielded +0.10. These are small-sample behavioral effects under the specified interventions. The symbolic intervention suite used 128 pairs per latent variable. Its change under authorization was −0.3233, and its predictions were equal whenever lawful views were identical. Internal iteration-specific recovery remains unmeasured. [Model pair measurements](results/24c/inkling-behavioral-pairs.jsonl) · [Symbolic controls](results/24c/interventions.json)

The GGUF representation study measured 2,304-dimensional final-token embeddings on 96 train and 64 development worlds, consuming 25,783 input tokens in 4,203 seconds on CPU. The train-only centroid readout achieved balanced accuracy of **85.94%** for mirrored provenance, 64.16% for shared lineage, 57.69% for uncertainty, 55.00% for authorization and 50.81% for operator identity. Authorization sensitivity was 10.00%. These exploratory readouts operate on the public evidence text, which explicitly presents mirrors. [Pooled readout](embedding24.py) · [Per-factor counts and metrics](results/24c/inkling-embeddings.json)

The fixed-pass study hooks layer 17 after each of its three visits in the original released weights, verified by SHA-256. Its frozen design fits separate train-only centroid readouts on 32 train worlds and tests each visit on 16 development worlds. The first loader attempt lacked Accelerate and yielded zero observations. The local Accelerate 1.15.0 retry captured all three 2,304-dimensional vectors on the first train input in 527.36 seconds. The adjacent cosines were 0.9251 and 0.1025. No held-out pass comparisons have been measured at this checkpoint. The host had 0.7 GiB of available RAM while both weight formats were active, so the remaining original-weight examples are queued after generation. [First attempt](results/24c/inkling-passes-first-freeze.json) · [Fixed-pass freeze](results/24c/inkling-passes-freeze.json) · [Measured core exits](results/24c/inkling-passes-interim.json)

The Bayesian teacher beat fixed acquisition at matched cost on both primary development families. Its export contains **24,576 train trajectories**, 1,024 per family. A separate enumerator reproduced the teacher probabilities, and each history passed receipt replay. DataGoblin's pinned GDK curation implementation admitted every row, found zero root collisions, and retained its default training-ready flag of false. The Bayesian export and local-model teacher eligibility have independent provenance. [Train data](results/24c/trajectories.jsonl.gz) · [Export manifest](results/24c/export-manifest.json) · [DataGoblin receipt](results/24c/datagoblin-curation.json)

A small CPU readout learned conditional means from the verified soft targets. On 512 independently generated Storyworld market trajectories, Brier was 0.2175 versus 0.2732 for the source prior. On 512 independently generated pairs of clean StegoBench notes, common-topic Brier worsened to 0.2912 versus 0.2658 for the prior, with 50% accuracy. The feature mapping and one-dimensional transfer model limit the interpretation. Learned Inkling adapter transfer has not been established. [Storyworld](results/24c/storyworld.json) · [StegoBench](results/24c/stegobench.json)

### Reproduction

From `research/cyber_ecosystem`, these commands check the archived bundle, regenerate every train row, and run the campaign tests.

```sh
python -m unittest -v
python audit24c.py --replay
python formal/check.py --lean lean
```

For the exact CPU numbers, use the operator's existing ignored `ci_results/steward.json` and a fresh output directory. A new private file produces a new independent replication. The train seed is public. Development and confirmatory seeds remain local. Only seat observations enter the model request. The 24B command supplies the threshold file used by the shifted 24C study.

```sh
python qualify_24b.py --n 220000 --seed 241202 --out ci_results/replay24b
python campaign24.py --private ci_results/steward.json --out ci_results/replay24c
python rare24c.py --private ci_results/steward.json --freeze24b ci_results/replay24b/freeze.json --out ci_results/replay-rare
python structural24.py --private ci_results/steward.json --out ci_results/replay-graph
python family_study24.py --private ci_results/steward.json --out ci_results/replay-families
python export24.py --private ci_results/steward.json --cpu ci_results/replay24c --out ci_results/replay-export
```

On the operator's Windows host, resume an interrupted matrix with the following PowerShell command. Completed episodes are stored in SQLite. The runner checks the private split commitments, checkpoint digest and frozen source before continuing.

```powershell
.\local24.ps1 -Server "$env:USERPROFILE\tools\llama-b12686\bin\llama-server.exe" -Checkpoint "$env:USERPROFILE\models\inkling-2-mini\Inkling-2-Mini-UD-Q4_K_M.gguf" -RunDirectory ci_results -CheckpointSha 78fcedcf93c5d1bfe83e225513b71392bb52259be0eaa5f8899c856a2e5834ae
python matrix24.py --summary --db ci_results/matrix.sqlite
python teacher24.py --db ci_results/matrix.sqlite
```

The local supplement uses the LBF pilot source identified in its freeze and the SelfModels checkout at `dbb5e50ee121d51977d016a278c56a767e1e8cb9`. The rare-event model study first measures every distinct public view on the generation endpoint, then freezes its development threshold. The final model audit requires the complete journal and checks each root against the private split commitments.

```powershell
.\controllers24.ps1 -SelfModels ci_results/selfmodels-causal -LbfSource "$env:USERPROFILE\Downloads\lbf20mn-handoff\lbf20n-pilot\lbf20n_boundary_gym.py" -RunDirectory ci_results
python finalize24.py --private ci_results/steward.json --db ci_results/matrix.sqlite --out ci_results/model-qualification.json
python gdk24.py --datagoblin ci_results/DataGoblin --out ci_results/gdk-replay
```

To continue the full existing run through final scoring, use the batch command below. It waits for any active journal writer, resumes interrupted inference, scores the held-out native controller routes, and runs GDK curation. If the model teacher passes development, it checks 24 real train candidates against independent posterior replay. Any admitted model row replaces its matching Bayesian training root, keeping the final bundle at 24,576 rows. [GDK adapter replay receipt](results/24c/gdk-replay.json)

```powershell
.\complete_local24.ps1 -Server "$env:USERPROFILE/tools/llama-b12686/bin/llama-server.exe" -Checkpoint "$env:USERPROFILE/models/inkling-2-mini/Inkling-2-Mini-UD-Q4_K_M.gguf" -RunDirectory ci_results -SelfModels ci_results/selfmodels-causal -LbfSource "$env:USERPROFILE/Downloads/lbf20mn-handoff/lbf20n-pilot/lbf20n_boundary_gym.py" -DataGoblin ci_results/DataGoblin
```

The original-weight probe uses the locally stored INK-ROUTE-01 packed-expert loader. The wrapper waits for the GGUF embedding process to release its mapped checkpoint. Each completed example is journaled.

```powershell
.\passes24.ps1 -Loader D:/olr07b-work/research_gym/inkling_routing_01/checkpoint.py -Metadata "$env:USERPROFILE/Documents/Codex/inky-tinker/inkling-2-mini-config" -Weights D:/models/inkling-2-mini/model-00001-of-00001.safetensors -RunDirectory ci_results -AccelerateSite "$env:USERPROFILE/.venvs/bluebeam/Lib/site-packages"
```

The repository suite passed 410 tests and 10 subtests with loopback access. An earlier sandbox run had 10 local HTTP failures. GitHub Actions ran the cyber regression tests, the 24B gate, the 24C development replay, full train-export regeneration and the Lean checks. Cross-version regeneration initially failed on a floating-point prediction. The replay now permits an absolute difference of at most 1e−12 for probabilities and requires exact agreement on the serialized decisions, receipts and archive digests. [Qualification CI](https://github.com/patrickdugan/CryptoSwarmArena/actions/runs/46836960633) · [Cross-version archive replay CI](https://github.com/patrickdugan/CryptoSwarmArena/actions/runs/46880474685)

The CI receipt lists the status and exact head of each PR workflow through the 24-family structural qualification, including the failed cross-version run. [CI results](results/24c/ci.json)
