#!/usr/bin/env bash
# The first Fabric measurement: steady cells (round trip time x build and depth) and crash cells.
#   OUT_DIR=<dir> matrix.sh [steady|crash|all]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results}
WHAT=${1:-all}
mkdir -p "$OUT_DIR"
run() { "$HERE/cell.sh" "$@" 2>&1 | tail -1 | tee -a "$OUT_DIR/matrix.log"; }

if [ "$WHAT" = steady ] || [ "$WHAT" = all ]; then
  for rtt in 0 20 50 100; do
    run "steady-rtt$rtt-base" base 1 "$rtt" normal 40
    for depth in 1 2 4; do
      run "steady-rtt$rtt-w$depth" pipe "$depth" "$rtt" normal 40
    done
  done
fi
if [ "$WHAT" = crash ] || [ "$WHAT" = all ]; then
  # base = upstream SmartBFT, exp at depth 1 = "W=1 + resend", pipe at depth 4
  run follower-crash-base base 1 20 follower-crash 90
  run follower-crash-w1-resend exp 1 20 follower-crash 90
  run follower-crash-w4 pipe 4 20 follower-crash 90
  for rep in 1 2; do
    run "leader-crash-base-$rep" base 1 20 leader-crash 90
    run "leader-crash-w1-resend-$rep" exp 1 20 leader-crash 90
    run "leader-crash-w4-$rep" pipe 4 20 leader-crash 90
  done
fi
