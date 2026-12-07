#!/usr/bin/env bash
# The seventh Fabric run: the number of orderers. The baseline against the image `sync` at depth 4, with 4, 8 and
# 16 orderers (setup-n.sh 8 16 first), a round trip time of 50 ms, under a fixed backlog and at a fixed rate
# below the capacity of the baseline. Every cell keeps the latency of every transaction (p50, p95, p99).
#   OUT_DIR=<dir> REPS=<n> RATE=<tps> matrix7.sh [nodes ...]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results7}
RATE=${RATE:-50}
mkdir -p "$OUT_DIR"
run() { "$HERE/cell.sh" "$@" 2>&1 | tail -1 | tee -a "$OUT_DIR/matrix.log"; }

for what in "$@"; do
  case "$what" in
    nodes)
      for rep in $(seq 1 "${REPS:-3}"); do
        for n in 4 8 16; do
          N=$n RATE= run "n$n-base-load-$rep" base 1 50 normal 40
          N=$n RATE= run "n$n-w4-load-$rep" sync 4 50 normal 40
          N=$n RATE=$RATE run "n$n-base-rate$RATE-$rep" base 1 50 normal 40
          N=$n RATE=$RATE run "n$n-w4-rate$RATE-$rep" sync 4 50 normal 40
        done
      done ;;
    *) echo "unknown: $what" >&2; exit 1 ;;
  esac
done
