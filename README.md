# Scooter trip data generator

For the simulator course ["dbt for data engineers and analysts"](https://inzhenerka.tech/dbt)

![Map of trips in central Paris: the brighter the street, the more trips go along it](images/trip_map.png)

## Installing dependencies

The project uses [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

## Running the scripts

The city settings (borders, time zone, season dates, tariff, number of users, mix of names) are
in `src/scooters_data_generator/city_config.py`. The current city is central Paris, arrondissements 1-11.

The dataset is created in two steps:

```bash
uv run poe dump-geo
```

```bash
uv run poe generate
```

The first command downloads the map. It is needed only once. Repeat it only to update the map:
OpenStreetMap changes over time, so the data will change too. The second command runs four steps in order.
They can also be run separately. Each step uses the results of the previous ones from the `data/interim` folder:

| Command | What it does |
|---|---|
| `prepare-zone` | prepares the riding zone |
| `plan` | plans the trips |
| `simulate` | simulates the trips |
| `prepare-datasets` | creates the final files |

Additional commands:

| Command | What it does |
|---|---|
| `plot-trips` | draws the trip map `images/trip_map.png` for this file, worth updating when the data changes |
| `plot-zone` | draws the zone with parking and the street graph in the `data/interim` folder |
| `dump-parking` | recreates `parking.csv` from OpenStreetMap, which changes the dataset |
| `test` | runs the tests |

`uv run poe` lists all commands with descriptions.

## Files

| Folder | Contents | In the repository |
|---|---|---|
| `data/input` | source files | yes |
| `data/interim` | downloaded map, results of the steps, zone map and street graph | no |
| `data/output` | final files for S3 | no |

The final files are `trips.parquet`, `users.parquet`, `events.parquet`, `payments.parquet`, `weather.json`,
`version.txt` and the `scooters.duckdb` database.

The `scooters.duckdb` database contains the `trips`, `users` and `events` tables in the `scooters_raw` schema.
It requires DuckDB 2 or newer.

The source files are `models.csv` (scooter models), `names.csv` (user names) and `parking.csv` (parking coordinates).
Repeated coordinates in `parking.csv` are not an error: they are several parking lots at one point.
`parking.csv` was created from OpenStreetMap with the `dump-parking` command, there is no need to run it again.

## Building the package

```bash
uv build
```

## Releasing a new version

A GitHub release is created automatically on push to the `main` branch.

⚠️ Do not forget to upload the data files to S3 ⚠️

## Published datasets

- [version.txt](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/version.txt) - current version of the data
- [events.parquet](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/events.parquet) - events from the scooter sharing mobile app
- [payments.parquet](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/payments.parquet) - user payments for trips
- [trips.parquet](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/trips.parquet) - user trips on scooters
- [users.parquet](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/users.parquet) - scooter sharing users
- [weather.json](s3://inzhenerka-public/scooters_data_generator/weather.json) - daily weather data

## Automated upload

- [dbt Data Bot](https://t.me/inzhenerka_dbt_bot) - Telegram bot that loads the data into a database over the internet
- [scooters_data_uploader](https://github.com/Inzhenerka/scooters_data_uploader) - application that loads the data into a local database
