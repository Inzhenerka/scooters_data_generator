from pathlib import Path

import duckdb
from duckdb import DuckDBPyConnection
from matplotlib.axes import Axes
from matplotlib.dates import DateFormatter, MonthLocator, date2num
from matplotlib.figure import Figure
from matplotlib.layout_engine import ConstrainedLayoutEngine
from matplotlib.ticker import StrMethodFormatter

from scooters_data_generator.city_utils import CityZone
from scooters_data_generator.vis.plot_trips import BACKGROUND_COLOR, plot_trips

# Paris: blue of the street signs, red of the city flag and gray of the zinc roofs
WORKDAY_COLOR = "#4472d2"
WEEKEND_COLOR = "#e5484d"
NEUTRAL_COLOR = "#9aa7b5"
TEXT_COLOR = "#e6ebf2"
SECONDARY_COLOR = "#94a3b8"
GRID_COLOR = "#1d293b"


def plot_report(database: Path, weather: Path, city_zone: CityZone, timezone: str, title: str, file: Path) -> None:
    """One-page overview of the generated dataset"""
    layout = ConstrainedLayoutEngine(w_pad=0.15, h_pad=0.15, hspace=0.05, wspace=0.03)
    fig = Figure(figsize=(16, 18), facecolor=BACKGROUND_COLOR, layout=layout)
    fig.suptitle(title, x=0.045, ha="left", fontsize=22, fontweight="bold", color=TEXT_COLOR)
    grid = fig.add_gridspec(5, 12, height_ratios=[0.35, 0.9, 0.9, 1, 1])
    with duckdb.connect(database, read_only=True, config={"TimeZone": timezone}) as connection:
        connection.execute("use scooters_raw")
        _plot_totals(fig.add_subplot(grid[0, :]), connection, database)
        _plot_map(fig.add_subplot(grid[1:3, :8]), connection, city_zone)
        _plot_hours(fig.add_subplot(grid[1, 8:]), connection)
        _plot_histogram(
            fig.add_subplot(grid[2, 8:]),
            connection,
            "Users by number of trips",
            "Trips per user",
            "Users",
            "select count(*) from trips group by user_id",
            bin_width=10,
        )
        _plot_days(fig.add_subplot(grid[3, :]), connection, weather)
        _plot_histogram(
            fig.add_subplot(grid[4, :3]),
            connection,
            "Users by age",
            "Age in the season, years",
            "Users",
            "select (select min(year(started_at)) from trips) - year(birth_date) from users",
            bin_width=1,
        )
        _plot_histogram(
            fig.add_subplot(grid[4, 3:6]),
            connection,
            "Trips by duration",
            "Minutes",
            "Trips",
            "select epoch(finished_at - started_at) / 60 from trips",
            bin_width=5,
        )
        _plot_histogram(
            fig.add_subplot(grid[4, 6:9]),
            connection,
            "Paid trips by price",
            "Price, €",
            "Trips",
            "select price / 100 from trips where price > 0",
            bin_width=1,
        )
        _plot_defects(fig.add_subplot(grid[4, 9:]), connection)
    fig.savefig(file, dpi=100)


def _plot_totals(ax: Axes, connection: DuckDBPyConnection, database: Path) -> None:
    [(trips, days, revenue, users, events)] = connection.sql("""
        select count(*), count(distinct started_at::date), sum(price) / 100,
            (select count(*) from users), (select count(*) from events)
        from trips
    """).fetchall()
    totals = [
        ("Trips", f"{trips:,}"),
        ("Days with trips", f"{days:,}"),
        ("Revenue", f"€{revenue:,.0f}"),
        ("Users", f"{users:,}"),
        ("Events", f"{events:,}"),
        ("Database size", f"{database.stat().st_size / 1e6:.1f} MB"),
    ]
    ax.set_axis_off()
    for i, (label, value) in enumerate(totals):
        x = i / len(totals)
        ax.text(x, 0.75, label, transform=ax.transAxes, fontsize=12, color=SECONDARY_COLOR)
        ax.text(x, 0.25, value, transform=ax.transAxes, fontsize=24, fontweight="bold", color=TEXT_COLOR)


def _plot_map(ax: Axes, connection: DuckDBPyConnection, city_zone: CityZone) -> None:
    _set_title(ax, "Trips by street")
    parking_nodes: dict[tuple[float, float], int] = {p.coordinates: p.graph_node for p in city_zone.parking}
    trips = connection.sql("select start_lat, start_lon, finish_lat, finish_lon from trips").fetchall()
    plot_trips(
        ax,
        city_zone.graph,
        [
            (parking_nodes[start_lat, start_lon], parking_nodes[finish_lat, finish_lon])
            for start_lat, start_lon, finish_lat, finish_lon in trips
        ],
    )


def _plot_days(ax: Axes, connection: DuckDBPyConnection, weather: Path) -> None:
    _style_axes(ax, "Trips by day", "", "Trips")
    days = connection.sql(f"""
        select started_at::date as day, isodow(day) > 5 as is_weekend, day in (
            select date::date from read_json('{weather}') where condition = 'rain'
        ) as is_rainy, count(*) as trips
        from trips
        group by day
        order by day
    """).fetchall()
    for is_weekend, color, label in [(False, WORKDAY_COLOR, "Workday"), (True, WEEKEND_COLOR, "Weekend")]:
        selected = [(date2num(day), trips) for day, weekend, _, trips in days if weekend == is_weekend]
        ax.bar([day for day, _ in selected], [trips for _, trips in selected], width=0.8, color=color, label=label)
    rainy_days = [(date2num(day), trips) for day, _, is_rainy, trips in days if is_rainy]
    ax.scatter(
        [day for day, _ in rainy_days],
        [trips + 20 for _, trips in rainy_days],
        marker="v",
        s=40,
        color=SECONDARY_COLOR,
        label="Rain",
    )
    ax.xaxis.set_major_locator(MonthLocator())
    ax.xaxis.set_major_formatter(DateFormatter("%-d %b %Y"))
    ax.set_xlim(date2num(days[0][0]) - 0.5, date2num(days[-1][0]) + 0.5)
    ax.margins(y=0.12)
    ax.legend(ncols=3, loc="upper right", bbox_to_anchor=(1, 1.13), frameon=False, labelcolor=TEXT_COLOR)


def _plot_hours(ax: Axes, connection: DuckDBPyConnection) -> None:
    _style_axes(ax, "Average trips by hour", "Hour of the day", "Trips per day")
    for condition, color, label in [("<= 5", WORKDAY_COLOR, "Workday"), ("> 5", WEEKEND_COLOR, "Weekend")]:
        trips_by_hour: dict[int, float] = dict(
            connection.sql(f"""
            with selected as (select started_at from trips where isodow(started_at) {condition})
            select hour(started_at), count(*) / (select count(distinct started_at::date) from selected)
            from selected
            group by 1
        """).fetchall()
        )
        # There may be no trips at some hours of the night
        ax.plot(range(24), [trips_by_hour.get(hour, 0) for hour in range(24)], color=color, linewidth=2, label=label)
    ax.set_xticks(range(0, 24, 4))
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, labelcolor=TEXT_COLOR)


def _plot_histogram(
    ax: Axes, connection: DuckDBPyConnection, title: str, x_label: str, y_label: str, query: str, bin_width: int
) -> None:
    _style_axes(ax, title, x_label, y_label)
    values = [value for (value,) in connection.sql(query).fetchall()]
    bins = range(int(min(values)), int(max(values)) + bin_width + 1, bin_width)
    ax.hist(values, bins=bins, rwidth=0.9, color=NEUTRAL_COLOR)


def _plot_defects(ax: Axes, connection: DuckDBPyConnection) -> None:
    ax.set_axis_off()
    _set_title(ax, "Special cases")
    defects = connection.sql("""
        select 'Duplicate events', count(*) - (select count(*) from (select distinct * from events)), count(*)
        from events
        union all
        select 'Unknown sex', count(*) filter (sex is null), count(*) from users
        union all
        select 'Unknown surname', count(*) filter (last_name is null), count(*) from users
        union all
        select 'Zero-length trips', count(*) filter (started_at = finished_at), count(*) from trips
        union all
        select 'Free trips', count(*) filter (price = 0 and started_at < finished_at), count(*) from trips
    """).fetchall()
    for i, (label, count, total) in enumerate(defects):
        y = 0.88 - i * 0.18
        ax.text(0, y, label, transform=ax.transAxes, fontsize=12, color=SECONDARY_COLOR)
        ax.text(0.74, y, f"{count:,}", transform=ax.transAxes, fontsize=13, ha="right", color=TEXT_COLOR)
        ax.text(1, y, f"{count / total:.1%}", transform=ax.transAxes, fontsize=13, ha="right", color=TEXT_COLOR)


def _set_title(ax: Axes, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=14, fontweight="bold", color=TEXT_COLOR)


def _style_axes(ax: Axes, title: str, x_label: str, y_label: str) -> None:
    _set_title(ax, title)
    ax.set_xlabel(x_label, color=SECONDARY_COLOR)
    ax.set_ylabel(y_label, color=SECONDARY_COLOR)
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.set_facecolor(BACKGROUND_COLOR)
    ax.tick_params(length=0, pad=8, labelcolor=SECONDARY_COLOR)
    ax.spines[["top", "left", "right"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID_COLOR)
    ax.grid(axis="y", color=GRID_COLOR, linewidth=1)
    ax.set_axisbelow(True)
