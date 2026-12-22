"""Plot style of the figure scripts: seaborn's defaults (colour palette "deep") on a white grid, set in DM Sans
(analysis/fonts, SIL Open Font Licence 1.1)."""
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import matplotlib
import seaborn as sns
from matplotlib import font_manager

FONT_FILE = Path(__file__).resolve().parent / "fonts" / "DMSans[opsz,wght].ttf"
FONT = "DM Sans"


def fmt1(v: float) -> str:
    """One decimal place, rounded half-up as in the manuscript (3.25 -> 3.3)."""
    return str(Decimal(repr(round(float(v), 9))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def apply() -> None:
    """Register the bundled font and set the theme."""
    font_manager.fontManager.addfont(FONT_FILE)
    sns.set_theme(context="paper", style="whitegrid", font=FONT, rc={"font.sans-serif": [FONT, "DejaVu Sans"]})
    matplotlib.rcParams["pdf.fonttype"] = 42
