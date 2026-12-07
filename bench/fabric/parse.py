#!/usr/bin/env python3
"""Summarizes one cell: the Caliper table and what the orderers logged while the load ran."""
import datetime
import gzip
import json
import os
import re
import sys

out = sys.argv[1]
ANSI = re.compile(r'\x1b\[[0-9;]*m')
STAMP = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3}) UTC')
BLOCK = re.compile(r'writing block (\d+) with (\d+) transactions')
TUNER = re.compile(r'Adaptive batch: max count (\d+), timeout (\S+) \((\w+)\)')
SYNCED = re.compile(r'Synchronizer returned with sequence (\d+)')
PEER_SOURCE = re.compile(r'Refreshed endpoints: \[Address: (orderer\d)')
VIEW = re.compile(r'Starting view with number (\d+)')
DEPTH = re.compile(r'Pipeline depth in effect: (\d+) --> (\d+) \(follower lag (\d+)\)')


def stamp(text):
    return datetime.datetime.strptime(text.strip(), '%Y-%m-%d %H:%M:%S.%f')


def read(name):
    path = os.path.join(out, name)
    return open(path).read().strip() if os.path.exists(path) else None


def blocks_of(orderer):
    """(time, number, transactions) of every block the orderer decided, and its other notable lines."""
    blocks, notes = [], {'view_changes': 0, 'syncs': 0, 'warnings': 0, 'pipeline': None, 'depth_changes': [], 'batch_tuner': {},
                         'batch_last': None, 'sync_rounds': 0, 'synced_to': None}
    path = os.path.join(out, orderer + '.log')
    if os.path.exists(path):
        lines = open(path, errors='replace')
    elif os.path.exists(path + '.gz'):
        lines = gzip.open(path + '.gz', 'rt', errors='replace')
    else:
        return blocks, notes
    for line in lines:
        line = ANSI.sub('', line)
        m = STAMP.match(line)
        if not m:
            continue
        t = stamp(m.group(1))
        b = BLOCK.search(line)
        if b:
            blocks.append((t, int(b.group(1)), int(b.group(2))))
        y = SYNCED.search(line)
        if y:
            notes['sync_rounds'] += 1
            notes['synced_to'] = int(y.group(1))
        v = VIEW.search(line)
        if v and int(v.group(1)) > 0:
            notes['view_changes'] += 1
        if 'Starting to synchronize' in line or 'Finished synchronizing' in line or 'Synchronizer' in line and 'sync' in line.lower():
            notes['syncs'] += 1
        if ' WARN ' in line:
            notes['warnings'] += 1
        a = TUNER.search(line)
        if a:
            notes['batch_tuner'][a.group(3)] = notes['batch_tuner'].get(a.group(3), 0) + 1
            notes['batch_last'] = 'max count %s, timeout %s' % (a.group(1), a.group(2))
        d = DEPTH.search(line)
        if d:
            notes['depth_changes'].append([m.group(1)[11:], int(d.group(1)), int(d.group(2)), int(d.group(3))])
        if 'Pipeline options' in line:
            notes['pipeline'] = line.split('->', 1)[-1].strip()
    return blocks, notes


summary = json.loads(read('cell.json'))
start, end = stamp(read('load-start')), stamp(read('load-end'))

# Caliper prints one table row per round: Name, Succ, Fail, Send Rate, Max, Min, Avg latency, Throughput.
caliper = None
for line in (read('caliper.log') or '').splitlines():
    cells = [c.strip() for c in ANSI.sub('', line).split('|')]
    if len(cells) >= 10 and cells[1] == 'put':
        caliper = dict(zip(['succ', 'fail', 'send_tps', 'max_latency_s', 'min_latency_s', 'avg_latency_s', 'tps'],
                           [float(c) for c in cells[2:9]]))
summary['caliper'] = caliper

# The workload module leaves the latency of every committed transaction, in ms, in lat/worker-<n>.json.
lat = []
lat_dir = os.path.join(out, 'lat')
if os.path.isdir(lat_dir):
    for name in sorted(os.listdir(lat_dir)):
        lat += json.load(open(os.path.join(lat_dir, name)))
if lat:
    lat.sort()
    at = lambda q: round(lat[min(len(lat) - 1, int(q * len(lat)))] / 1000, 3)
    summary['latency'] = {'n': len(lat), 'p50_s': at(0.50), 'p90_s': at(0.90), 'p95_s': at(0.95), 'p99_s': at(0.99),
                          'p999_s': at(0.999), 'max_s': round(lat[-1] / 1000, 3)}

orderers = {}
for i in range(1, summary.get('orderers', 4) + 1):
    blocks, notes = blocks_of('orderer%d' % i)
    load = [b for b in blocks if start <= b[0] <= end]
    changes = notes.pop('depth_changes')
    entry = dict(notes, depth_changes=len(changes), depth_changes_first=changes[:12], blocks=len(blocks), last_block=blocks[-1][1] if blocks else None, load_blocks=len(load))
    if len(load) > 2:
        # the middle 80 % of the time between the first and the last block of the load
        first, last = load[0][0], load[-1][0]
        span = (last - first).total_seconds()
        lo, hi = first + datetime.timedelta(seconds=0.1 * span), last - datetime.timedelta(seconds=0.1 * span)
        steady = [b for b in load if lo <= b[0] <= hi]
        window = (hi - lo).total_seconds()
        if window > 0:
            entry['blocks_per_s'] = round(len(steady) / window, 2)
            entry['tx_per_s'] = round(sum(b[2] for b in steady) / window, 1)
            entry['tx_per_block'] = round(sum(b[2] for b in steady) / max(len(steady), 1), 2)
        # blocks and transactions per block in every 5 s of the load
        buckets = {}
        for b in load:
            buckets.setdefault(int((b[0] - start).total_seconds() // 5), []).append(b[2])
        entry['by_5s'] = [[k * 5, len(v), round(sum(v) / len(v), 1)] for k, v in sorted(buckets.items())]
        gaps = [((b[0] - a[0]).total_seconds(), a[0], b[0]) for a, b in zip(load, load[1:])]
        gap = max(gaps)
        entry['median_gap_ms'] = round(sorted(g[0] for g in gaps)[len(gaps) // 2] * 1000, 1)
        entry['longest_gap_s'] = round(gap[0], 3)
        entry['longest_gap_from'] = gap[1].strftime('%H:%M:%S.%f')[:-3]
    orderers['orderer%d' % i] = entry
summary['orderers'] = orderers

crash = read('crash-time')
if crash:
    crash = stamp(crash)
    summary['crash_at_s'] = round((crash - start).total_seconds(), 1)
    # the stall seen by an orderer that stayed up: from the crash to its first block after the longest silence
    for name in ('orderer2', 'orderer3'):
        blocks, _ = blocks_of(name)
        after = [b for b in blocks if b[0] >= crash and b[0] <= end]
        before = [b for b in blocks if b[0] < crash]
        if before and after:
            series = [before[-1]] + after
            gaps = [((b[0] - a[0]).total_seconds(), b[0]) for a, b in zip(series, series[1:])]
            gap = max(gaps)
            summary.setdefault('stall', {})[name] = {
                'longest_gap_s': round(gap[0], 3),
                'resumed_after_crash_s': round((gap[1] - crash).total_seconds(), 3),
                'blocks_after_crash': len(after),
            }
        elif before:
            summary.setdefault('stall', {})[name] = {'longest_gap_s': None, 'blocks_after_crash': 0,
                                                     'silent_until_end_s': round((end - before[-1][0]).total_seconds(), 1)}
# The peer takes blocks from one orderer, the first of its shuffled endpoint list, and only block headers from
# the others. A closed loop client sees a block when the peer commits it, so the cell measures that orderer.
for name in ('peer0.log', 'peer0.log.gz'):
    path = os.path.join(out, name)
    if not os.path.exists(path):
        continue
    opener = gzip.open if name.endswith('.gz') else open
    with opener(path, 'rt', errors='replace') as log:
        for line in log:
            m = PEER_SOURCE.search(line)
            if m:
                summary['peer_source'] = m.group(1)
    break

restart = read('restart-time')
if restart:
    summary['restart_at_s'] = round((stamp(restart) - start).total_seconds(), 1)

json.dump(summary, open(os.path.join(out, 'summary.json'), 'w'), indent=1, default=str)
c = caliper or {}
o = orderers.get('orderer2', {})
q = summary.get('latency', {})
print('%-26s caliper tps %-7s avg %-5s fail %-5s p50 %-6s p95 %-6s p99 %-6s | orderer2 blocks/s %-6s tx/s %-7s tx/block %-6s gap %-6s vc %s depth changes %s peer on %s' % (
    summary['name'], c.get('tps'), c.get('avg_latency_s'), c.get('fail'), q.get('p50_s'), q.get('p95_s'), q.get('p99_s'), o.get('blocks_per_s'), o.get('tx_per_s'),
    o.get('tx_per_block'), o.get('longest_gap_s'), o.get('view_changes'),
    sum(e.get('depth_changes', 0) for e in orderers.values()), summary.get('peer_source')))
