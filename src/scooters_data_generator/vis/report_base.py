"""Common style and data access of the dataset reports"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import duckdb
from duckdb import DuckDBPyConnection
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.layout_engine import ConstrainedLayoutEngine
from matplotlib.ticker import StrMethodFormatter

# Paris: blue of the street signs, red of the city flag and gold of the domes
# Trips and users are blue, money and highlighted values are gold
BLUE = "#4472d2"
RED = "#e5484d"
GOLD = "#e0b040"
BACKGROUND_COLOR = "#070d19"
TEXT_COLOR = "#e6ebf2"
SECONDARY_COLOR = "#94a3b8"
GRID_COLOR = "#1d293b"

# Value of trip_details.is_weekend, color and label
DAY_TYPES = [(False, BLUE, "Workday"), (True, RED, "Weekend")]


def connect_dataset(output_dir: Path, timezone: str) -> DuckDBPyConnection:
    """Tables of the database together with the files for separate lessons"""
    connection = duckdb.connect(config={"TimeZone": timezone})
    connection.execute(f"attach '{output_dir / 'scooters.duckdb'}' as dataset (read_only)")
    connection.execute("use dataset.scooters_raw")
    for name in ("age_groups", "city_monthly_stats", "costs", "event_types", "scooters"):
        connection.execute(f"create temp view {name} as from read_csv('{output_dir / name}.csv')")
    connection.execute(f"""
        create temp view weather as
        select date::date as date, condition from read_json('{output_dir / "weather.json"}')
    """)
    # The age is counted in the year of the season, a trip without duration is not a free one
    connection.execute("""
        create temp view user_details as
        select *, (select min(year(started_at)) from trips) - year(birth_date) as age from users
    """)
    connection.execute("""
        create temp view trip_details as
        select trips.*, started_at::date as date, isodow(started_at) > 5 as is_weekend,
            price = 0 and started_at < finished_at as is_free, age
        from trips join user_details as u on u.id = user_id
    """)
    return connection


def create_figure(title: str, height: float) -> Figure:
    layout = ConstrainedLayoutEngine(w_pad=0.15, h_pad=0.15, hspace=0.05, wspace=0.03)
    fig = Figure(figsize=(16, height), facecolor=BACKGROUND_COLOR, layout=layout)
    fig.suptitle(title, x=0.045, ha="left", fontsize=22, fontweight="bold", color=TEXT_COLOR)
    return fig


def set_title(ax: Axes, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=14, fontweight="bold", color=TEXT_COLOR)


def style_axes(ax: Axes, title: str, x_label: str, y_label: str, y_format: str = "{x:,.0f}") -> None:
    set_title(ax, title)
    ax.set_xlabel(x_label, color=SECONDARY_COLOR)
    ax.set_ylabel(y_label, color=SECONDARY_COLOR)
    ax.yaxis.set_major_formatter(StrMethodFormatter(y_format))
    ax.set_facecolor(BACKGROUND_COLOR)
    ax.tick_params(length=0, pad=8, labelcolor=SECONDARY_COLOR)
    ax.spines[["top", "left", "right"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID_COLOR)
    ax.grid(axis="y", color=GRID_COLOR, linewidth=1)
    ax.set_axisbelow(True)


def plot_totals(ax: Axes, totals: Sequence[tuple[str, str]]) -> None:
    """Row of the main numbers with their labels"""
    ax.set_axis_off()
    for i, (label, value) in enumerate(totals):
        x = i / len(totals)
        ax.text(x, 0.75, label, transform=ax.transAxes, fontsize=12, color=SECONDARY_COLOR)
        ax.text(x, 0.25, value, transform=ax.transAxes, fontsize=24, fontweight="bold", color=TEXT_COLOR)


def plot_horizontal_bars(
    ax: Axes,
    title: str,
    bars: Sequence[tuple[str, float]],
    value_format: str = "{:,.0f}",
    color: str = BLUE,
    highlight: str | None = None,
) -> None:
    """Bars from top to bottom with values instead of the axis"""
    set_title(ax, title)
    labels, values = zip(*bars)
    colors = [GOLD if label == highlight else color for label in labels]
    container = ax.barh(labels, values, height=0.6, color=colors)
    ax.bar_label(container, fmt=value_format, padding=6, fontsize=11, color=TEXT_COLOR)
    ax.set_facecolor(BACKGROUND_COLOR)
    ax.invert_yaxis()
    ax.margins(x=0.15)
    ax.set_xticks([])
    ax.tick_params(length=0, pad=8, labelsize=11, labelcolor=SECONDARY_COLOR)
    ax.spines[:].set_visible(False)


def add_legend(ax: Axes, **kwargs: Any) -> None:
    ax.legend(frameon=False, labelcolor=TEXT_COLOR, **kwargs)


def style_map(ax: Axes, title: str) -> None:
    """Map without axes and with the credit required by OpenStreetMap"""
    set_title(ax, title)
    ax.set(xticks=[], yticks=[], xlabel="", ylabel="", facecolor=BACKGROUND_COLOR)
    ax.spines[:].set_visible(False)
    ax.set_aspect("equal", adjustable="datalim")
    ax.text(
        0.99,
        0.012,
        "© OpenStreetMap contributors",
        transform=ax.transAxes,
        color=SECONDARY_COLOR,
        fontsize=9,
        ha="right",
    )
