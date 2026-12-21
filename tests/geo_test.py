from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.city_utils import CityZone
from scooters_data_generator.vis.plot_city import plot_city_zone


dm = DataManager()
cad_zone = CityZone.model_validate(dm.load_pickle('cad_zone.pickle'))
plot_city_zone(cad_zone, 'moscow_cad.html')
