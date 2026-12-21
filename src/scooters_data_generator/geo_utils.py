import osmnx as ox
from networkx import MultiDiGraph
from geopandas import GeoDataFrame
from shapely import Polygon, transform

ox.settings.use_cache = True
ox.settings.log_console = True


def get_region_graph(region: str) -> MultiDiGraph:
    g: MultiDiGraph = ox.graph_from_place(region, network_type='walk')
    # osmnx 2 no longer keeps geographic coordinates of projected nodes
    for _, data in g.nodes(data=True):
        data['lat'], data['lon'] = data['y'], data['x']
    g = ox.project_graph(g)
    return g


def get_region_polygon(region: str) -> Polygon:
    gdf: GeoDataFrame = ox.geocode_to_gdf(region)
    polygon: Polygon = gdf.loc[0, 'geometry']
    polygon = transform(polygon, lambda coords: coords[:, ::-1])
    return polygon
