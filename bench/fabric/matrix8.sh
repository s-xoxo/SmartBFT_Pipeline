#!/usr/bin/env bash
# The eighth Fabric run: where the time of a sequence goes. The image `trace` (the pipeline build with the event
# trace of the branches diag/trace) with 4, 8 and 16 orderers at depth 1 and 4, and 16 orderers at depth 1, 2, 4
# and 8; a round trip time of 50 ms, a fixed backlog. Depth 1 of this build stands in for the original protocol.
# Every cell keeps the trace of every orderer, the CPU and IO accounting of every container and trace-summary.json
# (trace.py). `profile` repeats 8 and 16 orderers at depth 4 with a CPU profile of orderers 1 (the leader) and 2.
#   OUT_DIR=<dir> matrix8.sh [nodes] [depth] [profile] [local] [ramdisk] [again]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results8} TRACE=1
mkdir -p "$OUT_DIR"
run() { "$HERE/cell.sh" "$@" 2>&1 | tail -2 | tee -a "$OUT_DIR/matrix.log"; }

for what in "$@"; do
  case "$what" in
    nodes)
      for n in 4 8 16; do
        N=$n run "n$n-w1" trace 1 50 normal 40
        N=$n run "n$n-w4" trace 4 50 normal 40
      done ;;
    depth)
      N=16 run "n16-w2" trace 2 50 normal 40
      N=16 run "n16-w8" trace 8 50 normal 40 ;;
    profile)
      for n in 8 16; do N=$n PROFILE="1 2" run "n$n-w4-prof" trace 4 50 normal 40; done ;;
    local)  # no delay between the orderers: what the host itself can order
      for n in 8 16; do N=$n run "n$n-w4-rtt0" trace 4 0 normal 40; done ;;
    ramdisk)  # diagnosis: an fsync of the orderers costs nothing, which separates the disk from the CPU
      for n in 8 16; do N=$n RAMDISK=1 run "n$n-w4-ram" trace 4 50 normal 40; done ;;
    again)  # the two cells the analysis rests on, once more, with the accounting of the whole VM and the host
      for n in 8 16; do N=$n run "n$n-w4-b" trace 4 50 normal 40; done ;;
    *) echo "unknown: $what" >&2; exit 1 ;;
  esac
done
echo MATRIX8-DONE
