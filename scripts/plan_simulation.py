import logging
import random
from faker import Faker
import pandas as pd
from scooters_data_generator.faker_providers.person import PersonProvider
from scooters_data_generator.faker_providers.weather import WeatherProvider
from scooters_data_generator.faker_providers.datetime import DatetimeProvider
from scooters_data_generator.faker_providers.parking import ParkingProvider
from scooters_data_generator.faker_providers.scooter import ScooterProvider
from scooters_data_generator.planner import Planner, SimulationPlan
from scooters_data_generator.city_config import CITY
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.city_utils import CityZone

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

dm = DataManager()
models: pd.DataFrame = dm.load_csv('models.csv')
city_zone: CityZone = dm.load_pickle('city_zone.pickle')

fake = Faker()
Faker.seed(0)
random.seed(0)

parking_provider = ParkingProvider(generator=fake, zone_parking=city_zone.parking)
scooter_provider = ScooterProvider(generator=fake, hardware_ids=models['hardware_id'].tolist())
fake.add_provider(PersonProvider(
    generator=fake,
    names=dm.load_csv('names.csv'),
    name_origins=CITY.name_origins,
    special_persons=CITY.special_persons,
    phone_mask=CITY.phone_mask
))
fake.add_provider(WeatherProvider)
fake.add_provider(DatetimeProvider)
fake.add_provider(parking_provider)
fake.add_provider(scooter_provider)

planner = Planner(fake=fake)

simulation_plan: SimulationPlan = planner.plan_simulation(
    start_date=CITY.season_start,
    end_date=CITY.season_end,
    persons_count=CITY.persons_count,
    max_parking_capacity=15
)

logger.info(
    'Planned %d rides of %d persons, %d parking with %d scooters',
    len(simulation_plan.rides),
    len(simulation_plan.persons),
    len(simulation_plan.parking),
    sum(len(p.scooters) for p in simulation_plan.parking)
)

dm.dump_pickle(simulation_plan, 'simulation_plan.pickle')
