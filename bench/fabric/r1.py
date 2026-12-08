#!/usr/bin/env python3
"""The request verification cache (Phase 3, R1) against the Phase 1 merge, from the cells of matrix11.sh.

    r1.py <results dir>          prints the tables and writes <results dir>/r1.json

Per cell: the rate and the latency Caliper reports, the block rate of the orderers, the CPU time the orderers and
the peer used over the load (cgroup accounting, per second and per block), the memory of an orderer at the end of
the load, the counters of the cache (between its first and last log line: hits, misses, entries added at ingress)
and the comparison of the ledgers. A cell with the cache evaluates the write policy "added + misses" times; without
the cache the same requests take "added + hits + misses" evaluations.
Per condition: every run, the mean, the range, and the difference of OPT to BASE run by run (the two cells of a
run are neighbours in time). With five runs the 95 % interval of the mean paired difference is given (Student t).
"""
import datetime
import glob
import gzip
import json
import math
import os
import re
import statistics
import sys

KEYS = ('tps', 'avg_s', 'p95_s', 'blocks_per_s', 'orderer_cpu_ms_per_block', 'orderer_cores', 'peer_cores', 'memory_mb')
STATS = re.compile(r'Request verification cache: hits (\d+), misses (\d+), added (\d+), evicted (\d+), ledger height (\d+)')
NAME = re.compile(r'r1-(base|opt)-n(\d+)-w(\d+)-(r\d+|follower-crash|leader-crash|leader-crash-2)$')
T975 = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447, 8: 2.365}
# The host drifted during the first pass of matrix11.sh: its display went to sleep and the rate of every build fell
# until the host went to sleep itself. Runs 1 and 6 to 8 were made with the host awake, runs 2 to 5 while it drifted.
AWAKE = ('r1', 'r6', 'r7', 'r8')


def stamp(text):
    return datetime.datetime.strptime(text.strip()[:23], '%Y-%m-%d %H:%M:%S.%f').timestamp()


def cgroup(path):
    out, key = {}, None
    for line in open(path):
        line = line.strip()
        if line.startswith('== '):
            key = line[3:]
        elif key == 'cpu.stat' and line.startswith('usage_usec'):
            out['usage'] = int(line.split()[1])
        elif key in ('memory.current', 'memory.peak') and line.isdigit():
            out[key] = int(line)
    return out


def cache(log):
    first = last = None
    with gzip.open(log, 'rt', errors='replace') as lines:
        for line in lines:
            if 'Request verification cache:' in line:
                m = STATS.search(line)
                if m:
                    last = [int(g) for g in m.groups()]
                    first = first or last
    if not first or first == last:
        return None
    hits, misses, added, evicted, blocks = (b - a for a, b in zip(first, last))
    return {'hits': hits, 'misses': misses, 'added': added, 'evicted': evicted, 'blocks': blocks}


def cell(path):
    s = json.load(open(path + '/summary.json'))
    span = stamp(open(path + '/load-end').read()) - stamp(open(path + '/load-start').read())
    names = sorted(s['orderers'], key=lambda o: int(o[7:]))
    used, memory, peak = [], [], []
    for o in names + ['peer0']:
        a, b = path + '/cg-start-%s.txt' % o, path + '/cg-end-%s.txt' % o
        if not (os.path.exists(a) and os.path.exists(b)):
            continue
        a, b = cgroup(a), cgroup(b)
        if 'usage' not in a or 'usage' not in b:  # the orderer a crash cell killed
            continue
        if o == 'peer0':
            peer = (b['usage'] - a['usage']) / 1e6
        else:
            used.append((b['usage'] - a['usage']) / 1e6)
            memory.append(b.get('memory.current', 0) / 2**20)
            peak.append(b.get('memory.peak', 0) / 2**20)
    blocks = max(o.get('load_blocks') or 0 for o in s['orderers'].values())
    out = {'tps': s['caliper']['tps'], 'avg_s': s['caliper']['avg_latency_s'], 'fail': s['caliper']['fail'],
           'p50_s': s['latency']['p50_s'], 'p95_s': s['latency']['p95_s'], 'p99_s': s['latency']['p99_s'],
           'blocks_per_s': statistics.median(o['blocks_per_s'] for o in s['orderers'].values() if o.get('blocks_per_s')),
           'tx_per_block': statistics.median(o['tx_per_block'] for o in s['orderers'].values() if o.get('tx_per_block')),
           'orderer_cores': round(sum(used) / span, 3), 'orderer_cpu_ms_per_block': round(sum(used) * 1e3 / max(1, blocks), 2),
           'orderer_cpu_ms_per_block_each': round(sum(used) * 1e3 / max(1, blocks) / max(1, len(used)), 3),
           'peer_cores': round(peer / span, 3), 'memory_mb': round(statistics.mean(memory), 1), 'memory_peak_mb': round(max(peak), 1),
           'view_changes': max(o['view_changes'] for o in s['orderers'].values()), 'syncs': sum(o['syncs'] for o in s['orderers'].values())}
    if os.path.exists(path + '/ledger.json'):
        ledger = json.load(open(path + '/ledger.json'))
        out['ledger'] = {k: ledger[k] for k in ('consistent', 'common_height', 'max_height', 'first_mismatch')}
        out['ledger']['compared'] = len(ledger['compared'])
    if s.get('req_cache'):
        per = [c for c in (cache('%s/%s.log.gz' % (path, o)) for o in names) if c]
        if per:
            total = {k: sum(c[k] for c in per) for k in per[0]}
            asked = total['hits'] + total['misses']
            out['cache'] = {'orderers': len(per), 'hit_rate': round(total['hits'] / max(1, asked), 5), 'miss_rate': round(total['misses'] / max(1, asked), 5),
                            'misses': total['misses'], 'evicted': total['evicted'],
                            'evaluations_per_block_without': round((total['added'] + asked) / total['blocks'], 2),
                            'evaluations_per_block_with': round((total['added'] + total['misses']) / total['blocks'], 2),
                            'min_hit_rate_of_an_orderer': round(min(c['hits'] / max(1, c['hits'] + c['misses']) for c in per), 5)}
    return out


def spread(values):
    return '%.1f (%.1f..%.1f)' % (statistics.mean(values), min(values), max(values))


def main(root):
    cells = {}
    for path in sorted(glob.glob(root + '/r1-*')):
        m = NAME.search(path)
        if m and os.path.exists(path + '/summary.json'):
            cells[(int(m.group(2)), int(m.group(3)), m.group(4), m.group(1))] = cell(path)
    report = {'cells': {'n%d-w%d-%s-%s' % k: v for k, v in cells.items()}, 'conditions': {}}
    print('| N | W | run | BASE tps | OPT tps | diff % | BASE avg s | OPT avg s | BASE p95 | OPT p95 | BASE blk/s | OPT blk/s | BASE cpu ms/blk | OPT cpu ms/blk | BASE cores | OPT cores | BASE MB | OPT MB | hit rate | eval/blk without | with | ledger |')
    print('|' + '---|' * 22)
    conditions = sorted({k[:2] for k in cells})
    for n, w in conditions:
        runs = sorted({k[2] for k in cells if k[:2] == (n, w) and (n, w, k[2], 'base') in cells and (n, w, k[2], 'opt') in cells})
        for r in runs:
            b, o = cells[(n, w, r, 'base')], cells[(n, w, r, 'opt')]
            c = o.get('cache') or {}
            ok = all(x.get('ledger', {}).get('consistent') for x in (b, o))
            print('| %d | %d | %s | %.1f | %.1f | %+.1f | %.2f | %.2f | %.3f | %.3f | %.1f | %.1f | %.1f | %.1f | %.2f | %.2f | %.0f | %.0f | %s | %s | %s | %s |'
                  % (n, w, r, b['tps'], o['tps'], (o['tps'] / b['tps'] - 1) * 100, b['avg_s'], o['avg_s'], b['p95_s'], o['p95_s'], b['blocks_per_s'], o['blocks_per_s'],
                     b['orderer_cpu_ms_per_block'], o['orderer_cpu_ms_per_block'], b['orderer_cores'], o['orderer_cores'], b['memory_mb'], o['memory_mb'],
                     c.get('hit_rate', '-'), c.get('evaluations_per_block_without', '-'), c.get('evaluations_per_block_with', '-'), 'same' if ok else 'CHECK'))
        for group, normal in (('all', [r for r in runs if r.startswith('r')]), ('awake', [r for r in runs if r in AWAKE]),
                              ('drift', [r for r in runs if r.startswith('r') and r not in AWAKE])):
            if len(normal) < 2 or (group != 'all' and len(normal) == len([r for r in runs if r.startswith('r')])):
                continue
            entry = {'runs': len(normal), 'which': normal}
            for key in KEYS:
                base = [cells[(n, w, r, 'base')][key] for r in normal]
                opt = [cells[(n, w, r, 'opt')][key] for r in normal]
                diff = [(o / b - 1) * 100 for b, o in zip(base, opt)]
                e = {'base_mean': round(statistics.mean(base), 3), 'base_range': [min(base), max(base)], 'opt_mean': round(statistics.mean(opt), 3),
                     'opt_range': [min(opt), max(opt)], 'paired_diff_pct': [round(d, 2) for d in diff], 'paired_diff_mean_pct': round(statistics.mean(diff), 2),
                     'base_spread_pct': round((max(base) - min(base)) / statistics.mean(base) * 100, 2)}
                if len(diff) in T975:
                    half = T975[len(diff)] * statistics.stdev(diff) / math.sqrt(len(diff))
                    e['paired_diff_ci95_pct'] = [round(statistics.mean(diff) - half, 2), round(statistics.mean(diff) + half, 2)]
                entry[key] = e
            report['conditions']['n%d-w%d-%s' % (n, w, group)] = entry
    print()
    print('| N | W | host | runs | metric | BASE mean (range) | OPT mean (range) | paired diff % per run | mean diff % | 95 % interval | BASE spread % |')
    print('|' + '---|' * 11)
    for name, entry in report['conditions'].items():
        for key in KEYS:
            e = entry[key]
            print('| %s | %s | %s | %d | %s | %.3g (%.3g..%.3g) | %.3g (%.3g..%.3g) | %s | %+.2f | %s | %.1f |'
                  % (name.split('-')[0][1:], name.split('-')[1][1:], name.split('-')[2], entry['runs'], key, e['base_mean'], *e['base_range'], e['opt_mean'], *e['opt_range'],
                     ' '.join('%+.1f' % d for d in e['paired_diff_pct']), e['paired_diff_mean_pct'],
                     '%+.1f..%+.1f' % tuple(e['paired_diff_ci95_pct']) if 'paired_diff_ci95_pct' in e else '-', e['base_spread_pct']))
    c = report['conditions']
    report['retention_8_to_16'] = {}
    for group in ('all', 'awake', 'drift'):
        a, b = c.get('n8-w4-' + group), c.get('n16-w4-' + group)
        if a and b:
            kept = {k: round(b['tps'][k + '_mean'] / a['tps'][k + '_mean'], 3) for k in ('base', 'opt')}
            both = [r for r in a['which'] if r in b['which']]
            kept['base_per_run'] = [round(cells[(16, 4, r, 'base')]['tps'] / cells[(8, 4, r, 'base')]['tps'], 3) for r in both]
            kept['opt_per_run'] = [round(cells[(16, 4, r, 'opt')]['tps'] / cells[(8, 4, r, 'opt')]['tps'], 3) for r in both]
            report['retention_8_to_16'][group] = kept
            print('\n8 -> 16 orderers at depth 4, share of the rate kept (%s runs): BASE %.3f %s, OPT %.3f %s' % (group, kept['base'], kept['base_per_run'], kept['opt'], kept['opt_per_run']))
    crash = {k: v for k, v in cells.items() if 'crash' in k[2]}
    if crash:
        print('\n| cell | tps | avg s | p99 s | fail | view changes | syncs | ledger same | common height | max height |')
        print('|' + '---|' * 10)
        for (n, w, r, kind), v in sorted(crash.items()):
            l = v.get('ledger', {})
            print('| %s %s | %.1f | %.2f | %.3f | %d | %d | %d | %s | %s | %s |' % (kind, r, v['tps'], v['avg_s'], v['p99_s'], v['fail'], v['view_changes'], v['syncs'],
                                                                              l.get('consistent'), l.get('common_height'), l.get('max_height')))
    json.dump(report, open(root + '/r1.json', 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1].rstrip('/'))
