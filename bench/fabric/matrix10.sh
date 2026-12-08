#!/usr/bin/env bash
# The tenth Fabric run: the upper bound of what the WAL and the ledger writes cost at the Phase 1 merge (Phase 3,
# C0). The trace build p2base (build-p1.sh) with 8, 16 and 4 orderers at depth 4, a round trip time of 50 ms, a
# backlog of 400, 40 s: one cell on the disk and two with RAMDISK=1, where an fsync costs nothing. RAMDISK is a
# diagnosis: it gives up durability, so its numbers bound what any safe change to the WAL can gain and are not a
# result of their own.
# A cell that already has its trace summary is skipped, so an interrupted run is started again with the same command.
#   OUT_DIR=<dir> matrix10.sh
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results12}
mkdir -p "$OUT_DIR"
run() {  # <name> <orderers> <ramdisk: 1 or empty>
  [ -s "$OUT_DIR/$1/trace-summary.json" ] && return 0
  N=$2 TRACE=1 RAMDISK=$3 "$HERE/cell.sh" "$1" p2base 4 50 normal 40 2>&1 | tail -2 | tee -a "$OUT_DIR/matrix.log"
}
for n in 8 16 4; do
  run "p3disk-n$n-w4-r1" "$n" ""
  run "p3ram-n$n-w4-r1" "$n" 1
  run "p3ram-n$n-w4-r2" "$n" 1
done
