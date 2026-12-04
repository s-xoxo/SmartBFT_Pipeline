#!/usr/bin/env bash
# The second Fabric run: the delay is in place before the orderers connect (cell.sh, NETEM_WHEN=early).
#   OUT_DIR=<dir> matrix2.sh [steady|follower|depth|batch|extra|batch2 ...]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results2}
mkdir -p "$OUT_DIR"
run() { "$HERE/cell.sh" "$@" 2>&1 | tail -1 | tee -a "$OUT_DIR/matrix.log"; }

for what in "$@"; do
  case "$what" in
    steady)
      for rtt in 20 50 100; do
        run "steady-rtt$rtt-base" base 1 "$rtt" normal 40
        for depth in 1 2 4; do
          run "steady-rtt$rtt-w$depth" pipe "$depth" "$rtt" normal 40
        done
      done ;;
    follower)
      for rep in 1 2; do
        run "follower-crash-base-$rep" base 1 20 follower-crash 90
        run "follower-crash-w4-$rep" pipe 4 20 follower-crash 90
      done ;;
    depth)
      # orderer 4 is 100 ms further away in each direction; the others are 20 ms apart (round trip)
      SLOW4_MS=100 run slow-follower-w4 pipe 4 20 normal 40
      SLOW4_MS=100 ADAPTIVE_DEPTH=true run slow-follower-w4-adaptive pipe 4 20 normal 40
      # orderer 4 has part of a CPU
      for cpus in 0.3 0.6; do
        CPUS4=$cpus run "weak-follower-cpu$cpus-w4" pipe 4 20 normal 40
        CPUS4=$cpus ADAPTIVE_DEPTH=true run "weak-follower-cpu$cpus-w4-adaptive" pipe 4 20 normal 40
      done ;;
    batch)
      # a channel that allows 100 transactions per block; 50 tps and a backlog of 400
      GENESIS=genesis-b100.block RATE=50 run batch100-rate50-w4 pipe 4 20 normal 40
      GENESIS=genesis-b100.block RATE=50 ADAPTIVE_BATCH=true run batch100-rate50-w4-adaptive pipe 4 20 normal 40
      GENESIS=genesis-b100.block run batch100-load400-w4 pipe 4 20 normal 40
      GENESIS=genesis-b100.block ADAPTIVE_BATCH=true run batch100-load400-w4-adaptive pipe 4 20 normal 40 ;;
    extra)
      # what the baseline does with the same slow follower, and the pipelined pair once more: the peer takes its
      # blocks from one orderer picked at random (peer_source in summary.json), and a cell where that is orderer 4
      # measures the peer waiting for a follower that is synchronizing, not the orderers
      SLOW4_MS=100 run slow-follower-base base 1 20 normal 40
      SLOW4_MS=100 run slow-follower-w4-2 pipe 4 20 normal 40
      SLOW4_MS=100 ADAPTIVE_DEPTH=true run slow-follower-w4-adaptive-2 pipe 4 20 normal 40
      # the tuner at a depth of one, where it has one proposal in flight
      GENESIS=genesis-b100.block run batch100-load400-w1 pipe 1 20 normal 40
      GENESIS=genesis-b100.block ADAPTIVE_BATCH=true run batch100-load400-w1-adaptive pipe 1 20 normal 40 ;;
    batch2)
      # the batch cells again, after the tuner learned to match decisions to proposals at depths above one
      GENESIS=genesis-b100.block RATE=50 ADAPTIVE_BATCH=true run batch100-rate50-w4-adaptive-fix pipe 4 20 normal 40
      GENESIS=genesis-b100.block ADAPTIVE_BATCH=true run batch100-load400-w4-adaptive-fix pipe 4 20 normal 40
      GENESIS=genesis-b100.block ADAPTIVE_BATCH=true run batch100-load400-w4-adaptive-fix-2 pipe 4 20 normal 40
      # the static pair once more, and the slow follower without adaptive depth a third time (the peer took its
      # blocks from orderer 4 in both earlier cells)
      GENESIS=genesis-b100.block run batch100-load400-w4-2 pipe 4 20 normal 40
      SLOW4_MS=100 run slow-follower-w4-3 pipe 4 20 normal 40 ;;
  esac
done
