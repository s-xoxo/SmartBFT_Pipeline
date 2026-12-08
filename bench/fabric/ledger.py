#!/usr/bin/env python3
"""Compares the ledgers of the orderers of a cell that are running: reads the block files of the channel out of
every container, takes the header of every block and checks that
  - each ledger is a chain (the previous hash of a block is the hash of the header before it), and
  - all ledgers have the same header hash at every height they share (so one is a prefix of the other).
The signatures in the block metadata differ between orderers and are not compared.
  ledger.py <cell directory> <orderers>     writes <cell directory>/ledger.json
"""
import hashlib
import json
import subprocess
import sys

CHAIN = '/var/hyperledger/production/orderer/chains/bench'


def varint(buf, pos):
    value, shift = 0, 0
    while True:
        b = buf[pos]
        pos += 1
        value |= (b & 0x7f) << shift
        if b < 0x80:
            return value, pos
        shift += 7


def der(tag, body):
    n = len(body)
    if n < 128:
        return bytes([tag, n]) + body
    size = n.to_bytes((n.bit_length() + 7) // 8, 'big')
    return bytes([tag, 0x80 | len(size)]) + size + body


def header_hash(number, previous, data):
    """The hash Fabric gives a block header: SHA-256 of the DER of (number, previous hash, data hash)."""
    integer = number.to_bytes(number.bit_length() // 8 + 1, 'big')
    return hashlib.sha256(der(0x30, der(0x02, integer) + der(0x04, previous) + der(0x04, data))).digest()


def headers(buf):
    """(number, previous hash, hash) of every block that is whole in the block files."""
    pos, out = 0, []
    while pos < len(buf):
        try:
            size, begin = varint(buf, pos)
            if size == 0 or begin + size > len(buf):
                break
            number, p = varint(buf, begin)
            n, p = varint(buf, p)
            data = buf[p:p + n]
            n, p = varint(buf, p + n)
            previous = buf[p:p + n]
        except IndexError:
            break
        out.append((number, previous, header_hash(number, previous, data)))
        pos = begin + size
    return out


def main():
    cell, orderers = sys.argv[1], int(sys.argv[2])
    ledgers, down = {}, []
    for i in range(1, orderers + 1):
        name = 'orderer%d' % i
        run = subprocess.run(['docker', 'exec', name, 'sh', '-c', 'cat %s/blockfile_*' % CHAIN], capture_output=True)
        if run.returncode != 0:
            down.append(name)
            continue
        ledgers[name] = headers(run.stdout)
    result = {'compared': sorted(ledgers), 'not_running': down, 'height': {}, 'chain_ok': {}}
    for name, blocks in ledgers.items():
        result['height'][name] = len(blocks)
        result['chain_ok'][name] = all(b[0] == a[0] + 1 and b[1] == a[2] for a, b in zip(blocks, blocks[1:]))
    common = min(result['height'].values()) if ledgers else 0
    mismatch = None
    for h in range(common):
        if len({blocks[h][2] for blocks in ledgers.values()}) != 1:
            mismatch = h
            break
    result.update({
        'common_height': common,
        'max_height': max(result['height'].values()) if ledgers else 0,
        'first_mismatch': mismatch,
        'hash_at_common_height': next(iter(ledgers.values()))[common - 1][2].hex() if common and mismatch is None else None,
        'consistent': bool(ledgers) and mismatch is None and all(result['chain_ok'].values()),
    })
    json.dump(result, open(cell + '/ledger.json', 'w'), indent=1)
    print('ledger: %d orderers, heights %d..%d, consistent %s' % (len(ledgers), common, result['max_height'], result['consistent']))


if __name__ == '__main__':
    main()
