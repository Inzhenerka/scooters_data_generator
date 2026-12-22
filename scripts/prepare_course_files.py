from scooters_data_generator.course_files import (
    prepare_city_stats,
    prepare_event_types,
    prepare_scooters,
    prepare_trips_sample,
)
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.ride_simulator import SimulationState
from scooters_data_generator.settings import SETTINGS

dm = DataManager()
state: SimulationState = dm.load_pickle("sim_state.pickle")
trips = dm.load_parquet("trips.parquet")

dm.dump_csv(prepare_scooters(dm.load_csv("models.csv"), state.scooters.values()), "scooters.csv")
dm.dump_csv(prepare_trips_sample(trips), "trips_sample.csv")
dm.dump_csv(prepare_event_types(), "event_types.csv")
dm.dump_csv(prepare_city_stats(trips, SETTINGS.city, dm.load_csv("other_cities.csv")), "city_monthly_stats.csv")
dm.dump_geojson(dm.load_pickle("districts.pickle"), "districts.geojson")
dm.copy_course_files()
