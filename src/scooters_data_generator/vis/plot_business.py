from pathlib import Path

import geopandas as gpd
from duckdb import DuckDBPyConnection
from geopandas import GeoDataFrame
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap

from scooters_data_generator.vis.report_base import (
    BACKGROUND_COLOR,
    BLUE,
    DAY_TYPES,
    GOLD,
    TEXT_COLOR,
    add_legend,
    create_figure,
    plot_horizontal_bars,
    plot_totals,
    style_axes,
    style_map,
)

DISTRICTS_COLORMAP = LinearSegmentedColormap.from_list("districts", ["#16233d", BLUE, "#a9c1f5"])
COST_COLORS = {"Scooters": "#8796ab", "Staff": "#677790", "Office and IT": "#4c5c78"}

MONTHLY_FINANCE_QUERY = """
    with monthly as (
        select date_trunc('month', started_at)::date as month, sum(price) / 100 as revenue, sum(distance) / 1000 as km
        from trips
        group by 1
    )
    select month, revenue,
        km * (scooter_cost / scooter_lifetime_km + maintenance_per_km + electricity_per_km) as scooters,
        staff_cost as staff, office_cost + it_cost as office
    from monthly join costs using (month)
    order by month
"""


def plot_business(connection: DuckDBPyConnection, districts: GeoDataFrame, title: str, file: Path) -> None:
    """Money of the company: revenue, costs, scooters and other cities"""
    fig = create_figure(title, height=17)
    grid = fig.add_gridspec(4, 6, height_ratios=[0.35, 1.5, 1, 0.5])
    _plot_business_totals(fig.add_subplot(grid[0, :]), connection)
    _plot_districts(fig.add_subplot(grid[1, :4]), connection, districts)
    _plot_finance(fig.add_subplot(grid[1, 4:]), connection)
    _plot_weather(fig.add_subplot(grid[2, :2]), connection)
    _plot_scooters(fig.add_subplot(grid[2, 2:4]), fig.add_subplot(grid[2, 4:]), connection)
    _plot_cities(fig.add_subplot(grid[3, :3]), fig.add_subplot(grid[3, 3:]), connection)
    fig.savefig(file, dpi=100)


def _plot_business_totals(ax: Axes, connection: DuckDBPyConnection) -> None:
    [(revenue, costs)] = connection.sql(f"""
        select sum(revenue), sum(scooters + staff + office) from ({MONTHLY_FINANCE_QUERY})
    """).fetchall()
    [(trips, scooters)] = connection.sql("""
        select count(*), (select sum(scooters) from scooters) from trips
    """).fetchall()
    plot_totals(
        ax,
        [
            ("Revenue", f"€{revenue:,.0f}"),
            ("Costs", f"€{costs:,.0f}"),
            ("Profit", f"€{revenue - costs:,.0f}"),
            ("Profit margin", f"{(revenue - costs) / revenue:.1%}"),
            ("Revenue per trip", f"€{revenue / trips:.2f}"),
            ("Scooters", f"{scooters:,}"),
        ],
    )


def _plot_districts(ax: Axes, connection: DuckDBPyConnection, districts: GeoDataFrame) -> None:
    starts = connection.sql("""
        select start_lat, start_lon, sum(price) / 100 as revenue from trips group by all
    """).df()
    points = gpd.GeoDataFrame(
        starts[["revenue"]], geometry=gpd.points_from_xy(starts["start_lon"], starts["start_lat"]), crs="epsg:4326"
    )
    revenue = points.sjoin(districts, predicate="within").groupby("number")["revenue"].sum()
    projected = districts.to_crs(districts.estimate_utm_crs())
    values = projected["number"].map(revenue).fillna(0)
    projected.plot(ax=ax, column=values, cmap=DISTRICTS_COLORMAP, edgecolor=BACKGROUND_COLOR, linewidth=2)
    middle = (values.min() + values.max()) / 2
    for name, value, point in zip(projected["name"], values, projected.representative_point()):
        color = BACKGROUND_COLOR if value > middle else TEXT_COLOR
        ax.annotate(f"{value / 1000:.1f}", (point.x, point.y), ha="center", fontsize=13, fontweight="bold", color=color)
        ax.annotate(
            name.removesuffix(" Arrondissement"),
            (point.x, point.y),
            xytext=(0, -12),
            textcoords="offset points",
            ha="center",
            fontsize=9,
            color=color,
        )
    # The library adds its own labels to the axes, so the style is set after it
    style_map(ax, "Revenue by district of the trip start, € thousand")


def _plot_finance(ax: Axes, connection: DuckDBPyConnection) -> None:
    style_axes(ax, "Revenue split into costs and profit", "", "€")
    months, revenue, *costs = zip(*connection.sql(MONTHLY_FINANCE_QUERY).fetchall())
    x = range(len(months))
    profit = [total - sum(parts) for total, *parts in zip(revenue, *costs)]
    bottom = [0.0] * len(months)
    parts = [*zip(COST_COLORS, costs, COST_COLORS.values()), ("Profit", profit, GOLD)]
    for label, values, color in parts:
        ax.bar(x, values, bottom=bottom, width=0.55, color=color, edgecolor=BACKGROUND_COLOR, label=label)
        bottom = [start + value for start, value in zip(bottom, values)]
    for i, total, value in zip(x, revenue, profit):
        ax.annotate(
            f"Profit €{value:,.0f}",
            (i, total),
            xytext=(0, 6),
            textcoords="offset points",
            ha="center",
            fontsize=11,
            color=TEXT_COLOR,
        )
    ax.set_xticks(x, [f"{month:%B}" for month in months])
    ax.margins(y=0.15)
    add_legend(ax, loc="upper left", ncols=2)


def _plot_weather(ax: Axes, connection: DuckDBPyConnection) -> None:
    style_axes(ax, "Average daily revenue by weather", "", "€")
    conditions = ["sun", "clouds", "rain"]
    for shift, (is_weekend, color, label) in zip((-0.2, 0.2), DAY_TYPES):
        revenue: dict[str, float] = dict(
            connection.sql(f"""
                select condition, sum(price) / 100 / count(distinct date)
                from trip_details join weather using (date)
                where is_weekend = {is_weekend}
                group by 1
            """).fetchall()
        )
        ax.bar(
            [i + shift for i in range(len(conditions))],
            [revenue.get(c, 0) for c in conditions],
            width=0.36,
            color=color,
            label=label,
        )
    ax.set_xticks(range(len(conditions)), [c.capitalize() for c in conditions])
    ax.margins(y=0.2)
    add_legend(ax, loc="upper right", ncols=2)


def _plot_scooters(fleet_ax: Axes, trips_ax: Axes, connection: DuckDBPyConnection) -> None:
    companies = connection.sql("""
        with trip_counts as (select scooter_hw_id as hardware_id, count(*) as trips from trips group by 1)
        select company, sum(scooters)::int as fleet, coalesce(sum(trips), 0) / fleet as trips_per_scooter
        from scooters left join trip_counts using (hardware_id)
        group by company
        having fleet > 0
        order by trips_per_scooter desc
    """).fetchall()
    leader: str = companies[0][0]
    plot_horizontal_bars(
        fleet_ax, "Scooters by manufacturer", [(company, fleet) for company, fleet, _ in companies], highlight=leader
    )
    plot_horizontal_bars(
        trips_ax, "Trips per scooter", [(company, trips) for company, _, trips in companies], highlight=leader
    )


def _plot_cities(rides_ax: Axes, revenue_ax: Axes, connection: DuckDBPyConnection) -> None:
    cities = connection.sql("""
        select city, sum(rides), sum(revenue) / sum(rides) from city_monthly_stats group by city order by 2 desc
    """).fetchall()
    plot_horizontal_bars(rides_ax, "Trips by city", [(name, rides) for name, rides, _ in cities])
    plot_horizontal_bars(
        revenue_ax,
        "Revenue per trip by city",
        [(name, revenue) for name, _, revenue in cities],
        value_format="€{:.2f}",
        color=GOLD,
    )
