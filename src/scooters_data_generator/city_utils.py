from logging import getLogger
from pydantic import BaseModel, ConfigDict
import networkx as nx
from networkx import MultiDiGraph
import osmnx as ox
from shapely.geometry import Polygon
from scipy.sparse import csr_array
from scipy.sparse.csgraph import dijkstra
import geopandas as gpd

logger = getLogger(__name__)


class ZoneParking(BaseModel):
    id: int
    coordinates: tuple[float, float]
    graph_node: int
    closest_parking_id: list[int]


class CityZone(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    polygon: Polygon
    graph: MultiDiGraph
    parking: list[ZoneParking]


def get_node_distances(graph: MultiDiGraph, nodes: set[int]) -> dict[tuple[int, int], float]:
    """Shortest path lengths in meters between all pairs of the given nodes"""
    index: dict[int, int] = {node: i for i, node in enumerate(graph)}
    # csr_array sums duplicates, so parallel edges are reduced to the shortest one
    rows, cols, lengths = zip(*(
        (index[u], index[v], min(edge['length'] for edge in edges.values()))
        for u, neighbors in graph.adjacency()
        for v, edges in neighbors.items()
    ))
    matrix = csr_array((lengths, (rows, cols)), shape=(len(graph), len(graph)))
    node_list: list[int] = list(nodes)
    node_indices: list[int] = [index[node] for node in node_list]
    distances = dijkstra(matrix, indices=node_indices)[:, node_indices].tolist()
    return {
        (u, v): distance
        for u, row in zip(node_list, distances)
        for v, distance in zip(node_list, row)
    }


def prepare_city_zone(
        zone_polygon: Polygon,
        zone_graph: MultiDiGraph,
        parking: list[tuple[float, float]]
) -> CityZone:
    logger.info('Keeping the largest connected part of the graph')
    largest_component: set[int] = max(nx.weakly_connected_components(zone_graph), key=len)
    zone_graph.remove_nodes_from(set(zone_graph) - largest_component)

    logger.info('Finding parking in the zone')
    latitudes, longitudes = zip(*parking)
    points = gpd.GeoSeries.from_xy(longitudes, latitudes, crs='epsg:4326')
    points = points[points.within(zone_polygon)]

    logger.info('Finding closest graph node for every parking')
    projected_points = points.to_crs(zone_graph.graph['crs'])
    nodes: list[int] = ox.nearest_nodes(zone_graph, projected_points.x, projected_points.y).tolist()
    zone_parking: list[ZoneParking] = [
        ZoneParking(id=parking_id, coordinates=(point.y, point.x), graph_node=node, closest_parking_id=[])
        for parking_id, (point, node) in enumerate(zip(points, nodes), start=1)
    ]

    logger.info('Finding closest parking for every parking')
    node_parking: dict[int, list[int]] = {}
    for p in zone_parking:
        node_parking.setdefault(p.graph_node, []).append(p.id)
    for p in zone_parking:
        closest_parking_id: list[int] = [parking_id for parking_id in node_parking[p.graph_node] if parking_id != p.id]
        for node in set(zone_graph.successors(p.graph_node)) | set(zone_graph.predecessors(p.graph_node)):
            if len(closest_parking_id) >= 3:
                break
            closest_parking_id.extend(node_parking.get(node, []))
        p.closest_parking_id = list(set(closest_parking_id))

    return CityZone(
        polygon=zone_polygon,
        graph=zone_graph,
        parking=zone_parking
    )
