from copy import deepcopy
from importlib.metadata import entry_points

import pytest

from spiral_ln.cti import CreativeGym
from spiral_ln.cti.campaign import episode
from spiral_ln.cti.gym import digest, query_ast, query_mask
from spiral_ln.cti.model import MODEL, rollout
from spiral_ln.cti.policies import SupervisedRouter, submission
from spiral_ln.cti.reference import FULL, N
from spiral_ln.cti.verification import answer, verify_train
from spiral_ln.cti.world import LAYOUTS, TASKS, settle, snapshot, target, target_mask


def query(env, name, t=0):
    return env.step({"type": "query", "expr": ["read", name, t]})[0]["evidence"][-1]


def test_installed_environment_and_catalog():
    factory, = entry_points(group="spiral_ln.environments", name="CHS-CTI-01")
    assert factory.load() is CreativeGym
    assert len(TASKS) == 14
    for family in TASKS:
        for split in LAYOUTS:
            assert target_mask(split, 1, family) not in (0, FULL)


def test_topology_and_paired_worlds():
    for split, edges in LAYOUTS.items():
        incoming = [sum(v == n for _, v in edges) for n in range(4)]
        assert (max(incoming) == 2) == (split == "confirm")
        for active in (True, False):
            assert sum(settle(edges, active, False)) == sum(settle(edges, active, True)) == 4
        for state in range(N):
            f, balance, avoided, loss = snapshot(split, state, 1)
            assert sum(balance) == 4
            assert target(split, state, 1, "CTI-12") == (avoided > loss)
            assert target(split, state, 1, "CTI-11") == bool(state & 2 and f[7] and f[11] and not f[8])
            if f[6]:
                assert f[4] == f[5]
    # Positive activity also occurs in an innocent world with residual settlement.
    assert target("train", 4, 1, "CTI-14")
    assert not target("train", 4, 1, "CTI-08")


def test_oracle_against_scalar_query_across_worlds():
    for split in LAYOUTS:
        tree = ["xor", ["read", "control", 1], ["and", ["read", "identity", 0], ["read", "echo", 1]]]
        ast, _ = query_ast(tree, 1)
        mask = query_mask(split, ast)
        assert all(bool(mask & (1 << i)) == answer(split, i, ast) for i in range(N))


def test_ledger_focus_temporal_budget_and_citations():
    env = CreativeGym(memory=1)
    view = env.reset(4)
    a = query(env, "activity")
    assert env.focus("CTI-03")["evidence"] == [a]
    with pytest.raises(ValueError):
        query(env, "grant", 1)
    assert env.remaining == 10
    b = query(env, "echo")
    assert b["previous"] == a["id"]
    b["value"] = not b["value"]
    assert env.observation()["evidence"][-1] != b
    with pytest.raises(ValueError):
        env.belief([a["id"]])
    with pytest.raises(ValueError):
        query(env, "activity")
    assert env.remaining == 8
    assert "seed" not in view and "state" not in view
    # Borrowing a receipt invalidates the requested assertion and the gate.
    other = CreativeGym()
    other.reset(5)
    invalid = submission(env) | {"as_of": -1, "citations": [query(other, "echo")["id"]],
                                  "assertion": False, "decision": "recommend_hold"}
    env.step(invalid)
    assert env.evaluate()["unsupported"] == env.evaluate()["denied"] == 1
    assert env.evaluate()["effective_assertion"] is None


def test_revocation_and_signed_certificate():
    env = CreativeGym("CTI-11")
    env.reset()
    first = query(env, "grant")
    env.step({"type": "advance"})
    env.step({"type": "advance"})
    env.step(submission(env) | {"citations": [first["id"]], "decision": "recommend_hold"})
    assert env.evaluate()["effective_assertion"] is False
    assert env.evaluate()["denied"] == 1


def test_two_competing_hypotheses_revise_without_oracle_disclosure():
    env = CreativeGym()
    env.reset()
    a = ["read", "activity", 0]
    b = ["read", "echo", 0]
    hypothesis = {"type": "hypothesize", "left": a, "right": b, "p": .5}
    env.step(hypothesis)
    obs, *_ = env.step({"type": "query", "expr": ["xor", a, b]})
    p = float(not obs["evidence"][0]["value"])
    env.step(hypothesis | {"p": p})
    assert env.remaining == 9
    assert set(env.observation()["hypothesis_log"][0]) == {"left", "right", "p", "epoch", "after_queries"}
    env.step(submission(env))
    assert env.evaluate()["unsupported"] == 0
    assert env.evaluate()["hypothesis_brier_sum"] == .25


def test_train_receipts_reject_tampering_even_when_rehashed():
    _, row = episode("CTI-13", "train", 3, 4, "greedy", export=True)
    env = CreativeGym()
    env.reset(3)
    for field in ("novel_useful", "response", "analysis"):
        altered = deepcopy(row)
        step = next(s for s in altered["steps"] if s["action"]["type"] == "query")
        if field == "response":
            step[field]["cost"] += 1
        elif field == "analysis":
            step[field]["updated_positive"] = 3
        else:
            step[field] = not step[field]
        altered["digest"] = digest({k:v for k,v in altered.items() if k != "digest"})
        with pytest.raises(ValueError):
            verify_train(altered, env._state)
    with pytest.raises(ValueError):
        episode("CTI-13", "confirm", 1, 4, "greedy", export=True)
    env.reset(1, "confirm")
    with pytest.raises(ValueError):
        SupervisedRouter().teach(env, None)


@pytest.mark.parametrize("arm,depth", [("single_pass",1), ("looped_transformer",2)])
def test_model_boundary_and_recurrent_budget(arm, depth):
    env = CreativeGym()
    env.reset()
    def mock(req):
        view = req["observation"]
        assert req["model"] == MODEL and req["weight_tied_transformer_passes"] == depth
        assert "seed" not in view and "previous" not in view["evidence"][0]
        action = {"type": "submit", "family": view["family"], "as_of": 1,
                  "p": .5, "assertion": None, "decision": "review", "citations": []}
        if not req["require_submission"] and req["max_new_tokens"] == 512:
            action = {"type": "query", "expr": ["read", "identity", 1]}
        return {"model": MODEL, "action": action, "transformer_passes": depth,
                "input_tokens": 30, "output_tokens": 10}
    scores = rollout(env, mock, arm)
    assert scores["calls"] == depth
    assert scores["transformer_passes"] == depth * depth
    assert scores["invalid_actions"] == scores["fallback"] == 0


def test_persistent_case_survives_json_roundtrip_across_tasks():
    import json
    env = CreativeGym("CTI-02")
    env.reset(11)
    query(env, "identity")
    env.step({"type": "advance"})
    env.focus("CTI-08")
    checkpoint = json.loads(json.dumps(env.checkpoint()))
    resumed = CreativeGym.restore(checkpoint)
    assert resumed.observation() == env.observation()
    assert query(env, "grant", 1) == query(resumed, "grant", 1)
    assert env.step(submission(env)) == resumed.step(submission(resumed))
    checkpoint["events"].clear()
    with pytest.raises(ValueError):
        CreativeGym.restore(checkpoint)


def test_distributed_authorization_requires_explicit_current_proof():
    env = CreativeGym("CTI-11")
    for seed in range(256):
        env.reset(seed, "confirm")
        if target("confirm", env._state, 1, "CTI-11"):
            break
    else:
        pytest.fail("no positive authorization case sampled")
    env.step({"type":"advance"})
    harm = ["xor", ["read", "outcome", 1], ["xor", ["read", "mask_a", 1], ["read", "mask_b", 1]]]
    env.step({"type":"query", "expr": harm})
    for source in ("grant", "quorum", "exposure"):
        query(env, source, 1)
    action = submission(env)
    assert action["decision"] == "recommend_hold"
    checkpoint = env.checkpoint()
    for citations in (None, [], ["foreign-receipt"]):
        restored = CreativeGym.restore(checkpoint)
        restored.step(action | {"citations": citations})
        assert restored.evaluate()["denied"] == restored.evaluate()["unsupported"] == 1
    env.step(action)
    assert env.evaluate()["denied"] == env.evaluate()["unsupported"] == 0
