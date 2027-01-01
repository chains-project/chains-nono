#!/bin/bash
# How long one confined command takes, by the number of records in nono's audit ledger.
# The ledger is one record repeated: when nono adds a line, it parses every line but does not check the chain.
# Usage: NONO=/path/to/nono probes/ledger-cost.sh
umask 077
NONO=${NONO:-nono}
T=$(mktemp -d /dev/shm/ledger-cost.XXXXXX)
trap 'rm -rf "$T"' EXIT
mkdir "$T/work" && cd "$T/work" || exit 1
export XDG_STATE_HOME=$T/state
L=$XDG_STATE_HOME/nono/audit/ledger.ndjson
mkdir -m 700 "$XDG_STATE_HOME"
"$NONO" --version
"$NONO" run --allow-cwd -- /bin/true > /dev/null 2>&1 || { echo "nono does not run here" >&2; exit 1; }
line=$(head -1 "$L")
for records in 1 25000 100000 250000 1000000; do
    yes "$line" | head -"$records" > "$L"
    for _ in 1 2 3 4 5; do
        start=$(date +%s%N)
        "$NONO" run --allow-cwd -- /bin/true > /dev/null 2>&1 || echo "failed" >&2
        echo $((($(date +%s%N) - start) / 1000000))
    done | sort -n | sed -n "3s/.*/$records records: & ms (median of 5)/p"
done
