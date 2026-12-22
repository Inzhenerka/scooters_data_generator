import logging
from faker import Faker
from scooters_data_generator.city_config import CITY
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.dataset_builder import DatasetBuilder

logging.basicConfig(level=logging.INFO)

fake = Faker()
Faker.seed(0)
builder = DatasetBuilder(DataManager(), fake=fake, timezone=CITY.timezone)
builder.prepare_data('sim_state.pickle', plan_file='simulation_plan.pickle', tariff=CITY.tariff)
