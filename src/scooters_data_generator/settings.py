import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    PyprojectTomlConfigSettingsSource,
    SettingsConfigDict,
)

PYPROJECT_FILE = Path(__file__).resolve().parents[2] / "pyproject.toml"


class Tariff(BaseModel):
    day: float
    night: float
    day_start_hour: int
    night_start_hour: int


class Hotspot(BaseModel):
    lat: float
    lon: float
    parking_count: int


class PersonsConfig(BaseModel):
    count: int
    phone_mask: str
    teenager_chance: int
    joker_chance: int
    commuter_chance: int
    newcomer_chance: int
    occasional_trip_chance: int
    name_origins: dict[str, int]
    special: dict[int, tuple[Literal["F", "M"], str, str]]


class RidesConfig(BaseModel):
    weekday_end_hour: int
    weekend_end_hour: int
    weekend_work_chance: int
    work_trip_std_s: int
    rain_skip_chance: int
    speed_std: int


class Settings(BaseSettings):
    """Generator settings, all the values are described in pyproject.toml"""

    model_config = SettingsConfigDict(pyproject_toml_table_header=("tool", "scooters_data_generator"))

    city: str
    regions: list[str | dict[str, str]]
    timezone: str
    season_start: datetime.date
    season_end: datetime.date
    holidays: set[datetime.date]
    festive_nights: set[datetime.date]
    parking_count: int
    parking_capacity: int
    neighbor_distance_m: int
    scooters_count: int
    hotspots: dict[str, Hotspot]
    tariff: Tariff
    persons: PersonsConfig
    rides: RidesConfig

    @classmethod
    def settings_customise_sources(
        cls, settings_cls: type[BaseSettings], *args: PydanticBaseSettingsSource, **kwargs: PydanticBaseSettingsSource
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Environment variables are ignored, so that the dataset depends only on the repository
        return (PyprojectTomlConfigSettingsSource(settings_cls, PYPROJECT_FILE),)


SETTINGS = Settings()  # type: ignore[call-arg]  # the values come from pyproject.toml
