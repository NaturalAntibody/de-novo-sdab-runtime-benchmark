"""Apply RFantibody's own filter to RF2 scores (docs/protocol.md §3).

Usage: python3 scripts/bench/rfab_filter.py <3_rf2.sc> [--pae 10] [--rmsd 2.0] [--rmsd-col target_aligned_cdr_rmsd] > per_design.tsv
Prints the score table plus a `pass` column; summary (n, n_pass, fraction) goes to stderr.
"""
import argparse
import csv
import sys

ap = argparse.ArgumentParser()
ap.add_argument("sc")
ap.add_argument("--pae", type=float, default=10.0, help="interaction_pae must be < this (Å)")
ap.add_argument("--rmsd", type=float, default=2.0, help="RMSD column must be < this (Å)")
ap.add_argument("--rmsd-col", default="target_aligned_cdr_rmsd")
a = ap.parse_args()

rows = list(csv.DictReader(open(a.sc), delimiter="\t"))
if not rows:
    sys.exit(f"no rows in {a.sc}")
cols = list(rows[0].keys()) + ["pass"]
w = csv.DictWriter(sys.stdout, fieldnames=cols, delimiter="\t")
w.writeheader()
n_pass = 0
for r in rows:
    try:
        ok = float(r["interaction_pae"]) < a.pae and float(r[a.rmsd_col]) < a.rmsd
    except (KeyError, ValueError):
        ok = False
    r["pass"] = int(ok)
    n_pass += ok
    w.writerow(r)
print(f"n={len(rows)} n_pass={n_pass} frac={n_pass/len(rows):.4f} "
      f"filter: interaction_pae<{a.pae} and {a.rmsd_col}<{a.rmsd}", file=sys.stderr)
