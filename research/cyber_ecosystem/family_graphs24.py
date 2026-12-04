"""Structural extensions for the 24 views. Every leaf is a fictional timed relation."""
from functools import lru_cache
from itertools import product
from typing import NamedTuple

import eval as pilot


class Family(NamedTuple):
    # Five independently generated relation facts and the causal rules queried by this family.
    relations: str
    queries: tuple


def both(a,b): return ("both",a,b)
def either(a,b): return ("either",a,b)
def except_when(a,b): return ("except",a,b)
def exclusive(a,b): return ("one",a,b)

a,b,c,d,e=range(5)
F = {
    "01": Family("coauthor mirror relay shared_parent branch", (either(a,b),both(b,c),either(d,both(c,e)))),
    "02": Family("controlled delegated desk_ok local_ok revoked", (except_when(a,except_when(either(both(b,c),d),e)),)),
    "03": Family("controlled grant_one grant_two same_editor handoff", (except_when(a,either(b,c)),both(d,e))),
    "04": Family("parent_left parent_right shared_root fork_left fork_right", (either(both(both(a,b),c),both(d,e)),)),
    "05": Family("controlled_left controlled_right supervisor witness revoked", (except_when(either(a,b),except_when(both(c,d),e)),)),
    "06": Family("controlled delegation receipt branch_left branch_right", (except_when(a,both(b,c)),both(either(b,d),e))),
    "07": Family("component_one component_two assembly shared_module common_parent", (both(either(a,b),c),either(both(a,d),e))),
    "08": Family("controlled observer visibility trusted_grant alternate_grant", (except_when(a,either(both(b,both(c,d)),e)),)),
    "09": Family("tag_left tag_right gate_left gate_right common_gate", (both(either(both(a,c),both(b,d)),e),)),
    "10": Family("controlled committed_grant signed_review shared_tool alternate_tool", (except_when(a,both(b,c)),exclusive(d,e))),
    "11": Family("input_tag transform_left transform_right output_tag exemption", (except_when(either(both(a,b),both(c,d)),both(e,b)),)),
    "12": Family("named_editor alias_left alias_right joint_credit exclusion", (except_when(either(a,both(b,c)),both(d,e)),)),
    "13": Family("same_compiler common_builder source_left source_right collaborator", (either(a,b),either(both(c,d),both(b,e)))),
    "14": Family("controlled controlling_witness primary_grant alternate_grant revoked", (except_when(both(a,b),except_when(either(c,d),e)),)),
    "15": Family("direct_author shared_origin copy_left copy_right independent_record", (either(a,both(b,either(both(c,d),e))),)),
    "16": Family("controlled_intent delegated_job allowed documented withdrawn", (either(a,b),except_when(either(a,b),except_when(both(c,d),e)))),
    "17": Family("controlled grant observation_due main_monitor backup_monitor", (except_when(a,b),except_when(c,either(d,e)))),
    "18": Family("author_branch role_bridge runner_branch parent_branch tool_branch", (both(a,b),both(b,c),either(d,both(a,c)),either(e,both(d,b)))),
    "19": Family("editor_a editor_b shared_pool runner_a runner_b", (both(either(a,b),c),both(either(d,e),c))),
    "20": Family("editor_a editor_b operator_a operator_b joint_account", (either(both(a,b),e),either(both(c,d),both(b,e)))),
    "21": Family("controlled delegate_a delegate_b countersign revocation", (except_when(a,except_when(both(either(b,c),d),e)),)),
    "22": Family("operator_one operator_two parent_one parent_two shared_automation", (except_when(either(a,b),e),either(both(c,d),both(b,e)))),
    "23": Family("controlled earlier_grant superseded withdrawn old_editor", (except_when(a,except_when(b,both(c,d))),either(e,both(b,d)))),
    "24": Family("controlled parent_pair operator_pair tool_pair grant", (except_when(a,e),both(b,c),c,b,d,except_when(e,both(b,d)))),
}

# Independent structural interventions in the synthetic process:
# development requires a relay, confirmatory graphs permit an independently witnessed alternate relay.
def expand(expr,split):
    if type(expr) is int:
        if expr != 0 or split == "train": return expr
        if split == "dev": return both(0,5)
        if split == "confirm": return either(both(0,5),both(0,6))
        raise ValueError("unknown split")
    return (expr[0],expand(expr[1],split),expand(expr[2],split))


def evaluate(expr, bits):
    if type(expr) is int:
        return bits[expr]
    op, left, right = expr
    x,y = evaluate(left,bits),evaluate(right,bits)
    if op=="both": return x and y
    if op=="either": return x or y
    if op=="except": return x and not y
    if op=="one": return x != y
    raise ValueError(op)


# A separate topological interpreter labels each timed edge before its consumers.
TABLES = {"both":(0,0,0,1),"either":(0,1,1,1),"except":(0,0,1,0),"one":(0,1,1,0)}


@lru_cache(maxsize=72)
def graph(family,split):
    leaves={"train":5,"dev":6,"confirm":7}[split]
    inputs=F[family].relations.split()
    if len(inputs)!=5 or len(set(inputs))!=len(inputs):
        raise ValueError("expected five named relation origins")
    queries=tuple(expand(q,split) for q in F[family].queries)
    if len(queries)!=len(pilot.FAMILIES[family]["targets"]):
        raise ValueError("task contract changed")
    nodes={}
    schedule=[]
    def compile_node(q):
        if type(q) is int: return q
        if q not in nodes:
            left,right=compile_node(q[1]),compile_node(q[2])
            nodes[q]=leaves+len(schedule)
            schedule.append((q[0],left,right))
        return nodes[q]
    outputs=tuple(compile_node(q) for q in queries)
    return leaves,tuple(schedule),outputs,queries


@lru_cache(maxsize=72)
def states(family,split):
    leaves,schedule,outputs,queries=graph(family,split)
    rows=[]
    for bits in product((0,1),repeat=leaves):
        values=list(bits)
        for op,left,right in schedule:
            values.append(TABLES[op][2*values[left]+values[right]])
        y=tuple(values[i] for i in outputs)
        if y!=tuple(evaluate(q,bits) for q in queries):
            raise ValueError("independent graph replay differs")
        rows.append((bits,y))
    return rows
