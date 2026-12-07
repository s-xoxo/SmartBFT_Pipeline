#!/usr/bin/env bash
# The sixth Fabric run: the steady cells of the first run again, the baseline against the image `sync`
# (fabric feat/smartbft-pipeline bec08b207e with the SmartBFT fork at e40982c6, all safety fixes in).
# The builds take turns within a repetition.
#   OUT_DIR=<dir> REPS=<n> matrix6.sh [steady ...]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results6}
mkdir -p "$OUT_DIR"
run() { "$HERE/cell.sh" "$@" 2>&1 | tail -1 | tee -a "$OUT_DIR/matrix.log"; }

for what in "$@"; do
  case "$what" in
    steady)
      for rep in $(seq 1 "${REPS:-3}"); do
        for rtt in 0 20 50 100; do
          run "steady-rtt$rtt-base-$rep" base 1 "$rtt" normal 40
          for depth in 1 2 4; do
            run "steady-rtt$rtt-w$depth-$rep" sync "$depth" "$rtt" normal 40
          done
        done
      done ;;
    *) echo "unknown: $what" >&2; exit 1 ;;
  esac
done
