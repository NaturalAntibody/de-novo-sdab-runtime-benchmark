"""BoltzGen scaffold table for docs/protocol.md section 2: scaffold settings and designs per scaffold.

    uv run --project analysis python analysis/boltzgen_scaffolds.py        # needs tools/boltzgen (scaffold files), biopython, pyyaml

BoltzGen does not record which scaffold a design was built on. Each design in results/bg_*/designs.tsv is assigned to
the scaffold whose sequence it aligns to best (global alignment, match 1, mismatch 0, gap open -1); designs whose best
and second-best scores differ by less than 5 are counted as ambiguous.
"""
import collections
import csv
import glob
import os
from pathlib import Path

import yaml
from Bio import Align
from Bio.PDB import MMCIFParser
from Bio.SeqUtils import seq1

ROOT = Path(__file__).resolve().parents[1]
RESULTS = Path(os.environ.get("BENCH_RESULTS") or ROOT / "results")
SCAF = ROOT / "tools/boltzgen/example/nanobody_scaffolds"
NAMES = ["7eow", "7xl0", "8coh", "8z8v"]                       # the four listed in inputs/boltzgen_pdl1_vhh.yaml


def scaffold(name):
    y = yaml.safe_load(open(SCAF / f"{name}.yaml"))
    inc = y["include"][0]["chain"]
    chain = MMCIFParser(QUIET=True).get_structure(name, SCAF / y["path"])[0][inc["id"]]
    seq = "".join(seq1(r.get_resname()) for r in chain if r.id[0] == " ")
    if "res_index" in inc:                                     # e.g. 8coh: ..126 (drops the His tag)
        seq = seq[: int(str(inc["res_index"]).split("..")[1])]
    label = open(SCAF / f"{name}.yaml").readline().strip("# \n").lower()
    design = y["design"][0]["chain"]["res_index"]
    excl = ",".join(str(e["chain"]["res_index"]) for e in y.get("exclude", []))
    ins = ", ".join(f"{i['insertion']['num_residues']} at {i['insertion']['res_index']}" for i in y.get("design_insertions", []))
    return seq, label, design, excl, ins


def main():
    sc = {n: scaffold(n) for n in NAMES}
    al = Align.PairwiseAligner(mode="global", match_score=1, mismatch_score=0, open_gap_score=-1, extend_gap_score=0)
    cnt = collections.defaultdict(collections.Counter)
    lens = collections.defaultdict(list)
    for f in sorted(glob.glob(str(RESULTS / "bg_*_b8h_s*/designs.tsv"))):
        for r in csv.DictReader(open(f), delimiter="\t"):
            q = r["sequence"]
            score = {n: al.score(q, v[0]) for n, v in sc.items()}
            top = sorted(score.values())
            key = max(score, key=score.get) if top[-1] - top[-2] >= 5 else "ambiguous"
            cnt[key][r["accepted"]] += 1
            lens[key].append(len(q))
    print("| Scaffold | Antibody | Scaffold length | Designed positions (res_index) | Removed before design | "
          "Insertions (residues at position) | Designs (3 runs) | Accepted | Designed VHH length |")
    print("|---|---|---|---|---|---|---|---|---|")
    for n in NAMES + ["ambiguous"]:
        c, L = cnt[n], lens[n]
        stat = f"{sum(c.values())} | {c['1']} | {min(L)}–{max(L)}" if L else "0 | 0 | –"
        if n == "ambiguous":
            print(f"| not assigned | | | | | | {stat} |")
        else:
            seq, label, design, excl, ins = sc[n]
            print(f"| {n.upper()} | {label} | {len(seq)} | {design} | {excl} | {ins} | {stat} |")


if __name__ == "__main__":
    main()
