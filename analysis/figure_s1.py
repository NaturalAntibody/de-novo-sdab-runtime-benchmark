"""Figure S1: wall-clock time per unit of work, by pipeline phase, in the fixed-budget runtime benchmarks.

Data: analysis/figures/stage_times_per_unit.csv, one row per (run, unit, stage), written by
analysis/export_stage_times.py from results/. Three runs per workflow (seeds 1001,
2002, 3003), 8 GPU-hours each, one NVIDIA L40S. Each workflow's own logged stages are grouped into five computational steps
(STEPS), each coloured by the phase of the paper's protocol it belongs to (Phases I-III, or computational overhead);
mBER's design step couples Phases I and II, so it blends their two colours. Segments: mean over the three runs of each run's mean minutes per unit; labels: mean ± SD over the
three runs; above each bar: the total per unit, mean ± SD; under each workflow: its unit of work.

Style: seaborn's defaults (plot_style.py), phases in colours of its default palette.

  uv run --project analysis python analysis/figure_s1.py          # -> analysis/figures/Figure_S1.png (600 dpi) + .pdf
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

import plot_style  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE / "figures" / "stage_times_per_unit.csv"
OUT = HERE / "figures" / "Figure_S1"

WORKFLOWS = ["BoltzGen", "mBER", "RFantibody"]
# computational step (bottom to top) -> {workflow: [its stages, as named in the timing logs]}
STEPS = {
    "Compilation": {"mBER": ["precompile"]},
    "Design": {"BoltzGen": ["design"], "mBER": ["design"], "RFantibody": ["rfdiffusion"]},
    "Inverse folding": {"BoltzGen": ["inverse_folding"], "RFantibody": ["proteinmpnn"]},
    "Refolding": {"BoltzGen": ["folding"], "mBER": ["eval"], "RFantibody": ["rf2"]},
    "Analysis": {"BoltzGen": ["analysis", "filtering"]},
}
# phase -> index of its colour in seaborn's default palette
PHASES = {"Overhead": 7, "Phase I: Generation": 8, "Phase II: Refinement": 0, "Phase III: Selection": 3}
STEP_PHASE = {"Compilation": "Overhead", "Design": "Phase I: Generation", "Inverse folding": "Phase II: Refinement",
              "Refolding": "Phase III: Selection", "Analysis": "Phase III: Selection"}
COUPLED = {("mBER", "Design"): ("Phase I: Generation", "Phase II: Refinement")}   # bottom to top colour
NAME_MIN = 1.0   # min; thinner segments carry their step's name beside the value
TOTAL = "Total"
UNITS = {"BoltzGen": "50 designs", "mBER": "1 trajectory", "RFantibody": "10 backbones × 10 sequences"}
SIZE = (6.26, 4.6)   # in
BAR_WIDTH = 0.45


def step_stats(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Mean and SD over runs of each run's mean minutes per unit, per (step or total) x workflow."""
    stage_to_step = {(w, s): p for p, by in STEPS.items() for w, ss in by.items() for s in ss}
    unmapped = {(w, s) for w, s in zip(df.tool, df.stage)} - set(stage_to_step)
    if unmapped:
        raise SystemExit(f"stages without a step: {sorted(unmapped)}")
    df = df.assign(step=[stage_to_step[(w, s)] for w, s in zip(df.tool, df.stage)])
    per_unit = df.pivot_table(index=["tool", "run_id", "unit"], columns="step", values="wall_s",
                              aggfunc="sum", fill_value=0.0)
    per_unit[TOTAL] = per_unit.sum(axis=1)
    run_means = per_unit.groupby(level=["tool", "run_id"]).mean() / 60.0
    g = run_means.groupby(level="tool")
    return g.mean().T[WORKFLOWS], g.std(ddof=1).T[WORKFLOWS]


def pm(m: float, s: float) -> str:
    return f"{plot_style.fmt1(m)} ± {'<0.1' if s < 0.05 else plot_style.fmt1(s)}"


def build(out: Path = OUT, data: Path = DATA) -> None:
    mean, sd = step_stats(pd.read_csv(data))
    plot_style.apply()
    palette = sns.color_palette()
    colors = {p: palette[i] for p, i in PHASES.items()}
    fig, ax = plt.subplots(figsize=SIZE, layout="constrained")
    top = float(mean.loc[TOTAL].max()) * 1.1
    for j, w in enumerate(WORKFLOWS):
        bottom, labels = 0.0, []
        for p in STEPS:
            v = mean.at[p, w]
            if v <= 0:
                continue
            coupled = COUPLED.get((w, p))
            ax.bar(j, v, BAR_WIDTH, bottom=bottom, color="none" if coupled else colors[STEP_PHASE[p]],
                   edgecolor="white", linewidth=0.6, zorder=2)
            if coupled:
                ax.imshow(np.linspace(0, 1, 256)[:, None], origin="lower", aspect="auto", zorder=1.9,
                          cmap=LinearSegmentedColormap.from_list("coupled", [colors[c] for c in coupled]),
                          extent=(j - BAR_WIDTH / 2, j + BAR_WIDTH / 2, bottom, bottom + v))
            label = pm(v, sd.at[p, w])
            if v >= NAME_MIN:
                ax.text(j, bottom + v / 2, p, ha="center", va="center", fontsize=8, color="black", zorder=3)
            else:
                label = f"{p}\n{label}"
            labels.append((bottom + v / 2, label))
            bottom += v
        # value labels right of the bar, at the segment's middle but never closer than one text line
        y = -top
        for mid, label in labels:
            y = max(mid, y + 0.05 * top)
            ax.annotate(label, (j + BAR_WIDTH / 2, mid), xytext=(j + BAR_WIDTH / 2 + 0.05, y), va="center",
                        fontsize=8, zorder=4, bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8}, arrowprops={"arrowstyle": "-", "color": "0.5", "linewidth": 0.6,
                                                "shrinkA": 0, "shrinkB": 0})
        ax.annotate(f"{TOTAL} {pm(mean.at[TOTAL, w], sd.at[TOTAL, w])}", (j, bottom), xytext=(0, 3),
                    textcoords="offset points", ha="center", va="bottom", fontsize=9, zorder=4,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8})
    ax.set_xticks(range(len(WORKFLOWS)), [f"{w}\nunit: {UNITS[w]}".replace(" × ", "\n× ") for w in WORKFLOWS])
    ax.set_xlim(-0.45, len(WORKFLOWS) - 0.25)
    ax.set_ylim(0, top)
    ax.xaxis.grid(False)
    ax.set_ylabel("Wall-clock time per unit of work (min)")
    ax.set_title("Time per unit of work by pipeline phase, on one NVIDIA L40S GPU", fontsize=11)
    fig.legend([Patch(color=c) for c in colors.values()], list(colors), loc="outside lower center",
               ncols=len(colors), fontsize=8, title="Pipeline stage", title_fontsize=9, frameon=False)
    out.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".png", ".pdf"):
        fig.savefig(out.with_suffix(suffix), dpi=600)
        print(f"wrote {out.with_suffix(suffix)}")
    plt.close(fig)
    print(mean.round(2).to_string(), sd.round(2).to_string(), sep="\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT, help="output path without suffix")
    ap.add_argument("--data", type=Path, default=DATA)
    a = ap.parse_args()
    build(a.out, a.data)


if __name__ == "__main__":
    main()
