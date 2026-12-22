from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.city_utils import CityZone
from scooters_data_generator.vis.plot_city import plot_city_zone, plot_city_graph


dm = DataManager()
city_zone: CityZone = dm.load_pickle('city_zone.pickle')
plot_city_zone(city_zone, dm.interim_dir / 'city_zone.html')
plot_city_graph(city_zone.graph, dm.interim_dir / 'city_graph.png')
