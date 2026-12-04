#!/usr/bin/env python3
"""Markdown tables from the summary.json files of a cells directory.

usage: report.py <cells dir>

Prints one table per cell group (steady, leader-crash, follower-crash, slow or
weak follower, batch). The README of a results directory is written from this
output. The only number computed here is the surplus of ordered transactions
over the transactions Caliper counted as successful: orderer2's blocks carry
that many transactions a second time (a follower that lags forwards requests
the leader has already ordered and no longer remembers).
"""
import json
import os
import sys


def load(d):
    out = {}
    for name in sorted(os.listdir(d)):
        p = os.path.join(d, name, 'summary.json')
        if os.path.exists(p):
            out[name] = json.load(open(p))
    return out


def f(v, nd=1):
    return '—' if v is None else ('%.*f' % (nd, v))


def stall(s, who=('orderer2', 'orderer3', 'orderer1')):
    st = s.get('stall') or {}
    for w in who:
        if w in st:
            return st[w]
    return {}


def main():
    cells = load(sys.argv[1])
    if not cells:
        sys.exit('no summary.json under ' + sys.argv[1])
    def rate(s, k):
        return s['orderers'].get('orderer2', {}).get(k)

    def peer(s):
        return s.get('peer_source') or '—'

    def surplus(s):
        ordered = sum(b * t for _, b, t in s['orderers'].get('orderer2', {}).get('by_5s') or [])
        succ = s['caliper']['succ']
        if not ordered or not succ:
            return '—'
        return '%d (%+.1f%%)' % (round(ordered - succ), 100 * (ordered - succ) / succ)

    steady = {n: s for n, s in cells.items() if n.startswith('steady-')}
    if steady:
        print('### steady\n')
        print('| RTT ms | 빌드 | W | Caliper TPS | 평균 지연 s | 최대 지연 s | 실패 | orderer2 blocks/s | 중앙 블록 간격 ms | 뷰 체인지 | 피어의 블록 출처 |')
        print('|---|---|---|---|---|---|---|---|---|---|---|')
        for n, s in sorted(steady.items(), key=lambda kv: (kv[1]['rtt_ms'], kv[1]['variant'] != 'base', kv[1]['depth'])):
            c = s['caliper']
            vc = max(o['view_changes'] for o in s['orderers'].values())
            print('| %d | %s | %d | %s | %s | %s | %d | %s | %s | %d | %s |' % (
                s['rtt_ms'], s['variant'], s['depth'], f(c['tps']), f(c['avg_latency_s'], 2), f(c['max_latency_s'], 2),
                c['fail'], f(rate(s, 'blocks_per_s'), 2), f(rate(s, 'median_gap_ms'), 0), vc, peer(s)))
        print()
        print('| RTT ms | base TPS | W=1 | W=2 | W=4 | W=2 배율 | W=4 배율 |')
        print('|---|---|---|---|---|---|---|')
        for rtt in sorted({s['rtt_ms'] for s in steady.values()}):
            def tps(variant, depth):
                for s in steady.values():
                    if s['rtt_ms'] == rtt and s['variant'] == variant and s['depth'] == depth:
                        return s['caliper']['tps']
            b, w1, w2, w4 = tps('base', 1), tps('pipe', 1), tps('pipe', 2), tps('pipe', 4)
            print('| %d | %s | %s | %s | %s | %s | %s |' % (
                rtt, f(b), f(w1), f(w2), f(w4),
                f(w2 / b, 2) + '×' if b and w2 else '—', f(w4 / b, 2) + '×' if b and w4 else '—'))
        print()

    for mode, title in (('leader-crash', 'leader crash'), ('follower-crash', 'follower crash')):
        group = {n: s for n, s in cells.items() if s.get('mode') == mode}
        if not group:
            continue
        print('### %s\n' % title)
        print('| 셀 | 빌드 | W | Caliper TPS | 실패 | 최대 지연 s | 최장 블록 공백 s | 뷰 체인지 | orderer4 sync 회수 | orderer4 마지막 합의 블록 / 나머지 | 피어의 블록 출처 |')
        print('|---|---|---|---|---|---|---|---|---|---|---|')
        for n, s in group.items():
            c = s['caliper']
            st = stall(s)
            ords = s['orderers']
            vc = max(o['view_changes'] for o in ords.values())
            o4 = ords.get('orderer4', {})
            others = max(o.get('last_block') or 0 for k, o in ords.items() if k != 'orderer4')
            print('| %s | %s | %d | %s | %d | %s | %s | %d | %s | %s / %s | %s |' % (
                n, s['variant'], s['depth'], f(c['tps']), c['fail'], f(c['max_latency_s'], 2),
                f(st.get('longest_gap_s'), 2), vc, o4.get('sync_rounds', '—'), o4.get('last_block'), others, peer(s)))
        print()

    slow = {n: s for n, s in cells.items() if n.startswith(('slow-', 'weak-'))}
    if slow:
        print('### slow or weak follower (orderer4)\n')
        print('| 셀 | 빌드 | W | adaptive depth | Caliper TPS | 평균 지연 s | 실패 | orderer2 blocks/s | 깊이 변경 수(리더) | 블록의 tx − Caliper 성공 | orderer4 sync 회수 | orderer4 마지막 합의 블록 / 나머지 | 피어의 블록 출처 |')
        print('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
        for n, s in slow.items():
            c = s['caliper']
            ords = s['orderers']
            o4 = ords.get('orderer4', {})
            others = max(o.get('last_block') or 0 for k, o in ords.items() if k != 'orderer4')
            dc = max(o.get('depth_changes') or 0 for o in ords.values())
            print('| %s | %s | %d | %s | %s | %s | %d | %s | %d | %s | %s | %s / %s | %s |' % (
                n, s['variant'], s['depth'], 'on' if s.get('adaptive_depth') else 'off', f(c['tps']),
                f(c['avg_latency_s'], 2), c['fail'], f(rate(s, 'blocks_per_s'), 2), dc, surplus(s), o4.get('sync_rounds', '—'),
                o4.get('last_block'), others, peer(s)))
        print()

    batch = {n: s for n, s in cells.items() if n.startswith('batch')}
    if batch:
        print('### adaptive batch (MaxMessageCount 100)\n')
        print('| 셀 | W | adaptive batch | 부하 | Caliper TPS | 평균 지연 s | 최대 지연 s | 실패 | orderer2 blocks/s | tx/block | 피어의 블록 출처 |')
        print('|---|---|---|---|---|---|---|---|---|---|---|')
        for n, s in batch.items():
            c = s['caliper']
            loadd = ('고정 속도 %s tx/s' % s['rate']) if s.get('rate') else ('백로그 %s' % s['load'])
            print('| %s | %d | %s | %s | %s | %s | %s | %d | %s | %s | %s |' % (
                n, s['depth'], 'on' if s.get('adaptive_batch') else 'off', loadd, f(c['tps']), f(c['avg_latency_s'], 2),
                f(c['max_latency_s'], 2), c['fail'], f(rate(s, 'blocks_per_s'), 2), f(rate(s, 'tx_per_block'), 1), peer(s)))
        print()


if __name__ == '__main__':
    main()
