#!/usr/bin/env bash
# The eleventh Fabric run: the request verification cache (Phase 3, R1) against the Phase 1 merge. The images are
# those of build-p3.sh. Every cell has a round trip time of 50 ms, a backlog of 400 and 4 workers, as the runs before.
#   pure cells    p3base against p3r1 with REQ_CACHE=true, no trace and no profile, 40 s: 4, 8 and 16 orderers at
#                 depth 1 and 4, two runs each; three more runs with 8 and 16 orderers at depth 4. BASE and OPT
#                 alternate, and the order is swapped from one run to the next.
#   crash cells   4 orderers, depth 4, 60 s: a follower and the leader are killed 30 s into the load.
#   trace cells   p2base against p3r1t, 8 and 16 orderers at depth 4: where the time of a block goes. Their rates
#                 are not compared with those of the pure cells.
# The host must stay awake for the whole run (on a laptop: caffeinate -dis matrix11.sh). The first run of this
# matrix was not: the host went to sleep from the second leader crash cell on, and those cells were set aside
# (invalid-sleep) and run again. What was added for the second pass: three more runs with 8 and 16 orderers at
# depth 4 (runs 6 to 8), because the rate of the host had drifted during runs 2 to 5, and a second pair of leader
# crash cells.
# Every cell keeps the CPU and memory accounting of the containers and compares the ledgers of the orderers
# (ledger.py). A cell that already has its summary is skipped, so an interrupted run is started again with the
# same command.
#   OUT_DIR=<dir> matrix11.sh
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results13}
mkdir -p "$OUT_DIR"
run() {  # <name> <image> <cache: true or false> <orderers> <depth> <mode> <seconds> <trace: 1 or empty>
  [ -s "$OUT_DIR/$1/summary.json" ] && return 0
  N=$4 TRACE=$8 CGROUPS=1 LEDGER=1 REQ_CACHE=$3 "$HERE/cell.sh" "$1" "$2" "$5" 50 "$6" "$7" 2>&1 | tail -2 | tee -a "$OUT_DIR/matrix.log"
}
pair() {  # <run> <orderers> <depth>
  if [ $(($1 % 2)) = 1 ]; then
    run "r1-base-n$2-w$3-r$1" p3base false "$2" "$3" normal 40 ""; run "r1-opt-n$2-w$3-r$1" p3r1 true "$2" "$3" normal 40 ""
  else
    run "r1-opt-n$2-w$3-r$1" p3r1 true "$2" "$3" normal 40 ""; run "r1-base-n$2-w$3-r$1" p3base false "$2" "$3" normal 40 ""
  fi
}
for r in 1 2; do for n in 4 8 16; do for w in 4 1; do pair $r $n $w; done; done; done
for r in 3 4 5; do for n in 8 16; do pair $r $n 4; done; done
for mode in follower-crash leader-crash; do
  run "r1-base-n4-w4-$mode" p3base false 4 4 $mode 60 ""
  run "r1-opt-n4-w4-$mode" p3r1 true 4 4 $mode 60 ""
done
for r in 6 7 8; do for n in 8 16; do pair $r $n 4; done; done
run r1-base-n4-w4-leader-crash-2 p3base false 4 4 leader-crash 60 ""
run r1-opt-n4-w4-leader-crash-2 p3r1 true 4 4 leader-crash 60 ""
for n in 8 16; do
  run "r1t-base-n$n-w4" p2base false $n 4 normal 40 1
  run "r1t-opt-n$n-w4" p3r1t true $n 4 normal 40 1
done
echo matrix11 done | tee -a "$OUT_DIR/matrix.log"
