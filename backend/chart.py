"""Daily close price chart rendered with matplotlib."""

import io

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import StrMethodFormatter


def render_price_chart(frame: pd.DataFrame) -> bytes:
    """Render the close series as a PNG image and return its bytes."""
    dates = frame.index
    if dates.tz is not None:
        dates = dates.tz_convert("UTC").tz_localize(None)
    closes = frame["close"].astype(float)

    first_close = float(closes.iloc[0])
    last_close = float(closes.iloc[-1])
    line_color = "#34d399" if last_close >= first_close else "#f87171"

    fig, ax = plt.subplots(figsize=(10, 3.2), dpi=120)
    fig.patch.set_facecolor("#111215")
    ax.set_facecolor("#111215")

    ax.plot(dates, closes, color=line_color, linewidth=1.6)
    ax.grid(axis="y", color="#2f333b", linewidth=0.6)
    ax.tick_params(colors="#a1a1aa", labelsize=8)
    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=7))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.margins(x=0.01)

    buffer = io.BytesIO()
    fig.savefig(
        buffer,
        format="png",
        bbox_inches="tight",
        facecolor=fig.get_facecolor(),
    )
    plt.close(fig)
    buffer.seek(0)
    return buffer.getvalue()
