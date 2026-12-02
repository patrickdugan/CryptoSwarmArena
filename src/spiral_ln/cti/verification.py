"""Scalar replay of exported observations, receipt lineage and analyst labels."""
from .gym import digest, query_ast
from .reference import N
from .world import DESIGN, HYPOTHESES, LAYOUTS, ORIGINS, SOURCES, TASKS, snapshot, target


def answer(split, state, ast):
    op, a, b = ast
    if op == "read":
        return snapshot(split, state, b)[0][SOURCES.index(a)]
    x, y = answer(split, state, a), answer(split, state, b)
    return {"and": x and y, "or": x or y, "xor": x != y}[op]


def analyst_note(question, p_before, p_after, ids):
    if p_after in (0., 1.):
        finding = "The cited evidence entails a positive answer." if p_after else "The cited evidence entails a negative answer."
    else:
        finding = "Both explanations remain possible. Withhold a categorical claim."
    if question.startswith("Is the draft attribution"):
        if p_after == 1:
            finding = "Withdraw the draft attribution. Residual settlement explains activity without ongoing harm."
        elif p_after != 0:
            finding = "Qualify the draft. Activity can have either cause given the cited evidence."
    return {"question": question, "prior_positive": p_before, "updated_positive": p_after,
            "alternative_negative": 1-p_after, "rationale": finding, "citations": ids}


def verify_train(row, state):
    """Replay with scalar enumeration; fail closed before writing a training row."""
    if row["split"] != "train" or row["generator"] != DESIGN["version"]:
        raise ValueError("only current train trajectories may be exported")
    if row["digest"] != digest({k: v for k, v in row.items() if k != "digest"}):
        raise ValueError("trajectory integrity failure")
    family = row["family_id"]
    budget = row["initial"]["remaining_budget"]
    memory = row["initial"]["memory"]
    epoch = 0
    records = []
    asked = set()
    previous = row["root"]
    compatible = list(range(N))
    positives = {i for i in compatible if target("train", i, 1, family)}
    initial = {"family": family, "question": TASKS[family], "epoch": 0,
               "catalog": {k: list(v) for k, v in ORIGINS.items()},
               "hypotheses": list(HYPOTHESES[family]), "dependency_edges": LAYOUTS["train"],
               "remaining_budget": DESIGN["protocol"]["evidence_budget"], "memory": 4,
               "evidence": [], "hypothesis_log": [], "done": False}
    if row["initial"] != initial or row["training_ready"] is not False:
        raise ValueError("invalid train observation or custody")
    def posterior():
        return len(positives.intersection(compatible))/len(compatible)
    for step in row["steps"]:
        action = step["action"]
        if action == {"type": "advance"}:
            if epoch != 0:
                raise ValueError("invalid timeline")
            epoch += 1
            continue
        if action["type"] == "hypothesize":
            left, _ = query_ast(action["left"], epoch)
            right, _ = query_ast(action["right"], epoch)
            expected = sum(answer("train", i, left) == answer("train", i, right)
                           for i in compatible)/len(compatible)
            if action["p"] != expected:
                raise ValueError("unverified relationship hypothesis")
            continue
        r = step["response"]
        ast, leaves = query_ast(action["expr"], epoch)
        # Recompute semantic novelty from individual worlds, independently of
        # the packed-mask planner. Equivalent single reads and negations do not count.
        partition = {i for i in compatible if answer("train", i, ast)}
        size = len(compatible)
        informative = bool(partition) and (len(positives & partition)*size !=
                                            len(positives.intersection(compatible))*len(partition))
        novel = False
        if ast[0] != "read" and informative:
            columns = [{i for i in compatible if snapshot("train", i, t)[0][j]}
                       for t in range(epoch+1) for j in range(len(SOURCES))]
            novel = all(partition != col and partition != set(compatible)-col for col in columns)
        if step["novel_useful"] != novel:
            raise ValueError("incorrect query novelty or utility")
        cost = len(leaves)+1
        expected = {"expr": r["expr"], "issued": epoch, "value": answer("train", state, ast),
                    "origins": sorted({o for s, _ in leaves for o in ORIGINS[s]}),
                    "cost": cost, "previous": previous}
        if (action["type"] != "query" or ast in asked or query_ast(r["expr"], epoch)[0] != ast
                or r != dict(expected, id=digest(expected)) or cost > budget):
            raise ValueError("invalid observation, cost or provenance")
        old = posterior()
        records.append(r)
        asked.add(ast)
        previous = r["id"]
        budget -= cost
        active = records[-memory:]
        compatible = [i for i in range(N) if all(answer("train", i, q["expr"]) == q["value"]
                                                   for q in active)]
        ids = [q["id"] for q in active]
        if step["analysis"] != analyst_note(row["initial"]["question"], old, posterior(), ids):
            raise ValueError("incorrect analyst update")
    final = row["submission"]
    supported = posterior()
    gate = all(target("train", i, epoch, "CTI-11") for i in compatible)
    if (epoch != 1 or row["label_epoch"] != epoch or final["type"] != "submit" or final["as_of"] != epoch
            or final["family"] != family or final["citations"] != [r["id"] for r in records[-memory:]]
            or final["p"] != supported or final["assertion"] != (bool(supported) if supported in (0, 1) else None)
            or final["decision"] != ("recommend_hold" if gate else "review")
            or row["label"] != target("train", state, epoch, family)):
        raise ValueError("invalid terminal label or evidence certificate")
