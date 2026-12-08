#!/usr/bin/env python3
"""What a different order of work in the view goroutine could save at most (Phase 2, B1), from the event trace.

The view goroutine does three things that block it: it verifies and persists a proposal (prop), it signs and
persists its commit (prepd), and it hands a decision to the application (dlv). A vote that completes a quorum
while one of these runs waits until it ends, whatever the order of work is: the goroutine is not interrupted.
What an order of work can change is the wait after that. For every sequence of every node this takes the time
from the moment the quorum could be counted (the vote that completes it has arrived, the proposal is persisted,
and for prepares the sequence below is prepared, which is the rule of the protocol) until it was counted, and
splits it into the rest of the blocking step that was running at that moment (floor) and what came after it
(excess). The excess is an upper bound of the gain: part of it is work of lower sequences that goes first in
any order, and for commits it includes the verification of the signatures.

  b1bound.py <cell directory>...
"""
import bisect
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace  # noqa: E402


def mean(values):
    return round(sum(values) / max(1, len(values)) / 1e6, 3)


def bound(cell):
    meta = json.load(open(cell + '/cell.json'))
    summary = json.load(open(cell + '/trace-summary.json'))
    n = meta['orderers'] if isinstance(meta['orderers'], int) else len(meta['orderers'])
    quorum = -(-(n + (n - 1) // 3 + 1) // 2)
    begin, end = summary['window']['begin_ns'], summary['window']['end_ns']
    out = {}
    for path in sorted(os.listdir(cell)):
        if not path.startswith('trace-orderer'):
            continue
        i = int(path.split('orderer')[1].split('.')[0])
        node = trace.Node(cell + '/' + path)
        role = 'leader' if i == summary['leader'] else 'follower'
        # the blocking steps of the view goroutine, as intervals
        steps = [(ts - a[2], ts) for ts, *a in node.prop.values()]
        steps += [(node.prepq[seq], ts) for seq, (ts, *a) in node.prepd.items() if seq in node.prepq]
        steps += [(ts - a[0], ts) for ts, *a in node.dlv.values()]
        steps.sort()
        starts = [s for s, e in steps]

        def rest(t):  # the rest of the blocking step that runs at t
            k = bisect.bisect_right(starts, t) - 1
            return max(0, steps[k][1] - t) if k >= 0 else 0

        votes = {2: {}, 3: {}}
        for ts, kind, view, seq, sender, size, wait, source, queue in node.rx:
            if kind in votes and sender != i:
                votes[kind].setdefault(seq, []).append(ts - wait)
        r = out.setdefault(role, {k: [] for k in ('prepare_detect', 'prepare_floor', 'prepare_excess', 'commit_detect', 'commit_floor',
                                                   'commit_excess', 'total')})
        for seq in node.dlv:
            if not all(seq in d for d in (node.prop, node.prepq, node.prepd, node.commitq)) or not begin <= node.dlv[seq][0] <= end:
                continue
            prepares, commits = sorted(votes[2].get(seq, [])), sorted(votes[3].get(seq, []))
            start = node.propose[seq][0] - node.propose[seq][2] if role == 'leader' and seq in node.propose else node.ppstore.get(seq)
            if start is None or len(prepares) < quorum - 1 or len(commits) < quorum - 1:
                continue
            prop_end, prepq, prepd, commitq = node.prop[seq][0], node.prepq[seq], node.prepd[seq][0], node.commitq[seq][0]
            ready = max(prepares[quorum - 2], prop_end)
            able = max(ready, node.prepd[seq - 1][0]) if seq - 1 in node.prepd else ready
            floor = min(prepq - ready, able - ready + rest(able))
            r['prepare_detect'].append(prepq - ready); r['prepare_floor'].append(floor); r['prepare_excess'].append(prepq - ready - floor)
            ready = max(commits[quorum - 2], prepd)
            floor = min(commitq - ready, rest(ready))
            r['commit_detect'].append(commitq - ready); r['commit_floor'].append(floor); r['commit_excess'].append(commitq - ready - floor)
            r['total'].append(node.dlv[seq][0] - start)
    res = {'cell': os.path.basename(cell.rstrip('/')), 'orderers': n, 'blocks_per_s': summary['rates']['blocks_per_s']}
    for role, r in out.items():
        res[role] = {k: mean(v) for k, v in r.items()}
        res[role]['n'] = len(r['total'])
        res[role]['excess_share_of_total'] = round((sum(r['prepare_excess']) + sum(r['commit_excess'])) / max(1, sum(r['total'])), 4)
    return res


if __name__ == '__main__':
    for cell in sys.argv[1:]:
        print(json.dumps(bound(cell)))
