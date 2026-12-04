#!/usr/bin/env bash
# Runs the model for every position of the Byzantine node, with the fixes on and with each one off.
# Usage: run.sh <views> [limit]
set -u
cd "$(dirname "$0")"
views=${1:-1}
limit=${2:-150000000}
go build -o /tmp/pipebft-model . || exit 1
for byz in 0 1 2 3; do
	for flags in "-w 1" "-w 2" "-w 2 -r1=false" "-w 2 -keep=false" "-w 2 -evidence=false" "-w 1 -restart" "-w 2 -restart"; do
		# shellcheck disable=SC2086
		/tmp/pipebft-model $flags -views "$views" -byz "$byz" -limit "$limit" | head -1
	done
done
