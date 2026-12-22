"""Collect every generated design of one run into a flat table, and copy the accepted designs' structures.

Usage: python3 scripts/bench/collect_designs.py <mber|rfab|bg> <bench_dir: logs/<run_id>> <out_dir: outputs/<run_id>>

Writes into <bench_dir>:
  designs.tsv           one row per generated design: run_id, tool, unit, design_id, sequence (designed chain), accepted
                        (0/1, the tool's own filter), and the tool's filter metrics
  accepted/             structures of the accepted designs, gzipped:
                          mBER        AF-Multimer complex model from mBER's evaluation   <design_id>.pdb.gz
                          RFantibody  RoseTTAFold2 prediction from the RF2 step            <design_id>.pdb.gz
                          BoltzGen    designed complex with its inverse-folded sequence  <design_id>.cif.gz
Counts are cross-checked against events.tsv (the same numbers the analysis uses); exits 3 on a mismatch.
Only finished units are included (mBER's trajectory cut off by the budget left no designs).
"""
import csv
import gzip
import json
import shutil
import sys
from pathlib import Path

THREE = {"ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C", "GLN": "Q", "GLU": "E", "GLY": "G", "HIS": "H",
         "ILE": "I", "LEU": "L", "LYS": "K", "MET": "M", "PHE": "F", "PRO": "P", "SER": "S", "THR": "T", "TRP": "W",
         "TYR": "Y", "VAL": "V"}


def gz_copy(src: Path, dst: Path):
    with open(src, "rb") as fi, gzip.open(dst, "wb", compresslevel=9) as fo:
        shutil.copyfileobj(fi, fo)


def gz_text(text: str, dst: Path):
    with gzip.open(dst, "wt", compresslevel=9) as fo:
        fo.write(text)


def read_quiver(path: Path) -> dict:
    """RFantibody .qv: 'QV_TAG <tag>' starts a record, followed by optional 'QV_SCORE' and PDB lines."""
    recs, tag, buf = {}, None, []
    for line in path.open():
        if line.startswith("QV_TAG"):
            if tag is not None:
                recs[tag] = "".join(buf)
            tag, buf = line.split()[1], []
        elif not line.startswith("QV_SCORE"):
            buf.append(line)
    if tag is not None:
        recs[tag] = "".join(buf)
    return recs


def chain_seq(pdb: str, chain: str = "H") -> str:
    seq, last = [], None
    for l in pdb.splitlines():
        if l.startswith("ATOM") and l[21] == chain:
            key = (l[22:27])
            if key != last:
                seq.append(THREE.get(l[17:20], "X"))
                last = key
    return "".join(seq)


def mber(run_id, out: Path, acc_dir: Path):
    rows = []
    for ev in sorted(out.glob("runs/*/evaluation_data/evaluation_data.json")):
        traj = ev.parents[1].name
        for i, b in enumerate(json.load(ev.open())["binders"]):
            iptm, plddt = float(b["i_ptm"]), float(b["plddt"])
            ok = int(iptm >= 0.75 and plddt >= 0.70)          # mBER default filter (docs/protocol.md §3)
            did = f"{traj}_binder-{i}"
            rows.append({"unit": traj, "design_id": did, "sequence": b["binder_seq"], "accepted": ok,
                         "i_ptm": f"{iptm:.4f}", "plddt": f"{plddt:.4f}", "ptm": f"{float(b['ptm']):.4f}",
                         "i_pae": f"{float(b['i_pae']):.4f}"})
            if ok:
                gz_copy(ev.parent / b["complex_pdb"], acc_dir / f"{did}.pdb.gz")
    return rows


def rfab(run_id, out: Path, acc_dir: Path):
    rows = []
    for c in sorted(out.glob("c[0-9][0-9][0-9]")):
        recs = read_quiver(c / "3_rf2.qv")
        for r in csv.DictReader((c / "per_design.tsv").open(), delimiter="\t"):
            did = f"{c.name}_{r['tag']}"
            pdb = recs[r["tag"]]
            ok = int(r["pass"])
            rows.append({"unit": c.name, "design_id": did, "sequence": chain_seq(pdb, "H"), "accepted": ok,
                         "interaction_pae": r["interaction_pae"], "target_aligned_cdr_rmsd": r["target_aligned_cdr_rmsd"],
                         "pred_lddt": r["pred_lddt"], "backbone": f"{c.name}_{r['tag'].split('_dldesign')[0]}"})
            if ok:
                gz_text(pdb, acc_dir / f"{did}.pdb.gz")
    return rows


def bg(run_id, out: Path, acc_dir: Path):
    rows = []
    for c in sorted(out.glob("c[0-9][0-9][0-9]")):
        for r in csv.DictReader((c / "final_ranked_designs/all_designs_metrics.csv").open()):
            did = f"{c.name}_{r['id']}"
            ok = int(r["pass_filters"] in ("True", "true", "1"))
            rows.append({"unit": c.name, "design_id": did, "sequence": r["designed_chain_sequence"], "accepted": ok,
                         "design_to_target_iptm": r.get("design_to_target_iptm", ""),
                         "filter_rmsd": r.get("filter_rmsd", ""), "design_ptm": r.get("design_ptm", "")})
            if ok:
                gz_copy(c / "intermediate_designs_inverse_folded" / f"{r['id']}.cif", acc_dir / f"{did}.cif.gz")
    return rows


def main():
    tool, bench, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    run_id = bench.name
    acc_dir = bench / "accepted"
    if acc_dir.exists():
        shutil.rmtree(acc_dir)
    acc_dir.mkdir()
    rows = {"mber": mber, "rfab": rfab, "bg": bg}[tool](run_id, out, acc_dir)
    cols = ["run_id", "tool", "unit", "design_id", "sequence", "accepted"]
    extra = [k for k in rows[0] if k not in cols] if rows else []
    with (bench / "designs.tsv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols + extra, delimiter="\t")
        w.writeheader()
        for r in rows:
            w.writerow({"run_id": run_id, "tool": tool, **r})
    # cross-check against events.tsv
    ev = list(csv.DictReader((bench / "events.tsv").open(), delimiter="\t"))
    gen, acc = sum(int(e["generated"]) for e in ev), sum(int(e["accepted"]) for e in ev)
    n_acc = sum(r["accepted"] for r in rows)
    n_files = len(list(acc_dir.iterdir()))
    ok = len(rows) == gen and n_acc == acc == n_files
    print(f"{run_id}: designs={len(rows)} (events {gen}) accepted={n_acc} (events {acc}) structures={n_files} "
          f"distinct_sequences={len({r['sequence'] for r in rows})} -> {'ok' if ok else 'MISMATCH'}")
    sys.exit(0 if ok else 3)


if __name__ == "__main__":
    main()
