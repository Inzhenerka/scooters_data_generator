from pathlib import Path

from duckdb import DuckDBPyConnection
from matplotlib.axes import Axes
from matplotlib.dates import DateFormatter, MonthLocator, date2num

from scooters_data_generator.city_utils import CityZone
from scooters_data_generator.vis.plot_trips import plot_trips
from scooters_data_generator.vis.report_base import (
    BLUE,
    DAY_TYPES,
    GOLD,
    SECONDARY_COLOR,
    TEXT_COLOR,
    add_legend,
    create_figure,
    plot_totals,
    set_title,
    style_axes,
)


def plot_overview(connection: DuckDBPyConnection, city_zone: CityZone, title: str, file: Path) -> None:
    """One-page overview of the generated dataset"""
    fig = create_figure(title, height=18)
    grid = fig.add_gridspec(5, 12, height_ratios=[0.35, 0.9, 0.9, 1, 1])
    _plot_overview_totals(fig.add_subplot(grid[0, :]), connection)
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
        color=BLUE,
    )
    _plot_days(fig.add_subplot(grid[3, :]), connection)
    _plot_histogram(
        fig.add_subplot(grid[4, :3]),
        connection,
        "Users by age",
        "Age in the season, years",
        "Users",
        "select age from user_details",
        bin_width=1,
        color=BLUE,
    )
    _plot_histogram(
        fig.add_subplot(grid[4, 3:6]),
        connection,
        "Trips by duration",
        "Minutes",
        "Trips",
        "select epoch(finished_at - started_at) / 60 from trips",
        bin_width=5,
        color=BLUE,
    )
    _plot_histogram(
        fig.add_subplot(grid[4, 6:9]),
        connection,
        "Paid trips by price",
        "Price, €",
        "Trips",
        "select price / 100 from trips where price > 0",
        bin_width=1,
        color=GOLD,
    )
    _plot_defects(fig.add_subplot(grid[4, 9:]), connection)
    fig.savefig(file, dpi=100)


def _plot_overview_totals(ax: Axes, connection: DuckDBPyConnection) -> None:
    [(trips, days, revenue, users, events, database_size)] = connection.sql("""
        select count(*), count(distinct started_at::date), sum(price) / 100,
            (select count(*) from users), (select count(*) from events),
            (select block_size * total_blocks from pragma_database_size() where database_name = 'dataset')
        from trips
    """).fetchall()
    plot_totals(
        ax,
        [
            ("Trips", f"{trips:,}"),
            ("Days with trips", f"{days:,}"),
            ("Revenue", f"€{revenue:,.0f}"),
            ("Users", f"{users:,}"),
            ("Events", f"{events:,}"),
            ("Database size", f"{database_size / 1e6:.1f} MB"),
        ],
    )


def _plot_map(ax: Axes, connection: DuckDBPyConnection, city_zone: CityZone) -> None:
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


def _plot_days(ax: Axes, connection: DuckDBPyConnection) -> None:
    style_axes(ax, "Trips by day", "", "Trips")
    days = connection.sql("""
        select date, is_weekend, condition = 'rain' as is_rainy, count(*)
        from trip_details join weather using (date)
        group by all
        order by date
    """).fetchall()
    for is_weekend, color, label in DAY_TYPES:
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
    add_legend(ax, ncols=3, loc="upper right", bbox_to_anchor=(1, 1.13))


def _plot_hours(ax: Axes, connection: DuckDBPyConnection) -> None:
    style_axes(ax, "Average trips by hour", "Hour of the day", "Trips per day")
    for is_weekend, color, label in DAY_TYPES:
        trips_by_hour: dict[int, float] = dict(
            connection.sql(f"""
            with selected as (select started_at, date from trip_details where is_weekend = {is_weekend})
            select hour(started_at), count(*) / (select count(distinct date) from selected)
            from selected
            group by 1
        """).fetchall()
        )
        # There may be no trips at some hours of the night
        ax.plot(range(24), [trips_by_hour.get(hour, 0) for hour in range(24)], color=color, linewidth=2, label=label)
    ax.set_xticks(range(0, 24, 4))
    ax.set_ylim(bottom=0)
    add_legend(ax)


def _plot_histogram(
    ax: Axes,
    connection: DuckDBPyConnection,
    title: str,
    x_label: str,
    y_label: str,
    query: str,
    bin_width: int,
    color: str,
) -> None:
    style_axes(ax, title, x_label, y_label)
    values = [value for (value,) in connection.sql(query).fetchall()]
    first_bin = int(min(values)) // bin_width * bin_width
    bins = range(first_bin, int(max(values)) + bin_width + 1, bin_width)
    ax.hist(values, bins=bins, rwidth=0.9, color=color)


def _plot_defects(ax: Axes, connection: DuckDBPyConnection) -> None:
    ax.set_axis_off()
    set_title(ax, "Special cases")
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
        select 'Free trips', count(*) filter (is_free), count(*) from trip_details
    """).fetchall()
    for i, (label, count, total) in enumerate(defects):
        y = 0.88 - i * 0.18
        ax.text(0, y, label, transform=ax.transAxes, fontsize=12, color=SECONDARY_COLOR)
        ax.text(0.74, y, f"{count:,}", transform=ax.transAxes, fontsize=13, ha="right", color=TEXT_COLOR)
        ax.text(1, y, f"{count / total:.1%}", transform=ax.transAxes, fontsize=13, ha="right", color=TEXT_COLOR)
