#!/usr/bin/env bash
# Adds networks of more than 4 orderers to work/, next to the one setup.sh made: crypto material of the
# orderers that are missing, a genesis block and a compose file for every size given.
#   setup-n.sh 8 16        then        N=8 cell.sh ...
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
W=$HERE/work
MAX=0; for n in "$@"; do [ "$n" -gt "$MAX" ] && MAX=$n; done

# cryptogen extend keeps what is there and makes what is missing
{
  echo "OrdererOrgs:"
  echo "  - Name: Orderer"
  echo "    Domain: example.com"
  echo "    EnableNodeOUs: true"
  echo "    Specs:"
  for i in $(seq 1 "$MAX"); do echo "      - Hostname: orderer$i"; echo "        SANS: [localhost]"; done
  sed -n '/^PeerOrgs:/,$p' "$HERE/config/crypto-config.yaml"
} > "$W/crypto-config-n.yaml"
"$W/bin/cryptogen" extend --config="$W/crypto-config-n.yaml" --input="$W/crypto"

for n in "$@"; do
  mkdir -p "$W/n$n" && ln -sfn "$W/crypto" "$W/n$n/crypto"
  python3 - "$HERE" "$n" <<'PY'
import re, sys
here, n = sys.argv[1], int(sys.argv[2])
dom = 'crypto/ordererOrganizations/example.com/orderers/orderer%d.example.com'
text = open(here + '/config/configtx.yaml').read()
text, a = re.subn(r'(    OrdererEndpoints:\n)(?:      - orderer\d+\.example\.com:7050\n)+',
                  lambda m: m.group(1) + ''.join('      - orderer%d.example.com:7050\n' % i for i in range(1, n + 1)), text)
entry = ('        - ID: {i}\n          Host: orderer{i}.example.com\n          Port: 7050\n          MSPID: OrdererMSP\n'
         '          Identity: {d}/msp/signcerts/orderer{i}.example.com-cert.pem\n'
         '          ClientTLSCert: {d}/tls/server.crt\n          ServerTLSCert: {d}/tls/server.crt\n')
text, b = re.subn(r'(      ConsenterMapping:\n)(?:        - ID: \d+\n(?:          .*\n){6})+',
                  lambda m: m.group(1) + ''.join(entry.format(i=i, d=dom % i) for i in range(1, n + 1)), text)
assert a == 1 and b == 1, (a, b)
open('%s/work/n%d/configtx.yaml' % (here, n), 'w').write(text)

# the compose file: the orderer service of compose.yaml once per orderer, addresses 172.30.0.1<i>
compose = open(here + '/compose.yaml').read()
head, rest = compose.split('services:\n', 1)
first = rest[:rest.index('  orderer2.example.com:')]
tail = rest[rest.index('  peer0.org1.example.com:'):]
assert 'orderer1' in first and '172.30.0.11\n' in first
services = ''.join(first.replace('orderer1', 'orderer%d' % i).replace('172.30.0.11\n', '172.30.0.1%d\n' % i) for i in range(1, n + 1))
open('%s/work/compose-n%d.yaml' % (here, n), 'w').write(head + 'services:\n' + services + '\n' + tail)
PY
  FABRIC_CFG_PATH="$W/n$n" "$W/bin/configtxgen" -profile Bench -channelID bench -outputBlock "$W/config/genesis-n$n.block"
done
