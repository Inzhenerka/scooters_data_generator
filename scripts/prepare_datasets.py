import logging
from faker import Faker
from scooters_data_generator.dataset_builder import DatasetBuilder, Tariff

logging.basicConfig(level=logging.INFO)
fake = Faker('ru_RU')
Faker.seed(0)
builder = DatasetBuilder(fake=fake)

tariff = Tariff(day=10, night=5)
builder.prepare_data('sim_state_3.pickle', plan_file='simulation_plan.pickle', tariff=tariff)
