"""Per-trajectory table from an mBER log (one line per trajectory).

Usage: python3 scripts/bench/parse_mber_log.py <mber stdout log> <output_dir with accepted.csv> > per_trajectory.tsv
Columns: traj_index traj_name seed precompile_s design_s eval_s early_stop n_seqs_evaluated n_accepted max_accepted_iptm
traj_name / n_accepted / max_accepted_iptm come from accepted.csv (traj_name is blank for trajectories with no accepted design).
"""
import csv
import re
import sys
from pathlib import Path

log, outdir = Path(sys.argv[1]), Path(sys.argv[2])
acc = {}
acc_csv = outdir / "accepted.csv"
if acc_csv.exists():
    for r in csv.DictReader(acc_csv.open()):
        acc.setdefault(r["trajectory_name"], []).append(r)

rows, cur = [], None
pat = {
    "seed": re.compile(r"Generated random seed for trajectory: (\d+)"),
    "precompile": re.compile(r"TrajectoryModule\._precompile_model completed in ([\d.]+)"),
    "design": re.compile(r"TrajectoryModule\.run completed in ([\d.]+)"),
    "eval": re.compile(r"EvaluationModule\.run completed in ([\d.]+)"),
    "early": re.compile(r"Early stopping design due to low iPTM\. Exiting"),
    "evalseq": re.compile(r"Evaluating binder sequence (\d+)/(\d+)"),
}
for line in log.open(errors="replace"):
    m = pat["seed"].search(line)
    if m:
        cur = {"seed": m.group(1), "precompile_s": "", "design_s": "", "eval_s": "", "early_stop": 0, "n_seqs_evaluated": 0}
        rows.append(cur)
        continue
    if cur is None:
        continue
    for k, col in (("precompile", "precompile_s"), ("design", "design_s"), ("eval", "eval_s")):
        m = pat[k].search(line)
        if m:
            cur[col] = m.group(1)
    if pat["early"].search(line):
        cur["early_stop"] = 1
    m = pat["evalseq"].search(line)
    if m:
        cur["n_seqs_evaluated"] = max(cur["n_seqs_evaluated"], int(m.group(1)))

names = sorted({n for n in acc})  # trajectory names are <target>_<seed>
print("\t".join(["traj_index", "traj_name", "seed", "precompile_s", "design_s", "eval_s", "early_stop",
                 "n_seqs_evaluated", "n_accepted", "max_accepted_iptm"]))
for i, r in enumerate(rows, 1):
    name = next((n for n in names if n.endswith("_" + r["seed"])), "")
    a = acc.get(name, [])
    best = max((float(x["i_ptm"]) for x in a), default=float("nan"))
    print("\t".join(map(str, [i, name, r["seed"], r["precompile_s"], r["design_s"], r["eval_s"], r["early_stop"],
                              r["n_seqs_evaluated"], len(a), "" if not a else f"{best:.4f}"])))
