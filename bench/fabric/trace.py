#!/usr/bin/env python3
"""Reads the event traces of a cell made with TRACE=1 (the orderer image `trace`) and writes trace-summary.json.

    trace.py <cell dir>                 the summary of one cell
    trace.py --table <cell dir> ...     the summaries of several cells side by side (before and after a change)

The events and their fields are documented where they are emitted: pkg/trace of the SmartBFT branch diag/trace and
the Fabric branch diag/trace. Every time in the summary is in milliseconds unless its key says otherwise. All the
orderers of a cell run on one kernel, so a timestamp of one is comparable with a timestamp of another.

What is measured, per sequence of the steady part of the load (5 s after its start to 2 s before its end):
  messages      what every node handed to the transport (tx) and what reached its state machine (rx), by type
  path          where the time of a sequence goes on the leader and on the followers, from the pre-prepare to the
                delivery, in the order of the protocol
  quorum        when the vote that completes a quorum arrived, and when the state machine counted the quorum
  rx_wait       from the transport handing a message to the view until the view's goroutine took it
  transit       from the sender handing a message to its transport until the receiver's transport handed it over
  hol           from the commit quorum of a sequence until its delivery began: the wait for the sequences before it
  wal, send_queue, proposer, view_busy, sched_late, submit, cgroup: what is not consensus
  encode        wire encodings of consensus messages (event mar), per sequence and per message handed to the transport
  runtime       the Go runtime's own counters (event rt, once a second): allocation, garbage collection, goroutines,
                and how long a runnable goroutine waited for a processor
"""
import datetime
import glob
import gzip
import json
import os
import sys
from collections import defaultdict

KEYS = [  # the rows of --table: (label, path into the summary)
    ('blocks/s', 'rates.blocks_per_s'), ('tx/s', 'rates.tx_per_s'), ('tx/block', 'rates.tx_per_block'),
    ('in flight on the leader (mean)', 'proposer.in_flight_mean'), ('leader: batch wait p50', 'proposer.batch_wait.p50'),
    ('leader: propose to delivered p50', 'leader_path.total.p50'), ('leader: propose to delivered p95', 'leader_path.total.p95'),
    ('  proposal verified and persisted', 'leader_path.proposal.p50'), ('  until the quorum of prepares arrived', 'leader_path.prepare_arrival.p50'),
    ('  until it was counted', 'leader_path.prepare_detect.p50'), ('  signed and persisted', 'leader_path.prepared.p50'),
    ('  until the quorum of commits arrived', 'leader_path.commit_arrival.p50'), ('  until it was verified and counted', 'leader_path.commit_detect.p50'),
    ('  wait for earlier sequences', 'leader_path.hol.p50'), ('  delivery', 'leader_path.deliver.p50'),
    ('follower: pre-prepare to delivered p50', 'follower_path.total.p50'),
    ('transit pre-prepare p50', 'transit.pre-prepare.p50'), ('transit pre-prepare p95', 'transit.pre-prepare.p95'),
    ('transit prepare p50', 'transit.prepare.p50'), ('transit prepare p95', 'transit.prepare.p95'),
    ('transit commit p50', 'transit.commit.p50'), ('transit commit p95', 'transit.commit.p95'),
    ('rx wait p50', 'rx_wait.all.p50'), ('rx wait p95', 'rx_wait.all.p95'), ('rx wait p99', 'rx_wait.all.p99'),
    ('hol p50 (all nodes)', 'hol.p50'), ('hol p95 (all nodes)', 'hol.p95'), ('hol mean (all nodes)', 'hol.mean'),
    ('fsync p50', 'wal.fsync.p50'), ('fsync p95', 'wal.fsync.p95'), ('fsync p99', 'wal.fsync.p99'),
    ('send queue wait p50', 'send_queue.wait.p50'), ('send queue wait p99', 'send_queue.wait.p99'), ('send queue longest', 'send_queue.longest'),
    ('send call p50', 'send_queue.send.p50'), ('send call p99', 'send_queue.send.p99'),
    ('view goroutine busy, leader', 'view_busy.leader'), ('view goroutine busy, followers (median)', 'view_busy.followers_median'),
    ('goroutine wake-up late p50', 'sched_late.p50'), ('goroutine wake-up late p99', 'sched_late.p99'),
    ('submit p50', 'submit.ns.p50'), ('submit p99', 'submit.ns.p99'), ('submits/s per orderer', 'submit.per_s_per_orderer'),
    ('messages sent per sequence (cluster)', 'messages.cluster_sent_per_seq'), ('bytes sent per sequence (cluster)', 'messages.cluster_bytes_per_seq'),
    ('CPU cores used, orderers', 'cgroup.orderer_cores'), ('CPU cores used, peer', 'cgroup.peer_cores'),
    ('CPU ms per block, all orderers', 'cgroup.orderer_cpu_ms_per_block'),
    ('commit signatures verified per sequence per node', 'sigv.per_seq_per_node'),
    ('wire encodings per sequence (cluster)', 'encode.per_seq'), ('wire encodings per message sent', 'encode.per_message_sent'),
    ('allocated kB per block (all orderers)', 'runtime.alloc_kb_per_block'), ('allocated objects per block', 'runtime.alloc_objects_per_block'),
    ('GC CPU ms per block', 'runtime.gc_cpu_ms_per_block'), ('GC cores (all orderers)', 'runtime.gc_cores'),
    ('goroutines per orderer (median)', 'runtime.goroutines_median'), ('goroutines per orderer (max)', 'runtime.goroutines_max'),
    ('runnable goroutine wait p50 (us)', 'runtime.sched_wait_p50_us'), ('runnable goroutine wait p99 (us)', 'runtime.sched_wait_p99_us'),
    ('times a goroutine became runnable, per block', 'runtime.sched_waits_per_block'),
    ('time stalled for CPU, orderers (median %)', 'cgroup.orderer_cpu_some_pct_median'),
    ('time stalled for IO, orderers (median %)', 'cgroup.orderer_io_some_pct_median'),
    ('time stalled for CPU, peer (%)', 'cgroup.peer_cpu_some_pct'),
    ('VM: processors busy (of vm.cpus)', 'vm.busy_cores'), ('VM: of which kernel network work (softirq)', 'vm.softirq_cores'),
    ('VM: some task waited for a processor (%)', 'vm.cpu_some_pct'),
]
TYPES = {1: 'pre-prepare', 2: 'prepare', 3: 'commit', 0: 'other'}


def dist(values, scale=1e6):
    """p50, p95, p99, mean and max of nanosecond values, in milliseconds."""
    if not values:
        return {'n': 0}
    v = sorted(values)
    at = lambda q: round(v[min(len(v) - 1, int(q * len(v)))] / scale, 3)
    return {'n': len(v), 'p50': at(0.5), 'p95': at(0.95), 'p99': at(0.99), 'mean': round(sum(v) / len(v) / scale, 3), 'max': round(v[-1] / scale, 3)}


class Node:
    def __init__(self, path):
        self.propose, self.ppstore, self.prop, self.prepq, self.prepd = {}, {}, {}, {}, {}
        self.commitq, self.dlv, self.app = {}, {}, {}
        self.rx, self.tx, self.sq, self.sub, self.wal, self.sigv, self.loop, self.sched = [], [], [], [], [], [], [], []
        self.mar, self.rt, self.sm, self.rxbusy = [], [], [], []
        opener = gzip.open if path.endswith('.gz') else open
        with opener(path, 'rt') as f:
            for line in f:
                p = line.rstrip('\n').split(',')
                if len(p) < 3:
                    continue
                try:
                    ts, kind = int(p[0]), p[1]
                    if kind == 'sq':
                        self.sq.append((ts, p[2]) + tuple(int(x) for x in p[3:]))
                        continue
                    a = [int(x) for x in p[2:]]
                except ValueError:
                    continue  # a line cut short by the end of the run
                if kind == 'rx' and len(a) in (8, 9):
                    self.rx.append((ts, *a[:8]))    # type, view, seq, sender, bytes, wait, source, queue
                    self.rxbusy.append(a[8] if len(a) == 9 else None)  # the part of the wait the view goroutine was busy
                elif kind == 'sm' and len(a) == 20:
                    self.sm.append((ts, *a))        # the counters of traceSM (view.go of diag/p2-*)
                elif kind == 'tx' and len(a) == 5:
                    self.tx.append((ts, *a))        # type, view, seq, dest, bytes
                elif kind == 'sched':
                    self.sched.append((ts, a[0]))
                elif kind == 'sub' and len(a) == 3:
                    self.sub.append((ts, *a))
                elif kind == 'walsync' and len(a) == 2:
                    self.wal.append((ts, *a))
                elif kind == 'sigv' and len(a) == 3:
                    self.sigv.append((ts, *a))
                elif kind == 'mar' and len(a) == 1:
                    self.mar.append((ts, a[0]))     # bytes of one wire encoding of a consensus message
                elif kind == 'rt' and len(a) == 9:
                    self.rt.append((ts, *a))        # goroutines, alloc bytes, alloc objects, gc cpu ns, gc cycles, live heap, sched p50, p99, waits
                elif kind == 'loop' and len(a) == 4:
                    self.loop.append((ts, *a))
                elif kind in ('propose', 'prop', 'prepd', 'commitq', 'dlv', 'app'):
                    getattr(self, kind).setdefault(a[0], (ts, *a[1:]))
                elif kind in ('ppstore', 'prepq'):
                    getattr(self, kind).setdefault(a[0], ts)


def cgroup(path):
    out, section = {}, None
    for line in open(path):
        line = line.strip()
        if line.startswith('== '):
            section = line[3:]
        elif section == 'cpu.stat' and line.startswith('usage_usec'):
            out['cpu_usec'] = int(line.split()[1])
        elif section in ('cpu.pressure', 'io.pressure') and line.startswith('some'):
            out[section.split('.')[0] + '_some_usec'] = int(line.split('total=')[1])
    return out


def summarize(cell):
    meta = json.load(open(cell + '/cell.json'))
    n, depth = meta['orderers'] if isinstance(meta['orderers'], int) else len(meta['orderers']), meta['depth']
    f = (n - 1) // 3
    quorum = -(-(n + f + 1) // 2)
    nodes = {}
    for path in glob.glob(cell + '/trace-orderer*.csv*'):
        nodes[int(os.path.basename(path).split('orderer')[1].split('.')[0])] = Node(path)
    assert len(nodes) == n, (len(nodes), n)
    leader = max(nodes, key=lambda i: len(nodes[i].propose))
    lead = nodes[leader]

    stamp = lambda name: int(datetime.datetime.strptime(open(cell + '/' + name).read().strip() + '+0000', '%Y-%m-%d %H:%M:%S.%f%z').timestamp() * 1e9)
    load_start, load_end = stamp('load-start'), stamp('load-end')
    loaded = sorted((v[0], s) for s, v in lead.propose.items() if v[0] >= load_start and v[3] >= 2)
    begin, end = loaded[0][0] + 5_000_000_000, loaded[-1][0] - 2_000_000_000
    seqs = [s for t, s in loaded if begin <= t <= end and s in lead.dlv]
    seqset = set(seqs)
    seconds = (end - begin) / 1e9
    inwin = lambda ts: begin <= ts <= end
    out = {'cell': meta['name'], 'orderers': n, 'depth': depth, 'quorum': quorum, 'rtt_ms': meta['rtt_ms'], 'leader': leader,
           'window': {'seconds': round(seconds, 2), 'sequences': len(seqs), 'begin_ns': begin, 'end_ns': end}}

    txs = sum(lead.propose[s][3] for s in seqs)
    out['rates'] = {'blocks_per_s': round(len(seqs) / seconds, 2), 'tx_per_s': round(txs / seconds, 1), 'tx_per_block': round(txs / len(seqs), 2)}

    # messages per sequence: handed to the transport and received by the state machine
    msgs = {}
    sent = defaultdict(lambda: [0, 0])
    recv = defaultdict(lambda: [0, 0])
    for i, node in nodes.items():
        role = 'leader' if i == leader else 'follower'
        for ts, kind, view, seq, dest, size in node.tx:
            if seq in seqset:
                e = sent[(role, kind)]; e[0] += 1; e[1] += size
        for ts, kind, view, seq, sender, size, wait, source, queue in node.rx:
            if seq in seqset and sender != i:
                e = recv[(role, kind)]; e[0] += 1; e[1] += size
    per = lambda table, role, count: {TYPES[k]: {'count': round(table[(role, k)][0] / len(seqs) / count, 2), 'bytes': round(table[(role, k)][1] / len(seqs) / count)}
                                      for k in (1, 2, 3) if (role, k) in table}
    msgs['leader_sent_per_seq'], msgs['follower_sent_per_seq'] = per(sent, 'leader', 1), per(sent, 'follower', n - 1)
    msgs['leader_received_per_seq'], msgs['follower_received_per_seq'] = per(recv, 'leader', 1), per(recv, 'follower', n - 1)
    msgs['cluster_sent_per_seq'] = round(sum(v[0] for v in sent.values()) / len(seqs), 1)
    msgs['cluster_bytes_per_seq'] = round(sum(v[1] for v in sent.values()) / len(seqs))
    msgs['cluster_sent_per_seq_by_type'] = {TYPES[k]: round(sum(v[0] for (r, t), v in sent.items() if t == k) / len(seqs), 1) for k in (1, 2, 3)}
    msgs['cluster_bytes_per_seq_by_type'] = {TYPES[k]: round(sum(v[1] for (r, t), v in sent.items() if t == k) / len(seqs)) for k in (1, 2, 3)}
    msgs['expected_cluster_sent_per_seq'] = 2 * n * (n - 1) + (n - 1)
    out['messages'] = msgs

    # the path of a sequence on every node, and the quorums
    paths = {'leader': defaultdict(list), 'follower': defaultdict(list)}
    hol, hol_pos, behind = [], defaultdict(list), []
    rx_wait, rx_queue, backlog = defaultdict(list), [], 0
    transit = defaultdict(list)
    first_tx = {}
    for i, node in nodes.items():
        for ts, kind, view, seq, dest, size in node.tx:
            if seq in seqset:
                first_tx.setdefault((i, dest, kind, seq), ts)
    for i, node in nodes.items():
        role = 'leader' if i == leader else 'follower'
        votes = {2: defaultdict(list), 3: defaultdict(list)}
        seen = set()
        for ts, kind, view, seq, sender, size, wait, source, queue in node.rx:
            if seq not in seqset:
                continue
            handed = ts - wait
            if sender != i:
                rx_wait[kind].append(wait); rx_wait['all'].append(wait); rx_queue.append(queue); backlog += source
                key = (sender, i, kind, seq)
                if key in first_tx and key not in seen:
                    seen.add(key); transit[kind].append(handed - first_tx[key])
                if kind in votes:
                    votes[kind][seq].append(handed)
        p = paths[role]
        for seq in seqs:
            if not all(seq in d for d in (node.prop, node.prepq, node.prepd, node.commitq, node.dlv)):
                continue
            start = node.propose[seq][0] - node.propose[seq][2] if role == 'leader' else node.ppstore.get(seq)
            prepares, commits = sorted(votes[2][seq]), sorted(votes[3][seq])
            if start is None or len(prepares) < quorum - 1 or len(commits) < quorum - 1:
                continue
            prop_end, prepq, (prepd, sign, wal2), (commitq, pos), (dlv_end, decide) = node.prop[seq][0], node.prepq[seq], node.prepd[seq], node.commitq[seq], node.dlv[seq]
            pa, ca = prepares[quorum - 2], commits[quorum - 2]
            p['proposal'].append(prop_end - start)                  # verified, persisted (and assembled, on the leader)
            p['proposal_verify'].append(node.prop[seq][1]); p['proposal_wal'].append(node.prop[seq][2])
            p['prepare_arrival'].append(max(0, pa - prop_end))      # until the vote that completes the quorum arrived
            p['prepare_detect'].append(prepq - max(pa, prop_end))   # until the state machine counted the quorum
            p['prepared'].append(prepd - prepq)                     # commit signed and persisted
            p['prepared_sign'].append(sign); p['prepared_wal'].append(wal2)
            p['commit_arrival'].append(max(0, ca - prepd))
            p['commit_detect'].append(commitq - max(ca, prepd))     # signatures verified, quorum counted
            p['hol'].append(dlv_end - decide - commitq)             # wait for the sequences before it
            p['deliver'].append(decide)
            p['total'].append(dlv_end - start)
            p['prepare_phase'].append(prepq - prop_end); p['commit_phase'].append(commitq - prepd)
            hol.append(dlv_end - decide - commitq); hol_pos[min(pos, 8)].append(dlv_end - decide - commitq)
            if role == 'follower':
                behind.append(dlv_end - lead.dlv[seq][0])
    for role in paths:
        out[role + '_path'] = {k: dist(v) for k, v in paths[role].items()}
    out['quorum'] = {'prepare_phase': {r: out[r + '_path'].get('prepare_phase') for r in paths}, 'commit_phase': {r: out[r + '_path'].get('commit_phase') for r in paths},
                     'prepare_detect': {r: out[r + '_path'].get('prepare_detect') for r in paths}, 'commit_detect': {r: out[r + '_path'].get('commit_detect') for r in paths}}
    out['rx_wait'] = {TYPES.get(k, k): dist(v) for k, v in rx_wait.items()}
    out['rx_wait']['from_backlog_share'] = round(backlog / max(1, len(rx_wait['all'])), 4)
    out['rx_wait']['queue_longest'] = max(rx_queue) if rx_queue else 0
    out['transit'] = {TYPES[k]: dist(v) for k, v in transit.items()}
    out['hol'] = dist(hol)
    out['hol']['by_position'] = {str(k): dist(v) for k, v in sorted(hol_pos.items())}
    out['hol']['committed_out_of_order_share'] = round(sum(len(v) for k, v in hol_pos.items() if k > 0) / max(1, len(hol)), 4)
    out['follower_behind_leader'] = dist(behind)

    # what is not consensus
    fsync = [ns for i in nodes for ts, ns, size in nodes[i].wal if inwin(ts)]
    out['wal'] = {'fsync': dist(fsync), 'fsyncs_per_s_per_node': round(len(fsync) / seconds / n, 1),
                  'fsync_time_share_per_node': round(sum(fsync) / 1e9 / seconds / n, 4)}
    sq = [e for i in nodes for e in nodes[i].sq if inwin(e[0])]
    out['send_queue'] = {'wait': dist([e[2] for e in sq]), 'send': dist([e[3] for e in sq]), 'longest': max([e[4] for e in sq] or [0]),
                         'sends_per_s_per_node': round(len(sq) / seconds / n, 1)}
    events = sorted([(v[0] - v[2], 1) for s, v in lead.propose.items()] + [(v[0], -1) for s, v in lead.dlv.items() if s in lead.propose])
    level, last, area, full = 0, None, 0, 0
    for ts, step in events:
        if last is not None and inwin(ts) and inwin(last):
            area += level * (ts - last); full += (ts - last) if level >= depth else 0
        level, last = level + step, ts
    out['proposer'] = {'batch_wait': dist([lead.propose[s][1] for s in seqs]), 'assemble': dist([lead.propose[s][2] for s in seqs]),
                       'in_flight_mean': round(area / (end - begin), 2), 'time_at_full_depth_share': round(full / (end - begin), 4),
                       'batch_size': dist([lead.propose[s][3] for s in seqs], 1)}
    busy = {}
    for i, node in nodes.items():
        rows = [r for r in node.loop if inwin(r[0])]
        if len(rows) > 1:
            busy[i] = round(sum(r[2] + r[3] + r[4] for r in rows[1:]) / (rows[-1][0] - rows[0][0]), 4)
    followers = sorted(v for i, v in busy.items() if i != leader)
    out['view_busy'] = {'leader': busy.get(leader), 'followers_median': followers[len(followers) // 2] if followers else None, 'followers_max': followers[-1] if followers else None}
    out['sched_late'] = dist([ns for i in nodes for ts, ns in nodes[i].sched if inwin(ts)])
    sub = [e for i in nodes for e in nodes[i].sub if inwin(e[0])]
    out['submit'] = {'ns': dist([e[1] for e in sub]), 'per_s_per_orderer': round(len(sub) / seconds / n, 1), 'failed': sum(e[3] for e in sub)}
    out['sigv'] = {'ns': dist([e[3] for i in nodes for e in nodes[i].sigv if e[1] in seqset]),
                   'per_seq_per_node': round(sum(1 for i in nodes for e in nodes[i].sigv if e[1] in seqset) / len(seqs) / n, 2)}
    out['app'] = {'deliver': dist([v[1] for i in nodes for s, v in nodes[i].app.items() if s in seqset]),
                  'pool_remove': dist([v[2] for i in nodes for s, v in nodes[i].app.items() if s in seqset])}

    # the state machine (traces of the Phase 2 builds only): how often it passes over the window and for what
    sm_rows = {i: [r for r in nodes[i].sm if inwin(r[0])] for i in nodes}
    sm_rows = {i: rows for i, rows in sm_rows.items() if len(rows) > 1}
    if sm_rows:
        names = ['msgs', 'sigs', 'passes', 'idle', 'ns_idle', 'windows', 'slots', 'step_prep', 'step_commit', 'votes_prep', 'votes_commit',
                 'ns_prop', 'ns_prepared', 'ns_deliver', 'ns_broadcast', 'prev_seq', 'late_prep', 'late_commit', 'surplus', 'early']
        def machine(ids):
            tot, span, busy_ns = defaultdict(int), 0, 0
            for i in ids:
                rows = sm_rows[i]
                span += rows[-1][0] - rows[0][0]
                for r in rows[1:]:
                    for k, name in enumerate(names):
                        tot[name] += r[1 + k]
                loops = [r for r in nodes[i].loop if rows[0][0] < r[0] <= rows[-1][0]]
                busy_ns += sum(r[2] + r[3] + r[4] for r in loops)
                tot['ns_pass'] += sum(r[4] for r in loops)
            blocks = len(seqs) / seconds * span / 1e9  # blocks delivered while these nodes were counted, summed over the nodes
            per = lambda name: round(tot[name] / blocks, 2)
            share = lambda name: round(tot[name] / max(1, busy_ns), 4)
            rest = tot['ns_pass'] - tot['ns_prop'] - tot['ns_prepared'] - tot['ns_deliver'] - tot['ns_broadcast']
            return {'events_per_block': per('msgs') + per('sigs'), 'messages_per_block': per('msgs'), 'verified_per_block': per('sigs'),
                    'passes_per_block': per('passes'), 'passes_per_message': round(tot['passes'] / max(1, tot['msgs']), 3),
                    'idle_pass_share': round(tot['idle'] / max(1, tot['passes']), 4),
                    'idle_pass_us': round(tot['ns_idle'] / max(1, tot['idle']) / 1e3, 2),
                    'window_walks_per_block': per('windows'), 'slots_looked_at_per_block': per('slots'),
                    'slots_per_walk': round(tot['slots'] / max(1, tot['windows']), 2),
                    'step_prepares_per_block': per('step_prep'), 'step_commits_per_block': per('step_commit'),
                    'prepares_counted_per_block': per('votes_prep'), 'commits_verified_per_block': per('votes_commit'),
                    'messages_for_delivered_per_block': per('prev_seq'), 'late_prepares_per_block': per('late_prep'),
                    'late_commits_per_block': per('late_commit'), 'surplus_commits_per_block': per('surplus'), 'early_votes_per_block': per('early'),
                    'busy_share': round(busy_ns / max(1, span), 4),
                    'of_busy': {'proposal': share('ns_prop'), 'sign_and_save_commit': share('ns_prepared'), 'deliver': share('ns_deliver'),
                                'broadcast': share('ns_broadcast'), 'idle_passes': share('ns_idle'),
                                'rest_of_passes': round(rest / max(1, busy_ns), 4),
                                'taking_events_in': round((busy_ns - tot['ns_pass']) / max(1, busy_ns), 4)},
                    'ms_per_block': {'busy': round(busy_ns / blocks / 1e6, 3), 'idle_passes': round(tot['ns_idle'] / blocks / 1e6, 4),
                                     'rest_of_passes': round(rest / blocks / 1e6, 4)}}
        out['state_machine'] = {'leader': machine([leader]) if leader in sm_rows else None,
                                'followers': machine([i for i in sm_rows if i != leader])}
        # the wait of a message, split: while the view goroutine worked on earlier events, and after it was free
        split = [(w, b) for i in nodes for (ts, kind, view, seq, sender, size, w, source, queue), b in zip(nodes[i].rx, nodes[i].rxbusy)
                 if seq in seqset and sender != i and b is not None]
        if split:
            total = sum(w for w, b in split)
            out['rx_wait']['while_view_busy'] = dist([b for w, b in split])
            out['rx_wait']['after_view_free'] = dist([w - b for w, b in split])
            out['rx_wait']['busy_share_of_wait'] = round(sum(b for w, b in split) / max(1, total), 4)
            out['rx_wait']['arrived_while_busy_share'] = round(sum(1 for w, b in split if b > 0) / len(split), 4)
        # how many passes a drain of the queue would leave: a run of messages taken with others already waiting is one pass
        runs = taken = 0
        for i in nodes:
            prev = 0
            for ts, kind, view, seq, sender, size, w, source, queue in nodes[i].rx:
                if not inwin(ts) or source:
                    continue
                taken += 1
                runs += prev == 0
                prev = queue
        out['rx_wait']['taken_with_more_waiting_share'] = round(1 - runs / max(1, taken), 4)

    # wire encodings of consensus messages, and what the Go runtime reports (traces of the Phase 1 builds only)
    mar = [e for i in nodes for e in nodes[i].mar if inwin(e[0])]
    sent_in_window = sum(1 for i in nodes for e in nodes[i].tx if inwin(e[0]))
    if mar:
        out['encode'] = {'per_seq': round(len(mar) / len(seqs), 2), 'bytes_per_seq': round(sum(e[1] for e in mar) / len(seqs)),
                         'per_message_sent': round(len(mar) / max(1, sent_in_window), 4)}
    rt = {i: [r for r in nodes[i].rt if inwin(r[0])] for i in nodes}
    rt = {i: rows for i, rows in rt.items() if len(rows) > 1}
    if rt:
        span = lambda rows: (rows[-1][0] - rows[0][0]) / 1e9
        rate = lambda col: sum((rows[-1][col] - rows[0][col]) / span(rows) for rows in rt.values())  # of all the orderers, per second
        blocks_per_s = len(seqs) / seconds
        samples = [r for rows in rt.values() for r in rows]
        mid = lambda v: sorted(v)[len(v) // 2]
        out['runtime'] = {'goroutines_median': mid([r[1] for r in samples]), 'goroutines_max': max(r[1] for r in samples),
                          'alloc_mb_per_s': round(rate(2) / 1e6, 2), 'alloc_kb_per_block': round(rate(2) / 1e3 / blocks_per_s, 1),
                          'alloc_objects_per_block': round(rate(3) / blocks_per_s), 'gc_cores': round(rate(4) / 1e9, 4),
                          'gc_cpu_ms_per_block': round(rate(4) / 1e6 / blocks_per_s, 3), 'gc_cycles_per_s_per_node': round(rate(5) / len(rt), 2),
                          'live_heap_mb_median': round(mid([r[6] for r in samples]) / 1e6, 1),
                          'sched_wait_p50_us': round(mid([r[7] for r in samples]) / 1e3, 1), 'sched_wait_p99_us': round(mid([r[8] for r in samples]) / 1e3, 1),
                          'sched_wait_p99_us_max': round(max(r[8] for r in samples) / 1e3, 1),
                          'sched_waits_per_block': round(sum(sum(r[9] for r in rows[1:]) / span(rows) for rows in rt.values()) / blocks_per_s)}

    # the kernel's accounting of every container over the whole load, not only its steady part
    wall = (load_end - load_start) / 1e3  # microseconds
    cg = {}
    for path in glob.glob(cell + '/cg-end-*.txt'):
        name = os.path.basename(path)[7:-4]
        a, b = cgroup(path.replace('cg-end-', 'cg-start-')), cgroup(path)
        if 'cpu_usec' in a and 'cpu_usec' in b:
            cg[name] = {'cores': round((b['cpu_usec'] - a['cpu_usec']) / wall, 3),
                        'cpu_some_pct': round(100 * (b.get('cpu_some_usec', 0) - a.get('cpu_some_usec', 0)) / wall, 2),
                        'io_some_pct': round(100 * (b.get('io_some_usec', 0) - a.get('io_some_usec', 0)) / wall, 2)}
    orderers = [v for k, v in cg.items() if k.startswith('orderer')]
    med = lambda key: sorted(v[key] for v in orderers)[len(orderers) // 2] if orderers else None
    out['cgroup'] = {'orderer_cores': round(sum(v['cores'] for v in orderers), 2), 'peer_cores': cg.get('peer0', {}).get('cores'),
                     'leader_cores': cg.get('orderer%d' % leader, {}).get('cores'),
                     'orderer_cpu_some_pct_median': med('cpu_some_pct'), 'orderer_io_some_pct_median': med('io_some_pct'),
                     'peer_cpu_some_pct': cg.get('peer0', {}).get('cpu_some_pct'), 'containers': cg}
    delivered = sum(1 for s, v in lead.dlv.items() if load_start <= v[0] <= load_end)  # blocks of the whole load
    if orderers and delivered:
        out['cgroup']['orderer_cpu_ms_per_block'] = round(sum(v['cores'] for v in orderers) * wall / 1e3 / delivered, 2)
        out['cgroup']['blocks_in_load'] = delivered
    # the whole VM: processors busy (softirq is the kernel's network work, which no container is charged for)
    try:
        vm = []
        for when in ('start', 'end'):
            lines = open('%s/vm-%s.txt' % (cell, when)).read().split('\n')
            ticks = [int(x) for x in lines[0].split()[1:]]
            some = int([l for l in lines if l.startswith('some')][0].split('total=')[1])
            vm.append((ticks, int(lines[1]), some))
        d = [b - a for a, b in zip(vm[0][0], vm[1][0])]
        total, ncpu = sum(d[:8]), vm[1][1]
        share = lambda x: round(ncpu * x / total, 2)
        out['vm'] = {'cpus': ncpu, 'busy_cores': share(total - d[3] - d[4]), 'user_cores': share(d[0] + d[1]), 'system_cores': share(d[2]),
                     'softirq_cores': share(d[5] + d[6]), 'iowait_cores': share(d[4]), 'steal_cores': share(d[7]),
                     'cpu_some_pct': round(100 * (vm[1][2] - vm[0][2]) / wall, 1)}
    except (OSError, IndexError, ValueError, ZeroDivisionError):
        pass
    json.dump(out, open(cell + '/trace-summary.json', 'w'), indent=1)
    return out


def get(d, path):
    for k in path.split('.'):
        d = d.get(k) if isinstance(d, dict) else None
    return d


def table(cells):
    sums = [json.load(open(c + '/trace-summary.json')) for c in cells]
    print('| |' + '|'.join(s['cell'] for s in sums) + '|')
    print('|---|' + '---:|' * len(sums))
    for label, path in KEYS:
        print('|' + label + '|' + '|'.join(str(get(s, path)) for s in sums) + '|')


if __name__ == '__main__':
    if sys.argv[1] == '--table':
        table(sys.argv[2:])
    else:
        s = summarize(sys.argv[1].rstrip('/'))
        print('%-22s trace: %.1f blocks/s, leader total p50 %.0f ms (prepare %.0f, commit %.0f, hol %.1f), transit p50 pp %.0f prep %.0f commit %.0f, rx wait p95 %.1f, fsync p50 %.2f' % (
            s['cell'], s['rates']['blocks_per_s'], s['leader_path']['total']['p50'], s['leader_path']['prepare_phase']['p50'], s['leader_path']['commit_phase']['p50'],
            s['leader_path']['hol']['p50'], s['transit']['pre-prepare']['p50'], s['transit']['prepare']['p50'], s['transit']['commit']['p50'], s['rx_wait']['all']['p95'], s['wal']['fsync']['p50']))
