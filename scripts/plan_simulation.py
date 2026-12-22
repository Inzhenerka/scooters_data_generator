import logging

import pandas as pd
from faker import Faker

from scooters_data_generator.city_utils import CityZone
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.faker_providers.datetime import DatetimeProvider
from scooters_data_generator.faker_providers.parking import ParkingProvider
from scooters_data_generator.faker_providers.person import PersonProvider
from scooters_data_generator.faker_providers.scooter import ScooterProvider
from scooters_data_generator.faker_providers.weather import WeatherProvider
from scooters_data_generator.planner import Planner, SimulationPlan
from scooters_data_generator.settings import SETTINGS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

dm = DataManager()
models: pd.DataFrame = dm.load_csv("models.csv")
city_zone: CityZone = dm.load_pickle("city_zone.pickle")

fake = Faker()

parking_provider = ParkingProvider(generator=fake, zone_parking=city_zone.parking)
scooter_provider = ScooterProvider(generator=fake, popularity=models.set_index("hardware_id")["popularity"].to_dict())
fake.add_provider(PersonProvider(generator=fake, names=dm.load_csv("names.csv"), config=SETTINGS.persons))
fake.add_provider(WeatherProvider)
fake.add_provider(DatetimeProvider)
fake.add_provider(parking_provider)
fake.add_provider(scooter_provider)

planner = Planner(fake=fake, config=SETTINGS.rides)

simulation_plan: SimulationPlan = planner.plan_simulation(
    start_date=SETTINGS.season_start,
    end_date=SETTINGS.season_end,
    persons_count=SETTINGS.persons.count,
    holidays=SETTINGS.holidays,
    festive_nights=SETTINGS.festive_nights,
    parking_capacity=SETTINGS.parking_capacity,
    scooters_count=SETTINGS.scooters_count,
)

logger.info(
    "Planned %d rides of %d persons, %d parking with %d scooters",
    len(simulation_plan.rides),
    len(simulation_plan.persons),
    len(simulation_plan.parking),
    sum(len(p.scooters) for p in simulation_plan.parking),
)

dm.dump_pickle(simulation_plan, "simulation_plan.pickle")
