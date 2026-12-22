# Scooter trip data generator

For the simulator course ["dbt for data engineers and analysts"](https://inzhenerka.tech/dbt)

![Dataset overview: trip map of central Paris, trips by day and hour, users, prices and special cases](images/report_overview.png)

There are two more reports below: about the [business](#business) and the [users](#users).

## Installing dependencies

The project uses [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

## Running the scripts

The settings of the city, tariff, users and their trips are described in `pyproject.toml`, in the
`[tool.scooters_data_generator]` tables. Changing them changes the dataset. The current city is central Paris,
arrondissements 1-11.

The dataset is created in two steps:

```bash
uv run poe dump-geo
```

```bash
uv run poe generate
```

The first command downloads the map. It is needed only once. Repeat it only to update the map:
OpenStreetMap changes over time, so the data will change too. The second command runs seven steps in order.
They can also be run separately. Each step uses the results of the previous ones from the `data/interim` and
`data/output` folders:

| Command | What it does |
|---|---|
| `prepare-zone` | prepares the riding zone |
| `plan` | plans the trips |
| `simulate` | simulates the trips |
| `prepare-datasets` | creates the final files |
| `prepare-course` | creates small files for separate lessons |
| `check` | checks the final files against the [data requirements](docs/data_requirements.md) |
| `report` | draws the three reports shown on this page in the `images` folder |

Additional commands:

| Command | What it does |
|---|---|
| `plot-zone` | draws the zone with parking and the street graph in the `data/interim` folder |
| `dump-parking` | recreates `parking.csv` from OpenStreetMap, which changes the dataset |
| `test` | runs all tests, including `check` if the dataset is generated |
| `prep` | prepares the code for a commit: fixes the formatting with ruff, checks types with ty and runs all tests |

`uv run poe` lists all commands with descriptions.

## Files

| Folder | Contents | In the repository |
|---|---|---|
| `data/input` | source files | yes |
| `data/interim` | downloaded map, results of the steps, zone map and street graph | no |
| `data/output` | final files for publishing | no |

The final files are `trips.parquet`, `users.parquet`, `events.parquet`, `payments.parquet`, `weather.json`,
`version.txt` and the `scooters.duckdb` database. There are also small files for separate lessons:

| File | Contents |
|---|---|
| `scooters.csv` | scooter models and the number of scooters of each model |
| `trips_sample.csv` | the first 50 trips |
| `costs.csv` | monthly costs of the company in euros |
| `districts.geojson` | borders of the city districts, © OpenStreetMap contributors |
| `city_monthly_stats.csv` | monthly statistics by city: Paris from the dataset, Vienna and Bielefeld from `other_cities.csv` |
| `event_types.csv` | names of the event types |
| `age_groups.csv` | example of age groups |
| `maintenance_policies.csv` | types of scooter maintenance |

The `scooters.duckdb` database contains the `trips`, `users` and `events` tables in the `scooters_raw` schema.
It requires DuckDB 2 or newer.

The source files are `models.csv` (scooter models and their popularity from 1 to 5), `names.csv` (user names),
`parking.csv` (parking coordinates) and `other_cities.csv` (invented statistics of the other cities).
The files from the `course` folder are published as is.
Repeated coordinates in `parking.csv` are not an error: they are several parking lots at one point.
`parking.csv` was created from OpenStreetMap with the `dump-parking` command, there is no need to run it again.

## More about the data

These reports show the patterns that can be found in the dataset, so they contain answers to some tasks of the course.

### Business

![Business report: revenue by district, costs and profit by month, weather, scooters and cities](images/report_business.png)

### Users

![User report: searches and cancellations, promo codes, new riders and age groups](images/report_users.png)

## Building the package

```bash
uv build
```

## Releasing a new version

A GitHub release is created automatically on push to the `main` branch if the code, `pyproject.toml` or the workflow
has changed. The data files are uploaded to S3 manually.

## Published datasets

<!-- Replace https://example.com/TODO with the address of the published files -->

- [scooters.duckdb](https://example.com/TODO/scooters.duckdb) - database with trips, users and events
- [trips.parquet](https://example.com/TODO/trips.parquet) - user trips on scooters
- [users.parquet](https://example.com/TODO/users.parquet) - scooter sharing users
- [events.parquet](https://example.com/TODO/events.parquet) - events from the scooter sharing mobile app
- [payments.parquet](https://example.com/TODO/payments.parquet) - user payments for trips
- [weather.json](https://example.com/TODO/weather.json) - daily weather data
- [version.txt](https://example.com/TODO/version.txt) - current version of the data

## Automated upload

- [dbt Data Bot](https://t.me/inzhenerka_dbt_bot) - Telegram bot that loads the data into a database over the internet
- [scooters_data_uploader](https://github.com/Inzhenerka/scooters_data_uploader) - application that loads the data into a local database
