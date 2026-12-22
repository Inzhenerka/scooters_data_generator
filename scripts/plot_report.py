import logging
from pathlib import Path

from scooters_data_generator.city_utils import CityZone
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.settings import SETTINGS
from scooters_data_generator.vis.plot_report import plot_report

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

IMAGE_FILE = Path(__file__).parents[1] / "images" / "report.png"

dm = DataManager()
city_zone: CityZone = dm.load_pickle("city_zone.pickle")
plot_report(
    database=dm.output_dir / "scooters.duckdb",
    weather=dm.output_dir / "weather.json",
    city_zone=city_zone,
    timezone=SETTINGS.timezone,
    title=f"Scooter trips in {SETTINGS.city}, {SETTINGS.season_start:%-d %B} - {SETTINGS.season_end:%-d %B %Y}",
    file=IMAGE_FILE,
)
logger.info("Report saved to %s", IMAGE_FILE)
