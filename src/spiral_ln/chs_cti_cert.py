"""Sealed certificate intelligence tasks; all identifiers and evidence are fictional."""
from collections import Counter
import argparse
import hashlib
import json
import random
import sqlite3
import time

FAMILIES = ('mixed', 'roles', 'latency', 'complement', 'join', 'stream', 'triage')
SCHEMA = '''
CREATE TABLE cert(id INTEGER PRIMARY KEY, issuer TEXT, serial INTEGER,
 publisher TEXT, broker_report TEXT, issued INTEGER, expires INTEGER,
 confirmed INTEGER, revoked INTEGER, enforced INTEGER);
CREATE TABLE file(id INTEGER PRIMARY KEY, hash TEXT, cert INTEGER REFERENCES cert(id),
 lineage TEXT, behavior TEXT, signed INTEGER, submitted INTEGER, channel TEXT);
CREATE INDEX file_cert ON file(cert);
CREATE INDEX file_lineage ON file(lineage);
'''


def world(seed, n=3000):
    if n < 30:
        raise ValueError('at least 30 files required')
    rng = random.Random(seed)
    k = max(6, n // 20)
    certs, files = [], []
    for c in range(k):
        issued = rng.randrange(48)
        confirmed = issued + rng.randrange(48, 240) if c % 3 == 0 else None
        revoked = confirmed + rng.randrange(1, 49) if confirmed is not None else None
        enforced = revoked + rng.randrange(0, 49) if revoked is not None else None
        certs.append((c, f'ca-{c % 2}', c // 2, f'pub-{c % 13}',
                      f'broker-{c % 5}' if c % 4 else None, issued, issued + 8760,
                      confirmed, revoked, enforced))
    for i in range(n):
        c = i % k if i < k else rng.randrange(k)
        issued = certs[c][5]
        signed = issued + rng.randrange(1, 360)
        behavior = ('benign', 'malicious', 'unknown')[rng.randrange(3)]
        files.append((i, hashlib.sha256(f'fictional:{seed}:{i}'.encode()).hexdigest(), c,
                      f'lineage-{rng.randrange(12)}', behavior, signed,
                      signed + rng.randrange(1, 96), ('mail', 'chat', 'cloud')[rng.randrange(3)]))
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    db.executemany('INSERT INTO cert VALUES (?,?,?,?,?,?,?,?,?,?)', certs)
    db.executemany('INSERT INTO file VALUES (?,?,?,?,?,?,?,?)', files)
    return db, certs, files


class Episode:
    """Only these bounded evidence actions should be exposed to an agent."""
    def __init__(self, db, budget=4):
        self._db, self.budget, self.trace = db, budget, []

    def query(self, kind, ident):
        queries = {
            'cert': 'SELECT * FROM cert WHERE id=?',
            'file': 'SELECT * FROM file WHERE id=?',
            'signed_files': 'SELECT * FROM file WHERE cert=? ORDER BY id',
            'lineage': 'SELECT * FROM file WHERE lineage=? ORDER BY id',
        }
        if kind not in queries or len(self.trace) >= self.budget:
            raise ValueError('invalid evidence action or exhausted budget')
        if kind == 'lineage':
            if not isinstance(ident, str) or len(ident) > 64:
                raise ValueError('invalid lineage')
        elif type(ident) is not int or ident < 0:
            raise ValueError('invalid id')
        rows = [dict(r) for r in self._db.execute(queries[kind], (ident,))]
        self.trace.append({'kind': kind, 'id': ident, 'rows': len(rows)})
        return rows


def tasks(seed, certs, files, rounds=8):
    rng = random.Random(seed ^ 0xC37)
    for _ in range(rounds):
        c, f, g = rng.choice(certs), rng.choice(files), rng.choice(files)
        yield ('mixed', c[0]), dict(Counter(x[4] for x in files if x[2] == c[0]))
        a, b = certs[f[2]][4], certs[g[2]][4]
        yield ('roles', f[0], g[0]), {'shared_lineage': f[3] == g[3],
            'shared_broker_evidence': None if a is None or b is None else a == b}
        c = rng.choice(certs[::3])
        yield ('latency', c[0]), {'ca_hours': c[8]-c[7], 'propagation_hours': c[9]-c[8],
                                  'within_24h': c[8]-c[7] <= 24}
        yield ('complement', f[0]), {'behavior': f[4], 'revoked': certs[f[2]][8] is not None}
        yield ('join', f[0]), sorted(x[0] for x in files if x[3] == f[3] and x[4] == 'malicious')
        c = rng.choice([x for x in certs if x[8] is None])
        yield ('stream', c[0]), sorted(x[0] for x in files if x[2] == c[0])
        c = certs[f[2]]
        yield ('triage', f[0]), {'behavior': f[4], 'revoked': c[8] is not None,
            'signed_after_revocation': c[8] is not None and f[5] >= c[8]}


def baseline(ep, task):
    family, ident, *rest = task
    if family == 'mixed':
        return dict(Counter(x['behavior'] for x in ep.query('signed_files', ident)))
    if family == 'latency':
        c = ep.query('cert', ident)[0]
        delta = c['revoked'] - c['confirmed']
        return {'ca_hours': delta, 'propagation_hours': c['enforced']-c['revoked'], 'within_24h': delta <= 24}
    if family == 'stream':
        return [x['id'] for x in ep.query('signed_files', ident)]
    f = ep.query('file', ident)[0]
    if family == 'join':
        return [x['id'] for x in ep.query('lineage', f['lineage']) if x['behavior'] == 'malicious']
    c = ep.query('cert', f['cert'])[0]
    if family == 'roles':
        g = ep.query('file', rest[0])[0]
        d = ep.query('cert', g['cert'])[0]
        a, b = c['broker_report'], d['broker_report']
        return {'shared_lineage': f['lineage'] == g['lineage'],
                'shared_broker_evidence': None if a is None or b is None else a == b}
    answer = {'behavior': f['behavior'], 'revoked': c['revoked'] is not None}
    if family == 'triage':
        answer['signed_after_revocation'] = c['revoked'] is not None and f['signed'] >= c['revoked']
    return answer


def replay(db, certs, files):
    """Compare sparse invalidation to full scan at every synthetic feed event."""
    pending = [c[0] for c in certs if c[8] is None][:16]
    index = {x[0]: certs[x[2]][8] is not None for x in files}
    seen, touched, full = set(), 0, 0
    for event in pending + pending[:2]:
        if event in seen:
            continue
        seen.add(event)
        db.execute('UPDATE cert SET confirmed=999,revoked=1000,enforced=1001 WHERE id=?', (event,))
        affected = [r[0] for r in db.execute('SELECT id FROM file WHERE cert=?', (event,))]
        for ident in affected:
            index[ident] = True
        touched += len(affected)
        oracle = {r[0]: bool(r[1]) for r in db.execute(
            'SELECT file.id, cert.revoked IS NOT NULL FROM file JOIN cert ON file.cert=cert.id')}
        full += len(oracle)
        if oracle != index:
            raise AssertionError('incremental parity failure')
    return {'events': len(seen), 'duplicates_skipped': min(2, len(pending)),
            'indexed_rows': touched, 'full_scan_rows': full}


def run(seed=0, n=3000, rounds=8):
    db, certs, files = world(seed, n)
    correct, total, queries = Counter(), Counter(), Counter()
    for task, expected in tasks(seed, certs, files, rounds):
        ep = Episode(db)
        result = baseline(ep, task)
        family = task[0]
        total[family] += 1
        correct[family] += int(result == expected)
        queries[family] += len(ep.trace)
    stream = replay(db, certs, files)
    db.close()
    return {'seed': seed, 'files': n, 'correct': dict(correct), 'total': dict(total),
            'queries': dict(queries), 'stream': stream}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--files', type=int, default=3000)
    p.add_argument('--seeds', type=int, default=5)
    p.add_argument('--rounds', type=int, default=8)
    args = p.parse_args()
    if min(args.seeds, args.rounds) < 1:
        p.error('positive seeds and rounds required')
    start = time.perf_counter()
    rows = [run(s, args.files, args.rounds) for s in range(args.seeds)]
    print(json.dumps({'runs': rows, 'seconds': time.perf_counter()-start}, indent=2))
    if any(r['correct'] != r['total'] for r in rows):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
