#!/bin/bash
# Identify which PDB entry the shipped PDL1.pdb came from:
# RCSB sequence search (>=95% identity) -> download all hits -> compare CA coords + B-factors.
# Usage: bash scripts/identify_target_pdb.sh [workdir]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REF="$ROOT/tools/mber-open/protocols/src/mber_protocols/stable/VHH_binder_design/examples/PDL1.pdb"
W="${1:-$ROOT/logs/target_identification}"; mkdir -p "$W/pdb"
SEQ=$(python3 - "$REF" <<'PY'
import sys
t={'ALA':'A','ARG':'R','ASN':'N','ASP':'D','CYS':'C','GLN':'Q','GLU':'E','GLY':'G','HIS':'H','ILE':'I','LEU':'L','LYS':'K','MET':'M','PHE':'F','PRO':'P','SER':'S','THR':'T','TRP':'W','TYR':'Y','VAL':'V'}
print(''.join(t[l[17:20]] for l in open(sys.argv[1]) if l.startswith('ATOM') and l[12:16].strip()=='CA'))
PY
)
curl -s -X POST https://search.rcsb.org/rcsbsearch/v2/query -H 'Content-Type: application/json' \
  -d "{\"query\":{\"type\":\"terminal\",\"service\":\"sequence\",\"parameters\":{\"evalue_cutoff\":1e-30,\"identity_cutoff\":0.95,\"sequence_type\":\"protein\",\"value\":\"$SEQ\"}},\"return_type\":\"entry\",\"request_options\":{\"paginate\":{\"start\":0,\"rows\":500}}}" \
  | python3 -c "import json,sys;r=json.load(sys.stdin);print('\n'.join(x['identifier'] for x in r['result_set']))" > "$W/ids.txt"
echo "RCSB hits: $(wc -l < "$W/ids.txt")"
for id in $(cat "$W/ids.txt"); do
  [ -f "$W/pdb/$id.pdb" ] || curl -sf -o "$W/pdb/$id.pdb" "https://files.rcsb.org/download/$id.pdb" || echo "no .pdb format: $id"
done
# Prints entries/chains with max CA deviation < 5 A and how many CA B-factors match exactly
python3 -I "$ROOT/scripts/compare_ca_to_pdb_entries.py" "$REF" "$W/pdb" | tee "$W/matches.txt"
