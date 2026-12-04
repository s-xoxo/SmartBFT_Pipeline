#!/usr/bin/env bash
# One-time setup: binaries, images, crypto material, genesis block and chaincode package under work/.
# FABRIC_BASE is a checkout of the baseline (fabric main with upstream SmartBFT), FABRIC_PIPE the checkout of
# feat/smartbft-pipeline; the experiment build comes from the branch exp/w1-resend of FABRIC_PIPE.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
FABRIC_BASE=${FABRIC_BASE:-$HERE/../../../fabric}
FABRIC_PIPE=${FABRIC_PIPE:-$HERE/../../../wt-fabric-pipeline}
W=$HERE/work
mkdir -p "$W/bin" "$W/img" "$W/cc" "$W/config"
build() { (cd "$1" && GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -o "$2" "$3"); }

if [ "${SKIP_BUILD:-0}" != 1 ]; then
  build "$FABRIC_PIPE" "$W/bin/orderer-pipe" ./cmd/orderer
  build "$FABRIC_PIPE" "$W/bin/osnadmin" ./cmd/osnadmin
  (cd "$FABRIC_PIPE" && go build -o "$W/bin/cryptogen" ./cmd/cryptogen && go build -o "$W/bin/configtxgen" ./cmd/configtxgen)
  cp "$FABRIC_PIPE/sampleconfig/orderer.yaml" "$W/img/orderer-pipe.yaml"
  (cd "$FABRIC_PIPE" && git checkout -q exp/w1-resend)
  build "$FABRIC_PIPE" "$W/bin/orderer-exp" ./cmd/orderer
  (cd "$FABRIC_PIPE" && git checkout -q feat/smartbft-pipeline)
  build "$FABRIC_BASE" "$W/bin/orderer-base" ./cmd/orderer
  cp "$FABRIC_BASE/sampleconfig/orderer.yaml" "$W/img/orderer-base.yaml"
  (cd "$HERE/chaincode" && GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -o "$W/cc/kv" .)
fi
cp "$W/img/orderer-pipe.yaml" "$W/img/orderer-exp.yaml"
cp "$HERE/chaincode/Dockerfile" "$W/cc/Dockerfile"

for variant in base pipe exp; do
  docker build -q -t "pipebft/orderer:$variant" --build-arg "VARIANT=$variant" -f "$HERE/docker/Dockerfile.orderer" "$W"
done
docker build -q -t pipebft/kv-cc "$W/cc"

rm -rf "$W/crypto" "$W/config" "$W/pkg"
mkdir -p "$W/config" "$W/pkg"
"$W/bin/cryptogen" generate --config="$HERE/config/crypto-config.yaml" --output="$W/crypto"
cp "$HERE/config/configtx.yaml" "$W/configtx.yaml"
FABRIC_CFG_PATH="$W" "$W/bin/configtxgen" -profile Bench -channelID bench -outputBlock "$W/config/genesis.block"
# the same channels with up to 100 and 500 transactions per block
for n in 100 500; do
  mkdir -p "$W/b$n" && ln -sfn "$W/crypto" "$W/b$n/crypto"
  sed "s/MaxMessageCount: 10\$/MaxMessageCount: $n/" "$HERE/config/configtx.yaml" > "$W/b$n/configtx.yaml"
  FABRIC_CFG_PATH="$W/b$n" "$W/bin/configtxgen" -profile Bench -channelID bench -outputBlock "$W/config/genesis-b$n.block"
done

echo '{"address":"kv-cc:9999","dial_timeout":"10s","tls_required":false}' > "$W/pkg/connection.json"
echo '{"type":"ccaas","label":"kv_1"}' > "$W/pkg/metadata.json"
COPYFILE_DISABLE=1 tar -C "$W/pkg" -czf "$W/pkg/code.tar.gz" connection.json
COPYFILE_DISABLE=1 tar -C "$W/pkg" -czf "$W/config/kv.tar.gz" metadata.json code.tar.gz
echo "kv_1:$(shasum -a 256 "$W/config/kv.tar.gz" | cut -d' ' -f1)" > "$W/config/package-id"
echo "package id $(cat "$W/config/package-id")"
