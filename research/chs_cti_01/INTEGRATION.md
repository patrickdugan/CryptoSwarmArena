# Running CHS-CTI-01

Install the repository with `python -m pip install -e '.[test]'`. The package registers the environment under the `spiral_ln.environments` entry-point group. The integration introduced this group because the source checkout had specialized scenario builders and a Custody Wars session registry, but no common environment factory registry.

```python
from importlib.metadata import entry_points

factory, = entry_points(group="spiral_ln.environments", name="CHS-CTI-01")
gym = factory.load()(family="CTI-13", memory=4, budget=12)
view = gym.reset(seed=17, split="train")
view, _, _, _ = gym.step({"type": "query", "expr": ["xor", ["read", "mask_a", 0],
                                                      ["read", "control", 0]]})
gym.focus("CTI-02")
gym.step({"type": "advance"})
saved_case = gym.checkpoint()
restored = factory.load().restore(saved_case)
assert restored.observation() == gym.observation()
```

The evaluator owns the case seed, latent world, truth tables, private checkpoint and full ledger. Use the JSON-lines policy interface for model experiments. A case keeps its logical clock, four synthetic settlement units, query budget and evidence history when focus moves among the fourteen catalog questions. The three epochs support expiring grants, rotating aliases, dormant capacity and paired simulated outcomes. Each world has eight binary factors inherited from the pilot. A four-unit ledger routes deterministic deliveries through a dependency graph. The paired hold retains all four units at the source. A delivery to an innocent beneficiary counts toward collateral loss. Residual settlement can produce activity without ongoing harm. The observation channel for the second activity report may copy the first. Its listed origins are possibilities until a lineage audit resolves the ambiguity.

## Evidence and decisions

A read takes a source and an epoch. A binary expression combines two expressions with `and`, `or` or `xor`. A query may have up to three distinct source-time leaves. The ordinary price is one plus the leaf count. Duplicate queries and future reads fail before any charge. Each receipt records its normalized expression, value, cost, possible origins, issue epoch and previous receipt digest. Checkpoint restore replays actions and focus changes. Hashes support reproducibility and corruption detection. They do not authenticate an external party.

An agent may log a falsifiable hypothesis with `{"type":"hypothesize","left":AST,"right":AST,"p":0.75}`. This predicts agreement of the two expressions. A later action can revise the probability. Hypothesis logging returns no truth feedback. Published policy results score the probability against the realized relationship. A probability of zero or one requires entailment for a categorical claim.

Submissions supply the task, current epoch, probability, signed assertion or abstention, decision and cited receipt IDs. The proof check enumerates compatible states using only those retained receipts. A stale epoch, wrong task or foreign citation invalidates the proof. An older observation can still support a present inference when all compatible temporal histories agree. The simulated hold requires harm, an unexpired institutional grant, a second approval and absence of innocent exposure. The evaluator withholds unsupported signed claims and sends denied holds to review.

## CPU campaign and export

The preregistration fixes three structural layouts, sixteen seed indices per split, fourteen families, a budget of twelve, memory capacities of one and four receipts and the policy arms. Training and development use a chain and a fork. Confirmation uses a diamond with two source-to-sink paths. The layouts are non-isomorphic even under node renaming. The pilot's masked observation equations also vary across splits. The public deterministic design supports reproduction. Anyone with evaluator code can regenerate the holdout.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 CUDA_VISIBLE_DEVICES='' MPLBACKEND=Agg
ulimit -v 6291456
(cd research/chs_cti_01 && python -m unittest -v && python benchmark.py --episodes 128)
python -m pytest tests/ -q
python -m spiral_ln.cti.campaign --out output/cti
git clone https://github.com/MoralityLabAI/DataGoblin /tmp/cti-datagoblin
git -C /tmp/cti-datagoblin checkout 1661b14bd63d2ce47db8d912b24407343a7c22b1
python /tmp/cti-datagoblin/src/datagoblin/hillclimb/curate.py --inputs output/cti/trajectories.jsonl --out output/cti/curated --max-per-root 16
python research/chs_cti_01/check_campaign.py output/cti
```

Use a fresh curation output directory for each run. The workflow runs the suite and campaign inside one CPU-only container with an aggregate 6 GiB cgroup cap and no additional swap. The local campaign also sets a 6 GiB process address-space limit. Reported peak RSS is the campaign process high-water mark on Linux.

Each arm gets one acquisition opportunity before the clock advances to epoch one. Fixed follows a source order. Greedy scores generated expressions by expected reduction in binary target entropy per cost. The generator considers single reads, all pairs of available leaves under three operators, and nested triples under XOR. Lookahead searches the same first-action set and scores contingent second queries for the eight highest-ranked first actions. It is a beam heuristic. The trained CPU supervisor uses a 24-dimensional weight-tied latent array, two recurrent updates and a masked action head. It learns the greedy teacher's AST and stop choices on train-only public receipt arrays. All four CPU arms use the exact evidence readout at submission. Their accuracy measures evidence selection plus an oracle readout. A one-receipt run evicts evidence from working memory while preserving it in the private audit ledger.

Discovery bits sum the expected target-entropy reduction of acquired queries. A useful novel expression must have positive information gain and differ from every available single read and its complement on the currently compatible worlds. Novelty is local to the synthetic case. The CTI-13 grammar and price ablations isolate single reads and undiscounted composite pricing. Candidate counts measure planner or supervisor work per episode. Wall time includes the implementation cost of search, verification and caching. The curator admits train-only trajectories with observations, exact relationship probabilities, signed conclusions, competing explanations, revisions and provenance. Scalar replay verifies each emitted query and analyst update independently of the packed-mask implementation using the same public world equations.

## Subsequent model runs

The single-pass and looped-transformer policies accept an approved local Inkling-2-Mini worker over standard input and output. Start `python -m spiral_ln.cti.model --arm looped_transformer --family CTI-13 --seed 0 --split dev` from a local controller. Read one JSON object per line from stdout. For a request, run the checkpoint on the supplied observation and instructions, then write a JSON response with `model`, `action`, `input_tokens`, `output_tokens` and `transformer_passes` to stdin. A final object with `evaluation` ends the episode.

Both arms receive the same charged initial report, the same evidence budget and a total decode budget of 512 output tokens. Single-pass issues one terminal decision. The recurrent arm may acquire evidence, revise a hypothesis and stop early over at most four calls. Its worker must implement two weight-tied transformer passes per call and report the executed depth. The harness checks the returned checkpoint, depth and usage. Actual backend execution remains the worker's responsibility. Model-facing receipts have local handles and omit case hashes. The CPU suite tests the protocol with a mock worker. Model qualification requires an approved local worker, and distillation is a separate run.
