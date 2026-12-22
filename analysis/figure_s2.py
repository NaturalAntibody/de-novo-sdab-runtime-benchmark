"""Figure S2: cumulative filter-passing designs over GPU-hours in the fixed-budget runtime benchmarks.

Data: analysis/figures/cumulative_designs.csv, one row per finished unit of work (plus job start), written by
analysis/export_cumulative.py from results/. Three runs per workflow (seeds 1001, 2002, 3003),
8 GPU-hours each, one NVIDIA L40S. One thin step curve per run, in a shade of the workflow's colour (light to
dark: seed 1001, 2002, 3003); BoltzGen and RFantibody start a unit of work only if it can finish within the budget,
so their curves are held flat from their last unit to 8 h. Per workflow, a trend line (long dashes, short dashes or dash-dot: TREND_STYLE) through the origin with
slope = mean over the three runs of the run's rate (filter-passing designs at 8 h / 8 GPU-hours) and a band of
± SD (ddof=1) of the rates; the legend gives that mean ± SD. The number at the right of each run curve is its count at 8 h.

Style: seaborn's defaults (plot_style.py); the workflows take the palette's first three colours.

  uv run --project analysis python analysis/figure_s2.py          # -> analysis/figures/Figure_S2.png (600 dpi) + .pdf
"""

from __future__ import annotations

import argparse
import colorsys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

import plot_style  # noqa: E402
from figure_s1 import WORKFLOWS  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE / "figures" / "cumulative_designs.csv"
OUT = HERE / "figures" / "Figure_S2"

BUDGET_H = 8.0
SIZE = (6.26, 3.4)                    # in
SEED_LIGHTNESS = (1.15, 0.75)        # run curves: HLS lightness factor of the first (lightest) and last seed
RUN_LW, RUN_ALPHA = 0.8, 0.6          # run curves are drawn thin and faint under the trend lines
TREND_LW, BAND_ALPHA = 1.6, 0.15      # trend line and its ± SD band
# trend line pattern per workflow, so that telling them apart does not need colour
TREND_STYLE = {"BoltzGen": dict(ls=(0, (5.0, 1.5))), "mBER": dict(ls=(0, (2.2, 1.4))),
               "RFantibody": dict(ls=(0, (2.6, 1.9, 0.01, 1.9)), dash_capstyle="round")}
LABEL_DARKEN = 0.65                   # end-count labels: the curve's colour at this fraction of its lightness
LABEL_GAP = 0.045                     # minimum vertical gap between end-count labels, as a fraction of the y range


def darker(hex_color: str, factor: float = LABEL_DARKEN) -> str:
    """The same hue with its HLS lightness scaled by factor."""
    r, g, b = (int(hex_color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hls_to_rgb(h, l * factor, s))


def shade(hex_color: str, k: int, n: int = 3) -> str:
    """k-th of n shades of a colour, light to dark: HLS lightness scaled from SEED_LIGHTNESS[0] to [1]."""
    r, g, b = (int(hex_color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    hi, lo = SEED_LIGHTNESS
    f = hi + (lo - hi) * k / max(n - 1, 1)
    return "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hls_to_rgb(h, min(0.92, l * f), s))


def spread(ys: list[float], gap: float) -> list[float]:
    """Label positions for values ys (any order): sorted upwards, at least gap apart, centred on the originals."""
    order = sorted(range(len(ys)), key=ys.__getitem__)
    pos = [ys[i] for i in order]
    for _ in range(50):
        moved = False
        for k in range(1, len(pos)):
            if pos[k] - pos[k - 1] < gap:
                push = (gap - (pos[k] - pos[k - 1])) / 2
                pos[k - 1] -= push
                pos[k] += push
                moved = True
        if not moved:
            break
    out = [0.0] * len(ys)
    for k, i in enumerate(order):
        out[i] = pos[k]
    return out


def build(out: Path = OUT, data: Path = DATA) -> None:
    df = pd.read_csv(data)
    plot_style.apply()
    colors = dict(zip(WORKFLOWS, sns.color_palette().as_hex()))
    xs = [0.0, BUDGET_H]
    fig, ax = plt.subplots(figsize=SIZE, layout="constrained")
    ends = []                     # (final count, colour) per run, for the end labels
    rates = {}
    for tool in WORKFLOWS:
        c = colors[tool]
        finals = []
        runs = df[df.tool == tool].groupby("seed", sort=True)
        for k, (_seed, g) in enumerate(runs):
            g = g.sort_values("gpu_h")
            x = list(g.gpu_h) + [BUDGET_H]
            y = list(g.cum_accepted) + [g.cum_accepted.iat[-1]]
            ax.step(x, y, where="post", color=shade(c, k, runs.ngroups), lw=RUN_LW, alpha=RUN_ALPHA)
            ends.append((int(y[-1]), c))
            finals.append(y[-1])
        r = pd.Series(finals, dtype=float) / BUDGET_H      # filter-passing designs per GPU-hour, per run
        m, s = r.mean(), r.std(ddof=1)
        rates[tool] = (m, s)
        ax.fill_between(xs, [(m - s) * v for v in xs], [(m + s) * v for v in xs], color=c, alpha=BAND_ALPHA, lw=0)
        ax.plot(xs, [m * v for v in xs], color=c, lw=TREND_LW, **TREND_STYLE[tool],
                label=f"{tool} ({plot_style.fmt1(m)} ± {plot_style.fmt1(s)} per GPU-hour)")
    ax.set_xlim(0, BUDGET_H)
    ax.set_ylim(bottom=0)
    ymax = ax.get_ylim()[1]
    for (n, c), yl in zip(ends, spread([n for n, _ in ends], LABEL_GAP * ymax)):
        ax.annotate(str(n), (BUDGET_H, yl), xytext=(4, 0), textcoords="offset points", ha="left", va="center",
                    color=darker(c), fontsize="small", annotation_clip=False)
    ax.set_xticks(range(0, int(BUDGET_H) + 1))
    ax.set_xlabel("GPU-hours from job start (one NVIDIA L40S)")
    ax.set_ylabel("Designs passing the workflow's own filter")
    ax.legend(loc="upper left", handlelength=3.2)
    out.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".png", ".pdf"):
        fig.savefig(out.with_suffix(suffix), dpi=600)
        print(f"wrote {out.with_suffix(suffix)}")
    plt.close(fig)
    print(df.groupby(["tool", "seed"]).cum_accepted.max().to_string())
    print(pd.DataFrame(rates, index=["rate_mean", "rate_sd"]).T.round(2).to_string())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT, help="output path without suffix")
    ap.add_argument("--data", type=Path, default=DATA)
    a = ap.parse_args()
    build(a.out, a.data)


if __name__ == "__main__":
    main()
