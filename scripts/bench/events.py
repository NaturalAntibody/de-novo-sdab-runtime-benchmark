"""Write rows for logs/<run_id>/events.tsv: one row per finished unit of work (an mBER trajectory or a chunk).

events.tsv is the common input for the "cumulative designs vs GPU-hours" plot. Columns:
    t_epoch    when the unit finished (Unix seconds)
    unit       trajectory id or chunk id
    attempts   attempts in this unit (mBER: 1 trajectory; RFantibody: backbones; BoltzGen: intermediate designs)
    generated  sequences produced in this unit (mBER: sequences evaluated; RFantibody: sequences; BoltzGen: designs)
    accepted   of those, how many pass the tool's own filter (docs/protocol.md §3)

Usage:
    events.py header
    events.py mber <mber_out_dir> <per_trajectory.tsv>       # all trajectories; time = mtime of runs/<traj>/design_summary.yaml
    events.py rfab_chunk <chunk_id> <per_design.tsv> <n_backbones>   # one row, time = now
    events.py bg_chunk <chunk_id> <chunk_out_dir> <num_designs>      # one row, time = now
"""
import csv
import sys
import time
from pathlib import Path

COLS = ["t_epoch", "unit", "attempts", "generated", "accepted"]


def row(*vals):
    print("\t".join(str(v) for v in vals))


def mber(out_dir, per_traj):
    out_dir = Path(out_dir)
    rows = list(csv.DictReader(open(per_traj), delimiter="\t"))
    for r in rows:
        summ = next(iter((out_dir / "runs").glob(f"*_{r['seed']}/design_summary.yaml")), None)
        if summ is None:  # trajectory killed by the budget timeout before it was written: not a finished unit
            continue
        row(f"{summ.stat().st_mtime:.3f}", f"traj{int(r['traj_index']):04d}", 1, r["n_seqs_evaluated"], r["n_accepted"])


def rfab_chunk(chunk_id, per_design, n_backbones):
    rows = list(csv.DictReader(open(per_design), delimiter="\t"))
    row(f"{time.time():.3f}", chunk_id, n_backbones, len(rows), sum(int(r["pass"]) for r in rows))


def bg_chunk(chunk_id, chunk_dir, num_designs):
    f = Path(chunk_dir) / "final_ranked_designs" / "all_designs_metrics.csv"
    rows = list(csv.DictReader(open(f))) if f.exists() else []
    row(f"{time.time():.3f}", chunk_id, num_designs, len(rows), sum(r.get("pass_filters") == "True" for r in rows))


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "header":
        row(*COLS)
    else:
        {"mber": mber, "rfab_chunk": rfab_chunk, "bg_chunk": bg_chunk}[cmd](*args)
