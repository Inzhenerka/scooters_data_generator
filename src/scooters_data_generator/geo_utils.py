from collections.abc import Iterable
from typing import Any

import osmnx as ox
from geopandas import GeoDataFrame
from networkx import MultiDiGraph

ox.settings.use_cache = True
ox.settings.log_console = True


def get_region_graph(regions: list[str | dict[str, str]]) -> MultiDiGraph:
    """Projected graph of walkable streets with only the attributes needed for the simulation"""
    g: MultiDiGraph = ox.project_graph(ox.graph_from_place(regions, network_type="walk"))
    _keep_attributes((data for _, data in g.nodes(data=True)), {"x", "y"})
    _keep_attributes((data for *_, data in g.edges(data=True)), {"length", "geometry"})
    return g


def _keep_attributes(items: Iterable[dict[str, Any]], names: set[str]) -> None:
    for data in items:
        for name in data.keys() - names:
            del data[name]


def get_districts(regions: list[str | dict[str, str]], city: str) -> GeoDataFrame:
    """Names and borders of the regions, numbered in the given order"""
    districts: GeoDataFrame = ox.geocode_to_gdf(regions)
    districts["number"] = range(1, len(districts) + 1)
    # Only some of the names in OpenStreetMap contain the city
    districts["name"] = districts["name"].str.removesuffix(f" of {city}")
    return districts[["number", "name", "geometry"]]
