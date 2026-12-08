#!/usr/bin/env python3
"""Where a transaction waits before the leader proposes it, from what a cell already keeps: the log of the peer
(its gateway logs every Endorse, Submit and CommitStatus call with its duration, and every broadcast to an orderer),
and, when the cell was traced, the event trace of the leader (sub: a request entered its pool, propose: a batch left).

    supply.py <cell dir> ...            writes <cell dir>/supply.json and prints one line per cell

All times are in milliseconds and cover the steady part of the load (5 s after its start to 2 s before its end).
  gateway       the three calls a client makes for a transaction, and how many transactions were inside each on
                average (calls per second x mean duration). CommitStatus covers ordering, delivery and commit.
  in_peer       the sum of the three: the transactions the peer and the orderers held. What is missing to the
                backlog of the load generator was waiting in the load generator.
  fanout        per transaction, from the first broadcast to an orderer until the first answer, the answer that
                completes the quorum (the call returns) and the last one
  commit        what the peer logs for the commit of a block
  backlog       the transactions the load generator had in the system: its rate x its mean latency
  deliver       per block, from the first orderer writing it to its ledger until the peer took it out of its buffer
                and until the peer committed it. The peer and the orderers run on one kernel, so their log
                timestamps are comparable (the logs have a resolution of 1 ms).
  peer_commit   the loop of the peer that takes a block out of its buffer, validates and commits it, one block at a
                time: the share of the time it was working, the time per block, the pause between a commit and the
                next block (0 when a block was already waiting), and how many blocks the orderers had written and
                the peer had not taken yet, seen when a block was taken
  leader_pool   requests in the leader's pool when a batch was cut, and how long a request waited there (first in,
                first out)
"""
import bisect
import datetime
import gzip
import json
import math
import os
import re
import sys
from collections import defaultdict

ANSI = re.compile(r'\x1b\[[0-9;]*m')
CALL = re.compile(r'grpc\.method=(Endorse|Submit|CommitStatus|Evaluate) .*grpc\.call_duration=([0-9.]+)(ns|µs|ms|s)\b')
SEND = re.compile(r'(Sending transaction to orderer|Successful response from orderer) txID=(\w+)')
COMMIT = re.compile(r'Committed block \[(\d+)\] with (\d+) transaction\(s\) in (\d+)ms \(state_validation=(\d+)ms block_and_pvtdata_commit=(\d+)ms state_commit=(\d+)ms\)')
WROTE = re.compile(r'Delivering proposal, writing block (\d+) with')
TOOK = re.compile(r'Received block \[(\d+)\] from buffer')
UNIT = {'ns': 1e-6, 'µs': 1e-3, 'ms': 1.0, 's': 1e3}


def stamp(text):
    return datetime.datetime.strptime(text.strip()[:23], '%Y-%m-%d %H:%M:%S.%f').replace(tzinfo=datetime.timezone.utc).timestamp()


def dist(values):
    if not values:
        return {'n': 0}
    v = sorted(values)
    pick = lambda q: round(v[min(len(v) - 1, int(q * len(v)))], 3)
    return {'n': len(v), 'mean': round(sum(v) / len(v), 3), 'p50': pick(0.5), 'p95': pick(0.95), 'p99': pick(0.99), 'max': round(v[-1], 3)}


def analyse(cell):
    meta = json.load(open(cell + '/summary.json'))
    n = meta.get('orderers_n') or len(meta['orderers'])
    quorum = math.ceil((n + (n - 1) // 3 + 1) / 2)
    begin, end = stamp(open(cell + '/load-start').read()) + 5, stamp(open(cell + '/load-end').read()) - 2
    calls, sent, answers, commits = defaultdict(list), {}, defaultdict(list), []
    took, committed, wrote = {}, {}, {}
    with gzip.open(cell + '/peer0.log.gz', 'rt', errors='replace') as log:
        for line in log:
            line = ANSI.sub('', line)
            try:
                at = stamp(line)
            except ValueError:
                continue
            if not begin <= at <= end:
                continue
            m = SEND.search(line)
            if m:
                if m.group(1).startswith('Sending'):
                    sent.setdefault(m.group(2), at)
                else:
                    answers[m.group(2)].append(at)
                continue
            m = CALL.search(line)
            if m:
                calls[m.group(1)].append(float(m.group(2)) * UNIT[m.group(3)])
                continue
            m = COMMIT.search(line)
            if m:
                commits.append([int(g) for g in m.groups()])
                committed[int(m.group(1))] = at
                continue
            m = TOOK.search(line)
            if m:
                took[int(m.group(1))] = at
    for i in range(1, n + 1):
        name = '%s/orderer%d.log.gz' % (cell, i)
        if not os.path.exists(name):
            continue
        with gzip.open(name, 'rt', errors='replace') as log:
            for line in log:
                m = WROTE.search(line)
                if m:
                    try:
                        at = stamp(ANSI.sub('', line))
                    except ValueError:
                        continue
                    block = int(m.group(1))
                    wrote[block] = min(at, wrote.get(block, at))
    span = end - begin
    out = {'cell': os.path.basename(cell.rstrip('/')), 'orderers': n, 'quorum': quorum, 'window_s': round(span, 1),
           'caliper': meta.get('caliper'), 'gateway': {}}
    inside = 0.0
    for method in ('Endorse', 'Submit', 'CommitStatus'):
        d = dist(calls[method])
        if d['n']:
            d['per_s'] = round(d['n'] / span, 1)
            d['inside_mean'] = round(d['n'] / span * d['mean'] / 1e3, 1)
            inside += d['inside_mean']
        out['gateway'][method] = d
    out['in_peer'] = round(inside, 1)
    load = meta.get('caliper') or {}
    out['backlog'] = round(load.get('tps', 0) * load.get('avg_latency_s', 0), 1)
    blocks = [b for b in committed if b in wrote and b in took]
    out['deliver'] = {'to_peer': dist([(took[b] - wrote[b]) * 1e3 for b in blocks]),
                      'to_commit': dist([(committed[b] - wrote[b]) * 1e3 for b in blocks])}
    loop = [b for b in sorted(blocks) if b - 1 in committed]
    if loop:
        written = sorted(wrote.values())
        ahead = [bisect.bisect_right(written, took[b]) - (b - min(wrote) + 1) for b in loop]
        pause = [(took[b] - committed[b - 1]) * 1e3 for b in loop]
        out['peer_commit'] = {'busy_share': round(sum(committed[b] - took[b] for b in loop) / span, 3),
                              'per_block': dist([(committed[b] - took[b]) * 1e3 for b in loop]),
                              'pause_before_block': dist(pause),
                              'taken_without_pause': round(sum(1 for g in pause if g <= 2) / len(pause), 3),
                              'blocks_waiting_when_taken': dist(ahead),
                              'written_to_taken_after_a_pause': dist([(took[b] - wrote[b]) * 1e3 for b, g in zip(loop, pause) if g > 2])}
    first, to_quorum, last = [], [], []
    for tx, at in sent.items():
        got = sorted(answers.get(tx, []))
        if len(got) >= quorum:
            first.append((got[0] - at) * 1e3)
            to_quorum.append((got[quorum - 1] - at) * 1e3)
        if len(got) == n:
            last.append((got[-1] - at) * 1e3)
    out['fanout'] = {'transactions': len(sent), 'first_answer': dist(first), 'quorum_answer': dist(to_quorum), 'all_answers': dist(last)}
    if commits:
        out['commit'] = {'blocks_per_s': round(len(commits) / span, 2), 'tx_per_block': round(sum(c[1] for c in commits) / len(commits), 2),
                         'total': dist([c[2] for c in commits]), 'state_validation': dist([c[3] for c in commits]),
                         'block_commit': dist([c[4] for c in commits]), 'state_commit': dist([c[5] for c in commits])}
    leader = (json.load(open(cell + '/trace-summary.json')).get('leader') if os.path.exists(cell + '/trace-summary.json') else None)
    trace = '%s/trace-orderer%s.csv.gz' % (cell, leader)
    if leader and os.path.exists(trace):
        arrivals, batches = [], []
        with gzip.open(trace, 'rt') as events:
            for line in events:
                a = line.rstrip('\n').split(',')
                if a[1] == 'sub' and a[-1] == '0':
                    arrivals.append(int(a[0]) / 1e9)
                elif a[1] == 'propose':
                    batches.append((int(a[0]) / 1e9, int(a[-1])))
        arrivals.sort()
        waits, held, taken, i = [], [], 0, 0
        for at, count in batches:
            while i < len(arrivals) and arrivals[i] <= at:
                i += 1
            if begin <= at <= end:
                held.append(i - taken)  # what the pool held when the batch was cut, the batch included
                waits += [(at - t) * 1e3 for t in arrivals[taken:taken + count]]
            taken += count
        out['leader_pool'] = {'leader': leader, 'held_when_cut': dist(held), 'wait': dist(waits),
                              'cut_with_less_than_two_batches': round(sum(1 for h in held if h < 20) / max(1, len(held)), 3),
                              'cut_with_less_than_one_batch': round(sum(1 for h in held if h < 10) / max(1, len(held)), 3)}
    json.dump(out, open(cell + '/supply.json', 'w'), indent=1)
    g = out['gateway']
    print('%-22s tps %6.1f  endorse %6.1f  submit %6.1f (quorum answer %6.1f, first %5.1f)  commit status %7.1f  block to peer %6.1f  to commit %6.1f  inside the peer %5.1f of %s  pool %s'
          % (out['cell'], (out['caliper'] or {}).get('tps', 0), g['Endorse'].get('mean', 0), g['Submit'].get('mean', 0),
             out['fanout']['quorum_answer'].get('mean', 0), out['fanout']['first_answer'].get('mean', 0), g['CommitStatus'].get('mean', 0),
             out['deliver']['to_peer'].get('mean', 0), out['deliver']['to_commit'].get('mean', 0), out['in_peer'], out['backlog'], json.dumps(out.get('leader_pool', {}).get('held_when_cut', {}))))


if __name__ == '__main__':
    for cell in sys.argv[1:]:
        analyse(cell)
