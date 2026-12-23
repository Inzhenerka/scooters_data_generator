import datetime
import logging
from importlib.metadata import version
from zoneinfo import ZoneInfo

from faker import Faker

from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.dataset_builder import DatasetBuilder
from scooters_data_generator.extra_files import (
    PUBLISHED_INPUT_FILES,
    prepare_city_stats,
    prepare_event_types,
    prepare_metadata,
    prepare_scooters,
    prepare_trips_sample,
)
from scooters_data_generator.new_trips import prepare_trips_new
from scooters_data_generator.ride_simulator import SimulationState
from scooters_data_generator.settings import SETTINGS

logging.basicConfig(level=logging.INFO)

dm = DataManager()
fake = Faker()
Faker.seed(0)
builder = DatasetBuilder(dm, fake=fake, timezone=SETTINGS.timezone)
metadata = prepare_metadata(dm.load_csv("metadata.csv"), version=version("scooters_data_generator"))
dm.dump_csv(metadata, "metadata.csv")
builder.prepare_data("sim_state.pickle", plan_file="simulation_plan.pickle", tariff=SETTINGS.tariff, metadata=metadata)

state: SimulationState = dm.load_pickle("sim_state.pickle")
trips = dm.load_parquet("trips.parquet")
dm.dump_csv(prepare_scooters(dm.load_csv("models.csv"), state.scooters.values()), "scooters.csv")
dm.dump_csv(prepare_trips_sample(trips), "trips_sample.csv")
# The most noticeable trips are lost: the middle of the last festive night
lost_page_at = datetime.datetime.combine(
    max(SETTINGS.festive_nights) + datetime.timedelta(days=1), datetime.time(), tzinfo=ZoneInfo(SETTINGS.timezone)
)
dm.dump_parquet(prepare_trips_new(trips, dm.load_parquet("payments.parquet"), lost_page_at), "trips_new.parquet")
dm.dump_csv(prepare_event_types(), "event_types.csv")
dm.dump_csv(prepare_city_stats(trips, SETTINGS.city, dm.load_csv("other_cities.csv")), "city_monthly_stats.csv")
for file_name in PUBLISHED_INPUT_FILES:
    dm.copy_input_file(file_name)
