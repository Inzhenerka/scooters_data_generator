import pickle
import shutil
from pathlib import Path
from typing import Any

import duckdb
import geopandas as gpd
import osmnx as ox
import pandas as pd
from networkx import MultiDiGraph

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class DataManager:
    input_dir: Path  # source files, stored in the repository
    interim_dir: Path  # results of the generation steps
    output_dir: Path  # final files for publishing

    def __init__(self, data_dir: Path = DATA_DIR):
        self.input_dir = data_dir / "input"
        self.interim_dir = data_dir / "interim"
        self.output_dir = data_dir / "output"
        for directory in (self.input_dir, self.interim_dir, self.output_dir):
            directory.mkdir(parents=True, exist_ok=True)

    def load_csv(self, file_name: str) -> pd.DataFrame:
        return pd.read_csv(self.input_dir / file_name)

    def dump_input_csv(self, data: pd.DataFrame, file_name: str) -> None:
        data.to_csv(self.input_dir / file_name, index=False)

    def load_graph(self, file_name: str) -> MultiDiGraph:
        return ox.load_graphml(self.input_dir / file_name)

    def dump_graph(self, graph: MultiDiGraph, file_name: str) -> None:
        ox.save_graphml(graph, self.input_dir / file_name)

    def load_geojson(self, file_name: str) -> gpd.GeoDataFrame:
        return gpd.read_file(self.input_dir / file_name)

    def dump_geojson(self, data: gpd.GeoDataFrame, file_name: str) -> None:
        (self.input_dir / file_name).write_text(data.to_json(drop_id=True))

    def dump_csv(self, data: pd.DataFrame, file_name: str) -> None:
        data.to_csv(self.output_dir / file_name, index=False)

    def load_pickle(self, file_name: str) -> Any:
        with open(self.interim_dir / file_name, "rb") as f:
            return pickle.load(f)

    def dump_pickle(self, data: Any, file_name: str) -> None:
        with open(self.interim_dir / file_name, "wb") as f:
            pickle.dump(data, f)

    def load_parquet(self, file_name: str) -> pd.DataFrame:
        return pd.read_parquet(self.output_dir / file_name)

    def dump_parquet(self, data: pd.DataFrame, file_name: str) -> None:
        data.to_parquet(self.output_dir / file_name)

    def dump_json(self, data: pd.DataFrame, file_name: str) -> None:
        data.to_json(self.output_dir / file_name, orient="records", index=False, date_format="iso", indent=2)

    def dump_text(self, data: str, file_name: str) -> None:
        (self.output_dir / file_name).write_text(data)

    def dump_duckdb(self, parquet_files: dict[str, str], schema: str, file_name: str) -> None:
        """Create a database with a table for every given parquet file"""
        file_path = self.output_dir / file_name
        file_path.unlink(missing_ok=True)
        with duckdb.connect(file_path) as connection:
            connection.execute(f"create schema {schema}")
            for table, parquet_file in parquet_files.items():
                connection.read_parquet(str(self.output_dir / parquet_file)).create(f"{schema}.{table}")

    def copy_input_file(self, file_name: str) -> None:
        shutil.copy(self.input_dir / file_name, self.output_dir)
