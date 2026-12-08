#!/usr/bin/env bash
# Builds the orderer images of the eleventh run (matrix11.sh): the request verification cache (Phase 3, R1).
#   p3base  the Phase 1 merge (SmartBFT origin/main, Fabric feat/smartbft-pipeline)
#   p3r1    the same SmartBFT with Fabric perf/p3-reqcache
#   p3r1t   the trace build of the Phase 1 merge (p2base of build-p1.sh) with R1 on top; local only
# The images with R1 get the three options in their orderer.yaml, so that REQ_CACHE of cell.sh reaches them.
#   SBFT_WT=<SmartBFT worktree> FAB_WT=<Fabric worktree> build-p3.sh
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
W=$HERE/work
"$HERE/build-p1.sh" p3base origin/main feat/smartbft-pipeline p3r1 origin/main perf/p3-reqcache p3r1t diag/p2-base diag/p3-r1
for name in p3r1 p3r1t; do
  cat >> "$W/img/orderer-$name.yaml" <<'YAML'

  RequestVerificationCache: false
  RequestVerificationCacheSize: 50000
  RequestVerificationCacheTTL: 60s
YAML
  docker build -q -t "pipebft/orderer:$name" --build-arg "VARIANT=$name" -f "$HERE/docker/Dockerfile.orderer" "$W" > /dev/null
done
