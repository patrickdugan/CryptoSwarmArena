"""Typed evidence receipts for offline defensive cases; an integrity witness, not a signature."""
from dataclasses import asdict, dataclass
import hashlib
import json

import eval as e


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True).encode('ascii')).hexdigest()


@dataclass(frozen=True)
class Receipt:
    seq: int
    source: str
    origin: str
    value: int
    cost: int
    previous: str


def seal(case, receipts):
    """Convert accepted Session receipts into an ordered hash witness; validate independently."""
    previous = digest(e.public_case(case))
    chain = []
    for i, item in enumerate(receipts):
        if set(item) != {'status', 'source', 'origin', 'value', 'cost'} or item['status'] != 'ok':
            raise ValueError('invalid accepted receipt')
        entry = asdict(Receipt(i, item['source'], item['origin'], item['value'], item['cost'], previous))
        previous = digest(entry)
        chain.append({**entry, 'hash': previous})
    verify(case, chain)
    return chain


def verify(case, chain):
    """Independent replay, binding receipts to the privately held synthetic case."""
    previous = digest(e.public_case(case))
    observed = dict(case['initial'])
    remaining = e.FAMILIES[case['family']]['budget']
    for i, entry in enumerate(chain):
        if set(entry) != {'seq', 'source', 'origin', 'value', 'cost', 'previous', 'hash'}:
            raise ValueError('invalid schema')
        body = {k: v for k, v in entry.items() if k != 'hash'}
        if any(type(entry[k]) is not int for k in ('seq', 'value', 'cost')):
            raise ValueError('invalid numeric types')
        if entry['seq'] != i or entry['previous'] != previous or entry['hash'] != digest(body):
            raise ValueError('invalid hash chain')
        source = entry['source']
        if type(source) is not str or source not in case['allowed'] or source in observed:
            raise ValueError('unauthorized or duplicate source')
        if entry['origin'] != e.CANON[source] or entry['value'] != case['events'][source]:
            raise ValueError('invalid provenance or observation')
        if entry['cost'] != e.COST[source] or entry['cost'] > remaining:
            raise ValueError('invalid cost or budget')
        observed[source] = entry['value']
        remaining -= entry['cost']
        previous = entry['hash']
    # Origin deduplication retains exactly one copy of mirrored evidence.
    unique = {}
    for source, value in observed.items():
        origin = e.CANON[source]
        if origin in unique and unique[origin] != value:
            raise ValueError('inconsistent copies')
        unique[origin] = value
    return dict(observed=observed, unique=unique, remaining=remaining, head=previous)
