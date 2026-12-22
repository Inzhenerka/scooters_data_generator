from pathlib import Path

from duckdb import DuckDBPyConnection
from matplotlib.axes import Axes

from scooters_data_generator.vis.report_base import (
    BLUE,
    GOLD,
    RED,
    TEXT_COLOR,
    create_figure,
    plot_horizontal_bars,
    plot_totals,
    style_axes,
)

SEARCHES_QUERY = """
    select date_trunc('week', timestamp)::date as week, count(*) filter (type = 'start_search') as searches,
        count(*) filter (type = 'cancel_search') as cancellations
    from (select distinct * from events) join event_types using (type_id)
    group by week
    order by week
"""


def plot_users(connection: DuckDBPyConnection, title: str, file: Path) -> None:
    """Behavior of the users: trips are blue, cancellations are red and money is gold"""
    fig = create_figure(title, height=16)
    grid = fig.add_gridspec(4, 3, height_ratios=[0.35, 1, 1, 0.9])
    _plot_user_totals(fig.add_subplot(grid[0, :]), connection)
    _plot_funnel(fig.add_subplot(grid[1, 0]), connection)
    _plot_weeks(
        fig.add_subplot(grid[1, 1]),
        connection,
        "Cancelled searches by week",
        "Share of searches",
        f"select week, cancellations / searches from ({SEARCHES_QUERY})",
        color=RED,
        y_format="{x:.0%}",
    )
    _plot_weeks(
        fig.add_subplot(grid[1, 2]),
        connection,
        "Promo code trips by week",
        "Share of trips",
        """
            select date_trunc('week', started_at)::date as week,
                count(*) filter (is_free) / count(*)
            from trip_details group by week order by week
        """,
        color=GOLD,
        y_format="{x:.0%}",
    )
    _plot_weeks(
        fig.add_subplot(grid[2, 0]),
        connection,
        "New riders by week of the first trip",
        "Riders",
        """
            select date_trunc('week', first_trip)::date as week, count(*)
            from (select min(started_at) as first_trip from trips group by user_id)
            group by week order by week
        """,
        color=BLUE,
    )
    _plot_ages(fig.add_subplot(grid[2, 1:]), connection)
    _plot_age_groups([fig.add_subplot(grid[3, i]) for i in range(3)], connection)
    fig.savefig(file, dpi=100)


def _plot_user_totals(ax: Axes, connection: DuckDBPyConnection) -> None:
    [(users, riders, median_trips)] = connection.sql("""
        select (select count(*) from users), count(*), median(trips)
        from (select count(*) as trips from trips group by user_id)
    """).fetchall()
    [(searches, cancellations)] = connection.sql(f"""
        select sum(searches), sum(cancellations) from ({SEARCHES_QUERY})
    """).fetchall()
    plot_totals(
        ax,
        [
            ("Users", f"{users:,}"),
            ("Riders", f"{riders:,}"),
            ("Users without trips", f"{users - riders:,}"),
            ("Median trips per rider", f"{median_trips:.0f}"),
            ("Searches", f"{searches:,}"),
            ("Cancelled searches", f"{cancellations / searches:.1%}"),
        ],
    )


def _plot_funnel(ax: Axes, connection: DuckDBPyConnection) -> None:
    [(searches,)] = connection.sql(f"select sum(searches) from ({SEARCHES_QUERY})").fetchall()
    [(trips, paid_trips)] = connection.sql("select count(*), count(*) filter (price > 0) from trips").fetchall()
    plot_horizontal_bars(
        ax,
        "From a search to a paid trip",
        [("Searches", searches), ("Trips", trips), ("Paid trips", paid_trips)],
        highlight="Paid trips",
    )


def _plot_weeks(
    ax: Axes,
    connection: DuckDBPyConnection,
    title: str,
    y_label: str,
    query: str,
    color: str,
    y_format: str = "{x:,.0f}",
) -> None:
    style_axes(ax, title, "First day of the week", y_label, y_format)
    weeks, values = zip(*connection.sql(query).fetchall())
    x = range(len(weeks))
    ax.bar(x, values, width=0.85, color=color)
    ax.set_xticks(x[::4], [f"{week:%-d %b}" for week in weeks[::4]])


def _plot_ages(ax: Axes, connection: DuckDBPyConnection) -> None:
    style_axes(ax, "Average daily trips by age of the user", "Age in the season, years", "Trips per day")
    rows = connection.sql("""
        select age, count(*) / (select count(distinct date) from trip_details)
        from trip_details
        group by age
        order by age
    """).fetchall()
    ages, trips = zip(*rows)
    colors = [GOLD if age == min(ages) else BLUE for age in ages]
    ax.bar(ages, trips, width=0.8, color=colors)
    ax.annotate(
        "Teenagers claim to be 18",
        (ages[0], trips[0]),
        xytext=(12, -6),
        textcoords="offset points",
        fontsize=12,
        color=TEXT_COLOR,
    )


def _plot_age_groups(axes: list[Axes], connection: DuckDBPyConnection) -> None:
    groups = connection.sql("""
        select concat(age_start, '-', age_end), count(user_id), coalesce(sum(price), 0) / 100,
            coalesce(sum(price) / 100 / count(distinct user_id), 0)
        from age_groups left join trip_details on age between age_start and age_end
        group by all
        order by any_value(age_start)
    """).fetchall()
    for i, (ax, title, value_format, color) in enumerate(
        zip(
            axes,
            ("Trips by age group", "Revenue by age group", "Revenue per rider by age group"),
            ("{:,.0f}", "€{:,.0f}", "€{:,.0f}"),
            (BLUE, GOLD, GOLD),
        ),
        start=1,
    ):
        plot_horizontal_bars(ax, title, [(group[0], group[i]) for group in groups], value_format, color)
