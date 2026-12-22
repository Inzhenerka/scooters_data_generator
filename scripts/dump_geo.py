from geopandas import GeoDataFrame
from networkx import MultiDiGraph

from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.geo_utils import get_districts, get_region_graph
from scooters_data_generator.settings import SETTINGS

dm = DataManager()

region_graph: MultiDiGraph = get_region_graph(SETTINGS.regions)
dm.dump_pickle(region_graph, "city_graph.pickle")

districts: GeoDataFrame = get_districts(SETTINGS.regions, city=SETTINGS.city)
dm.dump_pickle(districts, "districts.pickle")
dm.dump_pickle(districts.union_all(), "city_polygon.pickle")
