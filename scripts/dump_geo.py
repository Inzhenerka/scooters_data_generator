from scooters_data_generator.city_config import CITY
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.geo_utils import get_region_graph, get_region_polygon
from networkx import MultiDiGraph
from shapely import Polygon

dm = DataManager()

region_graph: MultiDiGraph = get_region_graph(CITY.regions)
dm.dump_pickle(region_graph, 'city_graph.pickle')

region_polygon: Polygon = get_region_polygon(CITY.regions)
dm.dump_pickle(region_polygon, 'city_polygon.pickle')
