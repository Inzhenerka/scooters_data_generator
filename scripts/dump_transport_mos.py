from scooters_data_generator.transport_mos import TransportMos, SlowZone, BicycleParking
from scooters_data_generator.data_manager import DataManager

tm = TransportMos()
dm = DataManager()

slow_zones: list[SlowZone] = tm.get_slow_zones()
dm.dump_pickle(slow_zones, 'slow_zones.pickle')

bicycle_parking: list[BicycleParking] = tm.get_bicycle_parking()
dm.dump_pickle(bicycle_parking, 'bicycle_parking.pickle')
