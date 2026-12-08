#!/usr/bin/env python3
"""Puts the cells of the ninth run (matrix9.sh) side by side: every build at every size and depth, the median of
its repeats (of two repeats, their mean) with the lowest and the highest, and how that compares with the build
before the change.

    phase1.py <results dir> [--json <file>]     prints the tables in Markdown; --json keeps every value

A cell is named <build>-n<orderers>-w<depth>-r<repeat>. A difference between two builds is marked as clear only
when their ranges do not overlap: every repeat of one is beyond every repeat of the other. A lower median inside
the other's range is what one more run could reverse.
"""
import glob
import json
import os
import re
import sys
from collections import defaultdict

import trace as tracecell

NAME = re.compile(r'^(p1\w+)-n(\d+)-w(\d+)-r(\d+)$')
BUILDS = ['p1base', 'p1a1', 'p1a2', 'p1a3', 'p1a4', 'p1all', 'p1ubase', 'p1uall']
BEFORE = {'p1a1': 'p1base', 'p1a2': 'p1base', 'p1a3': 'p1base', 'p1a4': 'p1base', 'p1all': 'p1base', 'p1uall': 'p1ubase'}
# (key, label, where it comes from, whether more is better)
METRICS = [
    ('tps', 'TPS (Caliper)', 'summary:caliper.tps', True),
    ('blocks_per_s', 'blocks/s (whole load)', 'blocks', True),
    ('steady_blocks_per_s', 'blocks/s (steady part)', 'trace:rates.blocks_per_s', True),
    ('cpu_ms_per_block', 'CPU ms per block, all orderers', 'cpu:ms_per_block', False),
    ('orderer_cores', 'CPU cores, all orderers', 'cpu:cores', False),
    ('sigv_per_seq', 'commit signatures verified per sequence per node', 'trace:sigv.per_seq_per_node', False),
    ('encodings_per_seq', 'wire encodings per sequence (cluster)', 'trace:encode.per_seq', False),
    ('encodings_per_message', 'wire encodings per message sent', 'trace:encode.per_message_sent', False),
    ('alloc_kb_per_block', 'allocated kB per block, all orderers', 'trace:runtime.alloc_kb_per_block', False),
    ('alloc_objects_per_block', 'allocated objects per block', 'trace:runtime.alloc_objects_per_block', False),
    ('gc_cpu_ms_per_block', 'GC CPU ms per block', 'trace:runtime.gc_cpu_ms_per_block', False),
    ('goroutines', 'goroutines per orderer (median)', 'trace:runtime.goroutines_median', False),
    ('sched_wait_p50_us', 'runnable goroutine wait p50 (us)', 'trace:runtime.sched_wait_p50_us', False),
    ('sched_wait_p99_us', 'runnable goroutine wait p99 (us)', 'trace:runtime.sched_wait_p99_us', False),
    ('sched_waits_per_block', 'times a goroutine became runnable, per block', 'trace:runtime.sched_waits_per_block', False),
    ('propose_to_deliver_p50', 'leader: propose to delivered p50 (ms)', 'trace:leader_path.total.p50', False),
    ('propose_to_deliver_p95', 'leader: propose to delivered p95 (ms)', 'trace:leader_path.total.p95', False),
    ('follower_deliver_p50', 'follower: pre-prepare to delivered p50 (ms)', 'trace:follower_path.total.p50', False),
    ('prepare_detect_p50', 'leader: prepare quorum arrived to counted p50 (ms)', 'trace:leader_path.prepare_detect.p50', False),
    ('commit_detect_p50', 'leader: commit quorum arrived to verified and counted p50 (ms)', 'trace:leader_path.commit_detect.p50', False),
    ('follower_prepare_detect_p50', 'follower: prepare quorum arrived to counted p50 (ms)', 'trace:follower_path.prepare_detect.p50', False),
    ('follower_commit_detect_p50', 'follower: commit quorum arrived to verified and counted p50 (ms)', 'trace:follower_path.commit_detect.p50', False),
    ('latency_p50_s', 'client latency p50 (s)', 'summary:latency.p50_s', False),
    ('view_changes', 'view changes (most on one orderer)', 'views', False),
]


def cpu(cell, summary):
    """What the kernel charged the orderers over the load, and that per block the load ordered."""
    stamp = lambda name: tracecell.datetime.datetime.strptime(open(cell + '/' + name).read().strip() + '+0000', '%Y-%m-%d %H:%M:%S.%f%z').timestamp()
    wall = stamp('load-end') - stamp('load-start')
    used = 0
    for path in glob.glob(cell + '/cg-end-orderer*.txt'):
        a, b = tracecell.cgroup(path.replace('cg-end-', 'cg-start-')), tracecell.cgroup(path)
        used += (b['cpu_usec'] - a['cpu_usec']) / 1e6
    blocks = max(o['load_blocks'] for o in summary['orderers'].values())
    return {'cores': round(used / wall, 3), 'ms_per_block': round(1e3 * used / blocks, 2), 'cpu_s': round(used, 2), 'load_blocks': blocks}


def read(cell):
    summary = json.load(open(cell + '/summary.json'))
    kept = cell + '/cpu.json'  # the accounting files are not kept with the results, this is
    if glob.glob(cell + '/cg-end-orderer*.txt'):
        json.dump(cpu(cell, summary), open(kept, 'w'))
    parts = {'summary': summary, 'cpu': json.load(open(kept)) if os.path.exists(kept) else {},
             'trace': json.load(open(cell + '/trace-summary.json')) if os.path.exists(cell + '/trace-summary.json') else {}}
    values = {}
    for key, label, source, more in METRICS:
        if source == 'blocks':
            rates = sorted(o['blocks_per_s'] for o in summary['orderers'].values() if o.get('blocks_per_s'))
            value = rates[len(rates) // 2] if rates else None
        elif source == 'views':
            value = max(o['view_changes'] for o in summary['orderers'].values())
        else:
            part, path = source.split(':')
            value = tracecell.get(parts[part], path)
        if value is not None:
            values[key] = value
    return values


def main(root, keep=None):
    cells = defaultdict(lambda: defaultdict(list))  # (orderers, depth) -> build -> values of every repeat
    for cell in sorted(glob.glob(root + '/p1*')):
        m = NAME.match(os.path.basename(cell))
        if m and os.path.exists(cell + '/summary.json'):
            cells[(int(m.group(2)), int(m.group(3)))][m.group(1)].append(read(cell))
    out = {}
    middle = lambda v: sorted(v)[len(v) // 2] if len(v) % 2 else round((sorted(v)[len(v) // 2 - 1] + sorted(v)[len(v) // 2]) / 2, 4)
    stat = lambda v: {'median': middle(v), 'min': min(v), 'max': max(v), 'n': len(v), 'values': v}
    for (n, w), builds in sorted(cells.items()):
        table = out['n%d-w%d' % (n, w)] = {}
        for build, repeats in builds.items():
            table[build] = {key: stat([r[key] for r in repeats if key in r]) for key, *_ in METRICS if any(key in r for r in repeats)}
        names = [b for b in BUILDS if b in table]
        print('\n### %d orderers, depth %d (%s repeats)\n' % (n, w, '/'.join(str(len(builds[b])) for b in names)))
        print('| |' + '|'.join(names) + '|')
        print('|---|' + '---:|' * len(names))
        for key, label, source, more in METRICS:
            row = []
            for b in names:
                s = table[b].get(key)
                if not s:
                    row.append('')
                    continue
                text = '%g (%g–%g)' % (s['median'], s['min'], s['max'])
                before = table.get(BEFORE.get(b), {}).get(key)
                if before and before['median']:
                    change = 100 * (s['median'] - before['median']) / before['median']
                    clear = s['min'] > before['max'] or s['max'] < before['min']
                    s['change_pct'], s['clear'] = round(change, 1), clear
                    text += ' %+.1f%%%s' % (change, ' **clear**' if clear else '')
                row.append(text)
            if any(row):
                print('|' + label + '|' + '|'.join(row) + '|')
    # how much of the rate is left when the cluster grows
    print('\n### blocks/s kept when the cluster grows (medians)\n')
    print('| build | depth | 4 | 8 | 16 | 8 of 4 | 16 of 8 | 16 of 4 |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    out['kept'] = {}
    for b in BUILDS:
        for w in (1, 4):
            rate = [out.get('n%d-w%d' % (n, w), {}).get(b, {}).get('blocks_per_s', {}).get('median') for n in (4, 8, 16)]
            if all(rate):
                kept = [round(rate[1] / rate[0], 3), round(rate[2] / rate[1], 3), round(rate[2] / rate[0], 3)]
                out['kept']['%s-w%d' % (b, w)] = {'blocks_per_s': rate, 'kept': kept}
                print('| %s | %d | %g | %g | %g | %.1f%% | %.1f%% | %.1f%% |' % (b, w, *rate, *[100 * k for k in kept]))
    if keep:
        json.dump(out, open(keep, 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1].rstrip('/'), sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None)
