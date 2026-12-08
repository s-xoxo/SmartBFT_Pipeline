#!/usr/bin/env bash
# Builds the orderer images of the ninth run (matrix9.sh): Phase 1 of the CPU work, one image per change. Every
# image is built the same way, from two scratch worktrees that are put at the given commits: Fabric with its
# SmartBFT dependency replaced by the SmartBFT worktree next to it (so the vendor directory is not used).
#   SBFT_WT=<SmartBFT worktree> FAB_WT=<Fabric worktree> build-p1.sh [name sbft-ref fabric-ref]...
# Without arguments it builds the eight images of the run. The traced builds (diag/p1-*) are the trace build of
# the eighth run plus the events mar and rt; they exist only locally. The plain builds are what gets merged.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
W=$HERE/work
SBFT_WT=${SBFT_WT:?the scratch SmartBFT worktree} FAB_WT=${FAB_WT:?the scratch Fabric worktree}
[ $# -gt 0 ] || set -- \
  p1base  diag/p1-base      diag/p1-base \
  p1a1    diag/p1-a1        diag/p1-a1 \
  p1a2    diag/p1-a2        diag/p1-base \
  p1a3    diag/p1-a3        diag/p1-a3 \
  p1a4    diag/p1-base      diag/p1-a4 \
  p1all   diag/p1-all       diag/p1-all \
  p1ubase origin/main       feat/smartbft-pipeline \
  p1uall  perf/phase1-all   perf/phase1-all
while [ $# -gt 0 ]; do
  name=$1 sbft=$2 fab=$3; shift 3
  git -C "$SBFT_WT" checkout -q --detach "$sbft"
  git -C "$FAB_WT" checkout -q --detach "$fab"
  (cd "$FAB_WT" && go mod edit -replace "github.com/hyperledger/SmartBFT=$SBFT_WT" &&
    GOFLAGS=-mod=mod GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -o "$W/bin/orderer-$name" ./cmd/orderer;
    status=$?; git checkout -q -- go.mod go.sum; exit $status)
  cp "$W/img/orderer-trace.yaml" "$W/img/orderer-$name.yaml"
  docker build -q -t "pipebft/orderer:$name" --build-arg "VARIANT=$name" -f "$HERE/docker/Dockerfile.orderer" "$W" > /dev/null
  echo "$name: SmartBFT $(git -C "$SBFT_WT" rev-parse --short=8 HEAD) ($sbft), Fabric $(git -C "$FAB_WT" rev-parse --short=10 HEAD) ($fab), $(shasum -a 256 "$W/bin/orderer-$name" | cut -c1-12)"
done
