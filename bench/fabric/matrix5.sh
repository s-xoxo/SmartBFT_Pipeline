#!/usr/bin/env bash
# The fifth Fabric run: Consensus.SyncFollow against a follower that stays slow, with the image `sync`
# (fabric feat/smartbft-pipeline with the SmartBFT fork at e40982c6). The option is off and on in turn.
#   OUT_DIR=<dir> REPS=<n> matrix5.sh [slow ...]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results5}
mkdir -p "$OUT_DIR"
run() { "$HERE/cell.sh" "$@" 2>&1 | tail -1 | tee -a "$OUT_DIR/matrix.log"; }

for what in "$@"; do
  case "$what" in
    slow)
      # orderer 4 with 100 ms more delay each way: does it take part in consensus
      for rep in $(seq 1 "${REPS:-4}"); do
        SLOW4_MS=100 SYNC_FOLLOW=false run "sync-slow-follower-w4-off-$rep" sync 4 20 normal 40
        SLOW4_MS=100 SYNC_FOLLOW=true run "sync-slow-follower-w4-on-$rep" sync 4 20 normal 40
      done ;;
    *) echo "unknown: $what" >&2; exit 1 ;;
  esac
done
