"""Per-unit stage times of the nine production runs, for Figure S1 of the manuscript.

    uv run --project analysis python analysis/export_stage_times.py [OUT.csv]     # default: analysis/figures/stage_times_per_unit.csv

One row per (run, unit, stage): wall-clock seconds that unit spent in that stage.
  BoltzGen    unit = chunk of 50 designs;        stages design, inverse_folding, folding, analysis, filtering
  RFantibody  unit = chunk of 10 x 10 designs;   stages rfdiffusion, proteinmpnn, rf2
  mBER        unit = one trajectory;             stages precompile (JAX compilation), design, eval
              (from per_trajectory.tsv; the last trajectory, cut off by the budget, has no eval and is left out)
Reads results/ (or $BENCH_RESULTS), like bench_data.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

import bench_data as b

OUT = Path(__file__).parent / "figures" / "stage_times_per_unit.csv"


def rows_for(run) -> pd.DataFrame:
    d = b.LOGS / run.run_id
    seed = int(run.run_id.rsplit("_s", 1)[1])
    if run.tool == "mBER":
        t = pd.read_csv(d / "per_trajectory.tsv", sep="\t").dropna(subset=["eval_s"])
        long = t.melt(id_vars="traj_index", value_vars=["precompile_s", "design_s", "eval_s"],
                      var_name="stage", value_name="wall_s")
        long["unit"] = long.traj_index.map(lambda i: f"traj{int(i):04d}")
        long["stage"] = long.stage.str.removesuffix("_s")
    else:
        t = pd.read_csv(d / "timing.tsv", sep="\t")
        t = t[t.stage.str.match(r"^c\d{3}_")]
        long = pd.DataFrame({"unit": t.stage.str[:4], "stage": t.stage.str[5:], "wall_s": t.wall_s})
    long.insert(0, "seed", seed)
    long.insert(0, "tool", run.tool)
    long.insert(0, "run_id", run.run_id)
    return long[["run_id", "tool", "seed", "unit", "stage", "wall_s"]]


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    runs = b.discover(include_original=False)
    df = pd.concat([rows_for(r) for r in runs], ignore_index=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    per_unit = df.groupby(["tool", "run_id", "unit"]).wall_s.sum().groupby(["tool", "run_id"]).agg(["count", "mean"])
    print(f"{len(df)} rows -> {out}\n{(per_unit.assign(mean_min=per_unit['mean'] / 60)).round(2)}")


if __name__ == "__main__":
    main()
