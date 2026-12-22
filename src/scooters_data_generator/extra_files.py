"""Small additional files, consistent with the main dataset"""

from collections.abc import Iterable

import pandas as pd

from scooters_data_generator.dataset_builder import EventType
from scooters_data_generator.faker_providers.scooter import Scooter

# Source files that are published without changes
PUBLISHED_INPUT_FILES = ["age_groups.csv", "costs.csv", "districts.geojson", "maintenance_policies.csv"]

# Small enough to lead to other conclusions than all trips
TRIPS_SAMPLE_SIZE = 50
TRIPS_SAMPLE_COLUMNS = ["id", "user_id", "scooter_hw_id", "started_at", "finished_at", "distance", "price"]


def prepare_metadata(metadata: pd.DataFrame, version: str) -> pd.DataFrame:
    """Metadata of the dataset with its version in the first row"""
    return pd.concat([pd.DataFrame({"key": ["version"], "value": [version]}), metadata], ignore_index=True)


def prepare_scooters(models: pd.DataFrame, scooters: Iterable[Scooter]) -> pd.DataFrame:
    """Scooter models with the number of scooters in the city"""
    counts = pd.Series([s.hardware_id for s in scooters]).value_counts()
    return models.drop(columns="popularity").assign(scooters=models["hardware_id"].map(counts).fillna(0).astype(int))


def prepare_trips_sample(trips: pd.DataFrame) -> pd.DataFrame:
    return trips[TRIPS_SAMPLE_COLUMNS].head(TRIPS_SAMPLE_SIZE)


def prepare_event_types() -> pd.DataFrame:
    return pd.DataFrame([(t.value, t.name.lower()) for t in EventType], columns=["type_id", "type"])


def prepare_city_stats(trips: pd.DataFrame, city: str, other_cities: pd.DataFrame) -> pd.DataFrame:
    """Monthly statistics: real for the generated city and invented for the other ones"""
    stats = (
        trips.groupby(trips["started_at"].dt.strftime("%Y-%m").rename("month"))
        .agg(rides=("id", "count"), revenue=("price", "sum"), active_users=("user_id", "nunique"))
        .reset_index()
    )
    stats["revenue"] = (stats["revenue"] / 100).round().astype(int)
    stats.insert(0, "city", city)
    return pd.concat([stats, other_cities]).sort_values("month", kind="stable")
