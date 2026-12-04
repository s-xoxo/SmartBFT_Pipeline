#!/usr/bin/env bash
# The fourth Fabric run: the three fixes that followed the round 11 review, measured with the image `fix`
# (fix/follower-rejoin, fix/adaptive-batch-guard, fix/processed-request-memory in the SmartBFT fork).
#   OUT_DIR=<dir> matrix4.sh [rejoin|batch|dup|sanity|ab ...]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results4}
mkdir -p "$OUT_DIR"
run() { "$HERE/cell.sh" "$@" 2>&1 | tail -1 | tee -a "$OUT_DIR/matrix.log"; }

for what in "$@"; do
  case "$what" in
    rejoin)
      # a restarted follower: does it take part in consensus again, and does it stop synchronizing
      GHOST4=1 run fix-ghost-follower-crash-w4 fix 4 20 follower-crash 90
      RATE=300 run fix-rejoin-rate300-w4 fix 4 20 follower-crash 90
      RATE=100 run fix-rejoin-rate100-w4 fix 4 20 follower-crash 90 ;;
    batch)
      # the adaptive batch under a backlog against the static batch, MaxMessageCount 100
      for rep in 1 2; do
        GENESIS=genesis-b100.block ADAPTIVE_BATCH=true run "fix-batch100-load400-w4-adaptive-$rep" fix 4 20 normal 40
        GENESIS=genesis-b100.block run "fix-batch100-load400-w4-static-$rep" fix 4 20 normal 40
      done
      GENESIS=genesis-b100.block ADAPTIVE_BATCH=true run fix-batch100-load400-w1-adaptive fix 1 20 normal 40
      GENESIS=genesis-b100.block RATE=50 ADAPTIVE_BATCH=true run fix-batch100-rate50-w4-adaptive fix 4 20 normal 40 ;;
    dup)
      # one slow follower: are requests still ordered twice
      for rep in 1 2; do
        SLOW4_MS=100 run "fix-slow-follower-w4-$rep" fix 4 20 normal 40
      done ;;
    sanity)
      # the steady cells of the first run once more: nothing else moved
      run fix-rtt20-w1 fix 1 20 normal 40
      run fix-rtt20-w4 fix 4 20 normal 40
      run fix-rtt100-w4 fix 4 100 normal 40 ;;
    ab)
      # the steady cells with the image before the fixes (pipe) and after (fix), taken in turn, with nothing
      # else running on the host: the sanity cells above were measured while a test suite ran and are not valid
      for rep in 1 2 3 4; do
        run "ab-rtt20-w1-pipe-$rep" pipe 1 20 normal 40
        run "ab-rtt20-w1-fix-$rep" fix 1 20 normal 40
      done
      for rep in 1 2 3 4; do
        run "ab-rtt20-w4-pipe-$rep" pipe 4 20 normal 40
        run "ab-rtt20-w4-fix-$rep" fix 4 20 normal 40
      done ;;
  esac
done
