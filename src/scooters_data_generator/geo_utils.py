import osmnx as ox
from geopandas import GeoDataFrame
from networkx import MultiDiGraph

ox.settings.use_cache = True
ox.settings.log_console = True


def get_region_graph(regions: list[str | dict[str, str]]) -> MultiDiGraph:
    g: MultiDiGraph = ox.graph_from_place(regions, network_type="walk")
    # osmnx 2 no longer keeps geographic coordinates of projected nodes
    for _, data in g.nodes(data=True):
        data["lat"], data["lon"] = data["y"], data["x"]
    g = ox.project_graph(g)
    return g


def get_districts(regions: list[str | dict[str, str]], city: str) -> GeoDataFrame:
    """Names and borders of the regions, numbered in the given order"""
    districts: GeoDataFrame = ox.geocode_to_gdf(regions)
    districts["number"] = range(1, len(districts) + 1)
    # Only some of the names in OpenStreetMap contain the city
    districts["name"] = districts["name"].str.removesuffix(f" of {city}")
    return districts[["number", "name", "geometry"]]
