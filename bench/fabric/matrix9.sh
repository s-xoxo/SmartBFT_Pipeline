#!/usr/bin/env bash
# The ninth Fabric run: what each change of Phase 1 (the CPU work on the orderer) is worth. The images of
# build-p1.sh with 4, 8 and 16 orderers at depth 1 and 4; a round trip time of 50 ms, a backlog of 400, 40 s,
# every cell REPEATS times. Within a repeat the builds take turns, and the turn a build has moves with the
# repeat, so that no build always runs first or last.
#   quick    what was run (under an hour): before and all with the trace at every size and depth, the four single
#            changes at 16 orderers and depth 4 only; REPEATS=2
#   traced   the six builds with the event trace: before (p1base), one change each (p1a1..p1a4), all (p1all)
#   plain    the two builds without the trace, before (p1ubase) and all (p1uall), with the containers' accounting
#   profile  8 and 16 orderers at depth 4, before and all, with a CPU profile of orderers 1 (the leader) and 2
#   crash    4 orderers at depth 4, the builds of CRASH_BUILDS: a follower killed and restarted, the leader killed
# A cell that already has its summary is skipped, so an interrupted run is started again with the same command.
#   OUT_DIR=<dir> matrix9.sh [quick] [traced] [plain] [profile] [crash] [crash-again]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export OUT_DIR=${OUT_DIR:-$HERE/work/results9}
REPEATS=${REPEATS:-5}
mkdir -p "$OUT_DIR"
run() {  # <summary file> <name> <the other arguments of cell.sh>
  local summary=$1; shift
  [ -s "$OUT_DIR/$1/$summary" ] && return 0
  "$HERE/cell.sh" "$@" 2>&1 | tail -2 | tee -a "$OUT_DIR/matrix.log"
}
turns() {  # <repeat> <build>...: the builds, starting with a different one in every repeat
  local r=$1 i; shift
  local builds=("$@")
  for ((i = 0; i < ${#builds[@]}; i++)); do echo "${builds[((i + r - 1) % ${#builds[@]})]}"; done
}

for what in "$@"; do
  case "$what" in
    quick)
      for r in $(seq 1 "$REPEATS"); do for n in 4 8 16; do for w in 1 4; do
        builds="p1base p1all"; [ "$n-$w" != 16-4 ] || builds="p1base p1a1 p1a2 p1a3 p1a4 p1all"
        for v in $(turns "$r" $builds); do
          N=$n TRACE=1 run trace-summary.json "$v-n$n-w$w-r$r" "$v" "$w" 50 normal 40
        done
      done; done; done ;;
    traced)
      for r in $(seq 1 "$REPEATS"); do for n in 4 8 16; do for w in 1 4; do
        for v in $(turns "$r" p1base p1a1 p1a2 p1a3 p1a4 p1all); do
          N=$n TRACE=1 run trace-summary.json "$v-n$n-w$w-r$r" "$v" "$w" 50 normal 40
        done
      done; done; done ;;
    plain)
      for r in $(seq 1 "$REPEATS"); do for n in 4 8 16; do for w in 1 4; do
        for v in $(turns "$r" p1ubase p1uall); do
          N=$n CGROUPS=1 run summary.json "$v-n$n-w$w-r$r" "$v" "$w" 50 normal 40
        done
      done; done; done ;;
    profile)
      for n in 8 16; do for v in p1base p1all; do
        N=$n TRACE=1 PROFILE="1 2" run trace-summary.json "$v-n$n-w4-prof" "$v" 4 50 normal 40
      done; done ;;
    crash)
      for v in ${CRASH_BUILDS:-p1ubase p1uall}; do
        run summary.json "$v-follower-crash" "$v" 4 50 follower-crash 60
        run summary.json "$v-leader-crash" "$v" 4 50 leader-crash 60
      done ;;
    crash-again)  # the follower crash a few more times: where the window stands when the follower dies differs from run to run
      for r in $(seq 2 "${CRASH_REPEATS:-4}"); do for v in ${CRASH_BUILDS:-p1ubase p1uall}; do
        run summary.json "$v-follower-crash-r$r" "$v" 4 50 follower-crash 60
      done; done ;;
    turns) turns "$REPEATS" p1base p1a1 p1a2 p1a3 p1a4 p1all | tr '\n' ' '; echo ;;
    *) echo "unknown: $what" >&2; exit 1 ;;
  esac
done
echo MATRIX9-DONE
