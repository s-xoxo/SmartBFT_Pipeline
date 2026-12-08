#!/usr/bin/env bash
# Runs one cell: a fresh network of the given build and depth, the given round trip time between orderers, a
# Caliper round, and optionally a crash. Leaves the logs and summary.json in $OUT_DIR/<name>.
#   cell.sh <name> <base|pipe|exp> <depth> <rtt ms> [normal|follower-crash|leader-crash] [seconds]
# Environment: LOAD (fixed-load backlog) or RATE (fixed-rate tps), WORKERS, ADAPTIVE_BATCH, ADAPTIVE_DEPTH, SYNC_FOLLOW,
# GENESIS (a block under work/config), NETEM_WHEN (early, or late as in the first run), NETEM_SIDE (send or
# recv), SLOW4_MS (extra one-way delay between orderer 4 and the others), CPUS4 (CPU limit of orderer 4),
# GHOST4 (follower-crash: an idle container takes orderer 4's address while it is down), N (orderers, 4 unless
# setup-n.sh made the network of that size), TRACE (the trace build: keep the event trace of every orderer and the
# CPU and IO accounting of every container over the load), PROFILE (orderers to take a 20 s CPU profile of, "1 2"),
# PROFILE_RATES (with PROFILE: the orderers also sample mutex and blocking delays and those two profiles are kept;
# PROFILE alone keeps the CPU profile and a goroutine dump),
# RAMDISK (diagnosis only: the orderers keep their WAL and ledger in memory, so that an fsync costs nothing),
# CGROUPS (keep the CPU and IO accounting of every container over the load for a build without the trace).
# REQ_CACHE (true: the orderers skip the write policy for a request they already checked on broadcast; needs a
# build that has the option), LEDGER (compare the block header hashes of the running orderers after the load).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
NAME=$1 VARIANT=$2 DEPTH=$3 RTT=$4 MODE=${5:-normal} DURATION=${6:-60}
LOAD=${LOAD:-400} RATE=${RATE:-} WORKERS=${WORKERS:-4} CRASH_AFTER=${CRASH_AFTER:-30} DOWN_FOR=${DOWN_FOR:-10}
GENESIS=${GENESIS:-genesis.block} NETEM_WHEN=${NETEM_WHEN:-early} NETEM_SIDE=${NETEM_SIDE:-send}
SLOW4_MS=${SLOW4_MS:-0} CPUS4=${CPUS4:-} GHOST4=${GHOST4:-} N=${N:-4} TRACE=${TRACE:-} PROFILE=${PROFILE:-}
RAMDISK=${RAMDISK:-} CGROUPS=${CGROUPS:-} LEDGER=${LEDGER:-}
COMPOSE=$HERE/compose.yaml
[ "$N" = 4 ] || { COMPOSE=$HERE/work/compose-n$N.yaml; GENESIS=${GENESIS_N:-genesis-n$N.block}; }
export ADAPTIVE_BATCH=${ADAPTIVE_BATCH:-false} ADAPTIVE_DEPTH=${ADAPTIVE_DEPTH:-false} SYNC_FOLLOW=${SYNC_FOLLOW:-false}
export REQ_CACHE=${REQ_CACHE:-false}
export PIPEBFT_TRACE= PROFILE_ENABLED=false
[ -z "$TRACE" ] || PIPEBFT_TRACE=/tmp/trace.csv
[ -z "$PROFILE" ] || PROFILE_ENABLED=true
# the mutex and block profiles need a rate set when the orderer starts (the trace build reads it); with it set
# the cell is a profiling cell and its rates are not compared with those of the other cells
export PIPEBFT_PROFILE_RATES=${PROFILE_RATES:-}
OUT=${OUT_DIR:-$HERE/work/results}/$NAME
TLS=/var/hyperledger/orderer/tls
mkdir -p "$OUT"
export ORDERER_IMAGE=pipebft/orderer:$VARIANT PIPELINE_DEPTH=$DEPTH CC_PACKAGE_ID=$(cat "$HERE/work/config/package-id")

now() { python3 -c 'import datetime; print(datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3])'; }
OVERRIDE=()
if [ -n "$RAMDISK" ]; then
  { echo "services:"; for i in $(seq 1 "$N"); do printf '  orderer%s.example.com:\n    tmpfs:\n      - /var/hyperledger/production\n' "$i"; done; } > "$HERE/work/compose-ramdisk-n$N.yaml"
  OVERRIDE=(-f "$HERE/work/compose-ramdisk-n$N.yaml")
fi
dc() { docker compose --project-directory "$HERE" -f "$COMPOSE" ${OVERRIDE[@]+"${OVERRIDE[@]}"} "$@"; }
retry() { local n=0; until "$@" >> "$OUT/setup.log" 2>&1; do n=$((n + 1)); [ $n -ge 40 ] && { echo "failed: $*" >&2; return 1; }; sleep 1; done; }
osn() { local i=$1; shift; docker exec "orderer$i" osnadmin channel "$@" -o localhost:9443 --ca-file $TLS/ca.crt --client-cert $TLS/server.crt --client-key $TLS/server.key; }
# What the kernel accounted to every container so far: CPU time, and the time its tasks stalled for CPU and IO.
cgroups() {
  local c
  for c in $(seq -f orderer%g 1 "$N") peer0; do
    docker exec "$c" sh -c 'cd /sys/fs/cgroup && for f in cpu.stat cpu.pressure io.pressure io.stat memory.current memory.peak; do echo "== $f"; cat $f; done' > "$OUT/cg-$1-$c.txt" 2>&1 &
  done
  # the whole Docker VM: what all of its processors did, and how long some task waited for one
  docker exec orderer1 sh -c 'head -1 /proc/stat; nproc; cat /proc/pressure/cpu' > "$OUT/vm-$1.txt" 2>&1 &
  wait
}
peer() { docker exec -e CORE_PEER_MSPCONFIGPATH=/admin/msp peer0 peer "$@"; }
# Delays the traffic between orderers by half the round trip time in each direction; clients and the peer are
# not delayed. Orderer 4 gets SLOW4_MS more in both directions.
#   send: on orderer $1's own interface, what it sends to the other orderers.
#   recv: on the host end of orderer $1's veth pair, what it receives from them. Gives the same results.
# The delay has to be there before the orderers connect to each other (NETEM_WHEN=early). gRPC sizes its flow
# control window from the bandwidth it has seen on a connection: a connection that first ran without delay has
# seen a bandwidth no delayed link reaches again, its window stays at 64 KB, and it carries about 48 KB per
# round trip. The first run added the delay after the channel was set up (NETEM_WHEN=late).
netem() {
  local i=$1 j band cmds dir=dst half slow
  [ "$RTT" = 0 ] && [ "$SLOW4_MS" = 0 ] && return 0
  half=$(python3 -c "print($RTT / 2)") slow=$(python3 -c "print($RTT / 2 + $SLOW4_MS)")
  cmds="tc qdisc replace dev \$dev root handle 1: prio bands 5 priomap 1 2 2 2 1 2 0 0 1 1 1 1 1 1 1 1"
  cmds="$cmds && tc qdisc add dev \$dev parent 1:4 handle 40: netem delay ${half}ms limit 100000"
  cmds="$cmds && tc qdisc add dev \$dev parent 1:5 handle 50: netem delay ${slow}ms limit 100000"
  [ "$NETEM_SIDE" = recv ] && dir=src
  for j in $(seq 1 "$N"); do
    [ "$j" = "$i" ] && continue
    band=4; { [ "$i" = 4 ] || [ "$j" = 4 ]; } && band=5
    cmds="$cmds && tc filter add dev \$dev protocol ip parent 1:0 prio 1 u32 match ip $dir 172.30.0.1$j/32 flowid 1:$band"
  done
  if [ "$NETEM_SIDE" = recv ]; then
    local idx; idx=$(docker run --rm --network "container:orderer$i" --entrypoint cat campaign/netem /sys/class/net/eth0/iflink)
    docker run --rm --network host --privileged --entrypoint sh campaign/netem -c \
      "dev=\$(ip -o link | awk -F'[:@ ]+' '\$1 == $idx {print \$2}') && $cmds"
  else
    docker run --rm --network "container:orderer$i" --cap-add NET_ADMIN --entrypoint sh campaign/netem -c "dev=eth0 && $cmds"
  fi
}

docker rm -f ghost4 > /dev/null 2>&1 || true
dc down -v --remove-orphans > /dev/null 2>&1 || true
dc up -d > "$OUT/setup.log" 2>&1
[ "$NETEM_WHEN" != early ] || for i in $(seq 1 "$N"); do netem "$i"; done
for i in $(seq 1 "$N"); do
  retry osn "$i" list
  retry osn "$i" join --channelID bench --config-block "/config/$GENESIS"
done
ORD="-o orderer1.example.com:7050 --tls --cafile /orderer-ca.pem"
retry peer channel join -b "/config/$GENESIS"
retry peer lifecycle chaincode install /config/kv.tar.gz
retry peer lifecycle chaincode approveformyorg $ORD --channelID bench --name kv --version 1 --package-id "$CC_PACKAGE_ID" --sequence 1
retry peer lifecycle chaincode commit $ORD --channelID bench --name kv --version 1 --sequence 1 --peerAddresses peer0.org1.example.com:7051 --tlsRootCertFiles /etc/hyperledger/fabric/tls/ca.crt
retry peer chaincode invoke $ORD -C bench -n kv -c '{"Args":["put","warm","up"]}' --waitForEvent
[ "$NETEM_WHEN" = early ] || for i in $(seq 1 "$N"); do netem "$i"; done
[ -z "$CPUS4" ] || docker update --cpus "$CPUS4" orderer4 > /dev/null

TMPL=benchmark.tmpl.yaml; [ -z "$RATE" ] || TMPL=benchmark-rate.tmpl.yaml
sed -e "s/@DURATION@/$DURATION/" -e "s/@LOAD@/$LOAD/" -e "s/@RATE@/$RATE/" -e "s/@WORKERS@/$WORKERS/" "$HERE/caliper/$TMPL" > "$OUT/benchmark.yaml"
echo "{\"name\":\"$NAME\",\"variant\":\"$VARIANT\",\"depth\":$DEPTH,\"rtt_ms\":$RTT,\"mode\":\"$MODE\",\"duration_s\":$DURATION,\"load\":$LOAD,\"rate\":\"$RATE\",\"workers\":$WORKERS,\"adaptive_batch\":$ADAPTIVE_BATCH,\"adaptive_depth\":$ADAPTIVE_DEPTH,\"sync_follow\":$SYNC_FOLLOW,\"genesis\":\"$GENESIS\",\"netem_when\":\"$NETEM_WHEN\",\"netem_side\":\"$NETEM_SIDE\",\"slow4_ms\":$SLOW4_MS,\"cpus4\":\"$CPUS4\",\"ghost4\":\"$GHOST4\",\"orderers\":$N,\"ramdisk\":\"$RAMDISK\",\"req_cache\":$REQ_CACHE}" > "$OUT/cell.json"
rm -rf "$OUT/lat"; mkdir -p "$OUT/lat"; export LAT_DIR=$OUT/lat
[ -z "$TRACE$CGROUPS" ] || cgroups start
now > "$OUT/load-start"
(cd "$HERE/caliper" && npx caliper launch manager --caliper-workspace . --caliper-networkconfig network.yaml \
  --caliper-benchconfig "$OUT/benchmark.yaml" --caliper-flow-only-test --caliper-report-path "$OUT/report.html" > "$OUT/caliper.log" 2>&1) &
CALIPER=$!
# the host under the VM (macOS): its processors in the middle of the load, Caliper's workers included
[ -z "$TRACE" ] || ! command -v top > /dev/null || (sleep 20; top -l 2 -s 15 -n 12 -o cpu 2>/dev/null | awk '/^Processes:/{n++} n==2' > "$OUT/host-top.txt") &
for i in $PROFILE; do
  (sleep 25; docker run --rm --network pipebft_bench --entrypoint wget campaign/netem -qO- \
    "http://172.30.0.1$i:6060/debug/pprof/profile?seconds=20" > "$OUT/cpu-orderer$i.pprof" 2>> "$OUT/setup.log"
    [ -z "${PROFILE_RATES:-}" ] || for p in mutex block; do
      docker run --rm --network pipebft_bench --entrypoint wget campaign/netem -qO- \
        "http://172.30.0.1$i:6060/debug/pprof/$p" > "$OUT/$p-orderer$i.pprof" 2>> "$OUT/setup.log"; done) &
  (sleep 30; docker run --rm --network pipebft_bench --entrypoint wget campaign/netem -qO- \
    "http://172.30.0.1$i:6060/debug/pprof/goroutine?debug=1" > "$OUT/goroutine-orderer$i.txt" 2>> "$OUT/setup.log") &
done
case "$MODE" in
  follower-crash)
    # docker kill takes the container's address off the network, so a connection attempt to it gets no answer.
    # A process that dies on a host that stays up is refused at once instead; GHOST4 stands in for that host.
    sleep "$CRASH_AFTER"; now > "$OUT/crash-time"; docker kill orderer4 > /dev/null
    [ -z "$GHOST4" ] || docker run -d --rm --name ghost4 --network pipebft_bench --ip 172.30.0.14 --entrypoint sleep campaign/netem 3600 >> "$OUT/setup.log" 2>&1 || true
    sleep "$DOWN_FOR"; [ -z "$GHOST4" ] || docker rm -f ghost4 >> "$OUT/setup.log" 2>&1 || true
    docker start orderer4 > /dev/null; now > "$OUT/restart-time"; netem 4 ;;
  leader-crash)
    sleep "$CRASH_AFTER"; now > "$OUT/crash-time"; docker kill orderer1 > /dev/null ;;
esac
wait $CALIPER || echo "caliper exited with an error" >> "$OUT/setup.log"
now > "$OUT/load-end"
[ -z "$TRACE$CGROUPS" ] || cgroups end
if [ -n "$TRACE" ]; then
  for i in $(seq 1 "$N"); do docker cp "orderer$i:/tmp/trace.csv" "$OUT/trace-orderer$i.csv" >> "$OUT/setup.log" 2>&1 || true; done
fi

for c in $(seq -f orderer%g 1 "$N") peer0; do docker logs "$c" > "$OUT/$c.log" 2>&1 || true; done
[ -z "$LEDGER" ] || python3 "$HERE/ledger.py" "$OUT" "$N" || true
python3 "$HERE/parse.py" "$OUT"
gzip -f "$OUT"/orderer*.log "$OUT/peer0.log"
[ -z "$TRACE" ] || { python3 "$HERE/trace.py" "$OUT" || true; gzip -f "$OUT"/trace-orderer*.csv; }
dc down -v --remove-orphans > /dev/null 2>&1 || true
