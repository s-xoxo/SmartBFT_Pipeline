#!/usr/bin/env bash
# The third Fabric run, for the round 11 review (docs/notes/decisions-2026-12-04.md).
#   OUT_DIR=<dir> matrix3.sh [rejoin|ghost|g2off|mmc|mmc500|rate|leader ...]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results3}
mkdir -p "$OUT_DIR"
run() { "$HERE/cell.sh" "$@" 2>&1 | tail -1 | tee -a "$OUT_DIR/matrix.log"; }

for what in "$@"; do
  case "$what" in
    rejoin)
      # does a restarted follower take part in consensus again when blocks come slower than under a full backlog
      RATE=100 run rejoin-rate100-w4 pipe 4 20 follower-crash 90
      RATE=300 run rejoin-rate300-w4 pipe 4 20 follower-crash 90
      RATE=100 run rejoin-rate100-base base 1 20 follower-crash 90 ;;
    ghost)
      # the follower crash again with its address still answering: is the 11 s silence at a depth of one caused
      # by connection attempts that get no answer
      GHOST4=1 run ghost-follower-crash-base base 1 20 follower-crash 90
      GHOST4=1 run ghost-follower-crash-w4 pipe 4 20 follower-crash 90 ;;
    g2off)
      # the tuner without its latency guard (image g2off: guard factor out of reach, tuner changes logged)
      GENESIS=genesis-b100.block ADAPTIVE_BATCH=true run g2off-batch100-load400-w4 g2off 4 20 normal 40 ;;
    mmc)
      # block size against depth: is a deeper pipeline worth anything once blocks may be larger
      for rep in 1 2 3; do
        for rtt in 50 100; do
          for depth in 1 4; do
            run "mmc10-rtt$rtt-w$depth-$rep" pipe "$depth" "$rtt" normal 40
            GENESIS=genesis-b100.block run "mmc100-rtt$rtt-w$depth-$rep" pipe "$depth" "$rtt" normal 40
          done
        done
      done ;;
    mmc500)
      # blocks of up to 500 need a backlog that can fill them
      for depth in 1 4; do
        GENESIS=genesis-b500.block LOAD=2000 run "mmc500-load2000-rtt100-w$depth" pipe "$depth" 100 normal 40
      done ;;
    rate)
      # latency at a given send rate, RTT 100
      for rate in 100 300 500; do
        for depth in 1 4; do
          GENESIS=genesis-b100.block RATE=$rate run "rate$rate-mmc100-rtt100-w$depth" pipe "$depth" 100 normal 40
        done
      done
      RATE=100 run rate100-mmc10-rtt100-w4 pipe 4 100 normal 40 ;;
    leader)
      # the leader crash of the first run again, with the delay in place before the orderers connect
      for rep in 1 2 3; do
        run "leader-crash-base-$rep" base 1 20 leader-crash 90
        run "leader-crash-w1-resend-$rep" exp 1 20 leader-crash 90
        run "leader-crash-w4-$rep" pipe 4 20 leader-crash 90
      done ;;
  esac
done
