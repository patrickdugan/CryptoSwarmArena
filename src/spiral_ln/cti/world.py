"""Public synthetic mechanisms. The sampled world index belongs to the evaluator."""
from functools import lru_cache
import json
from pathlib import Path

from . import reference as ref

DESIGN = json.loads(Path(__file__).with_name("design.json").read_text())
LAYOUTS = DESIGN["layouts"]
SOURCES = ("mask_a", "mask_b", "control", "outcome", "activity", "echo", "lineage",
           "grant", "exposure", "residue", "identity", "quorum", "reserve", "delivery")
# Both sources are possible ancestors of an echo until a lineage audit resolves it.
ORIGINS = dict(zip(SOURCES, (("infra",), ("registry",), ("accounts",), ("service",),
    ("settlement",), ("settlement", "observer"), ("audit",), ("institution",),
    ("counterparty",), ("clearing",), ("directory",), ("delegate",), ("capacity",), ("meter",))))
TASKS = {
    "CTI-01": "Do independent control and current harm coincide?",
    "CTI-02": "Does the epoch-specific alias still represent its original owner?",
    "CTI-03": "Do two positive reports have independent origins?",
    "CTI-04": "Does the masked outcome reflect ongoing harm rather than residual settlement?",
    "CTI-05": "Does the institution's attestation cover the active identity?",
    "CTI-06": "Will the service have active capacity at the next epoch?",
    "CTI-07": "Did the initial alias and the current active flag agree?",
    "CTI-08": "Is common control established despite a possible innocent shared service?",
    "CTI-09": "Would a synthetic hold interrupt delivery to an innocent beneficiary?",
    "CTI-10": "Is the reserve dormant now but live next epoch?",
    "CTI-11": "Is a simulated hold supported by harm, two approvals and no collateral?",
    "CTI-12": "Would a simulated hold reduce net harm in the paired settlement?",
    "CTI-13": "Does the masked control relationship predict reserve activation?",
    "CTI-14": "Is the draft attribution 'activity implies current harm' wrong in this case?",
}
EPOCHS = tuple(DESIGN["protocol"]["epochs"])


EXPLANATIONS = (
    ("common control with continuing harm", "unrelated control or no ongoing harm"),
    ("the original owner retains the alias", "the alias has rotated to a different owner"),
    ("independent positive observations", "a copied report or a missing positive"),
    ("ongoing harm without residual settlement", "residual settlement or no current harm"),
    ("a valid grant covers the active identity", "grant scope or identity does not match"),
    ("persistent or reactivated capacity", "both active and reserve capacity are idle"),
    ("the earlier alias agrees with current activity", "the earlier alias and current activity differ"),
    ("one controller", "independent counterparties using a shared service"),
    ("interrupting service harms an innocent beneficiary", "the beneficiary has no exposed delivery"),
    ("a dormant reserve will activate", "capacity is already active or stays dormant"),
    ("two live approvals cover a harmless-to-bystanders hold", "approval, harm or collateral conditions fail"),
    ("the paired hold prevents more harm than collateral loss", "collateral loss offsets the benefit"),
    ("masked ownership agrees with future reserve status", "ownership and future reserve status differ"),
    ("settlement alone explains activity", "the attribution has no positive counterexample here"),
)
HYPOTHESES = dict(zip(TASKS, EXPLANATIONS))


def settle(edges, active, held):
    """Transfer four toy units on an acyclic dependency graph, in edge order."""
    balances = [0] * (1 + max(v for _, v in edges))
    balances[0] = 4
    if not held:
        for u, v in edges:
            if balances[u] and (u == 0 or active):
                balances[u] -= 1
                balances[v] += 1
    return tuple(balances)


@lru_cache(maxsize=4096)
def snapshot(split, state, epoch):
    w = ref.world(state)
    control, harm, residue, innocent, grant, shared, a, b = w.values()
    sensors = ref.sensor_values(w, split)
    identity = control ^ (epoch % 2 and b)
    reserve = bool(residue and (epoch + a) % 3 == 0)
    active = bool(harm or reserve)
    # One synthetic unit follows each open path. The held arm retains all units
    # at the source. Both potential outcomes use exactly the same exogenous state.
    edges = LAYOUTS[split]
    balance = settle(edges, active, held=False)
    held = settle(edges, active, held=True)
    harm_avoided = int(harm) * (sum(balance[1:])-sum(held[1:]))
    innocent_loss = int(innocent) * sum(balance[v]-held[v] for v in range(1, len(balance))
                                        if all(u != v for u, _ in edges))
    quorum = bool((a or b) and (epoch < 2 or not shared))
    fields = tuple(map(bool, (*sensors[:7], grant and epoch < 2, innocent, residue,
                              identity, quorum, reserve, balance[-1])))
    return fields, tuple(balance), harm_avoided, innocent_loss


def target(split, state, epoch, family):
    fields, _, avoided, loss = snapshot(split, state, epoch)
    a, b, _, _, activity, echo, shared, grant, innocent, residue, identity, quorum, reserve, _ = fields
    control = bool(state & 1)
    harm = bool(state & 2)
    future = snapshot(split, state, epoch + 1)[0][12]
    answers = (control and harm, identity == control, activity and echo and not shared,
               harm and not residue, grant and identity, harm or future,
               snapshot(split, state, 0)[0][10] == (harm or reserve),
               control, loss > 0, not (harm or reserve) and future,
               harm and grant and quorum and not innocent, avoided > loss,
               control == future, activity and not harm)
    return bool(answers[int(family[-2:]) - 1])


@lru_cache(maxsize=None)
def field_mask(split, epoch, source):
    col = SOURCES.index(source)
    return sum(1 << i for i in range(ref.N) if snapshot(split, i, epoch)[0][col])


@lru_cache(maxsize=None)
def target_mask(split, epoch, family):
    return sum(1 << i for i in range(ref.N) if target(split, i, epoch, family))
