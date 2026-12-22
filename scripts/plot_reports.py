import logging
from pathlib import Path

from scooters_data_generator.city_utils import CityZone
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.settings import SETTINGS
from scooters_data_generator.vis.plot_business import plot_business
from scooters_data_generator.vis.plot_overview import plot_overview
from scooters_data_generator.vis.plot_users import plot_users
from scooters_data_generator.vis.report_base import connect_dataset

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

IMAGES_DIR = Path(__file__).parents[1] / "images"

dm = DataManager()
city_zone: CityZone = dm.load_pickle("city_zone.pickle")
period = f"{SETTINGS.city}, {SETTINGS.season_start:%-d %B} - {SETTINGS.season_end:%-d %B %Y}"
with connect_dataset(dm.output_dir, timezone=SETTINGS.timezone) as connection:
    plot_overview(connection, city_zone, title=f"Scooter trips in {period}", file=IMAGES_DIR / "report_overview.png")
    plot_business(
        connection,
        districts=dm.load_geojson("districts.geojson"),
        title=f"Scooter business in {period}",
        file=IMAGES_DIR / "report_business.png",
    )
    plot_users(connection, title=f"Scooter users in {period}", file=IMAGES_DIR / "report_users.png")
logger.info("Reports saved to %s", IMAGES_DIR)
