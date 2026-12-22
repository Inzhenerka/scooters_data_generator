# Генератор данных поездок на электросамокатах

Для курса-симулятора ["dbt для инженеров данных и аналитиков"](https://inzhenerka.tech/dbt)

![Карта поездок по центру Парижа: чем ярче улица, тем больше по ней поездок](images/trip_map.png)

## Установка зависимостей

Проект использует [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

## Запуск скриптов

Настройки города (границы, часовой пояс, тариф, число пользователей, состав имён) лежат
в `src/scooters_data_generator/city_config.py`. Сейчас это центр Парижа, округа 1-11.

Скрипты запускаются по порядку, каждый использует результаты предыдущих из папки `data`:

1. `dump_geo.py` - граф дорог и границы района из OpenStreetMap
2. `prepare_city_zone.py` - подготовка зоны катания
3. `plan_simulation.py` - план поездок
4. `run_simulation.py` - симуляция поездок
5. `prepare_datasets.py` - итоговые файлы для S3: `trips.parquet`, `users.parquet`, `events.parquet`,
   `payments.parquet`, `weather.json` и `version.txt`

```bash
uv run scripts/dump_geo.py
```

Карту поездок `images/trip_map.png` для этого файла рисует `plot_trips.py`. Её стоит обновить, если данные изменились.

В репозитории хранятся исходные `models.csv` (модели самокатов), `names.csv` (имена пользователей) и `parking.csv` (координаты парковок).
Повторы координат в `parking.csv` не ошибка: это несколько парковок в одной точке.
Файл собран из OpenStreetMap скриптом `dump_parking.py`, повторять его не нужно.

## Тесты

```bash
uv run pytest
```

## Сборка пакета

```bash
uv build
```

## Создание новой версии

Релиз GitHub создается автоматически при пуше в ветку main.

⚠️ Не забыть загрузить файлы с данными в S3 ⚠️

## Опубликованные датасеты

- [version.txt](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/version.txt) - файл с актуальной версией данных
- [events.parquet](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/events.parquet) - события из мобильного приложения кикшеринга
- [payments.parquet](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/payments.parquet) - оплаты поездок пользователями
- [trips.parquet](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/trips.parquet) - поездки пользователей на самокатах
- [users.parquet](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/users.parquet) - пользователи кикшеринга
- [scooters_raw.sql](https://inzhenerka-public.s3.eu-west-1.amazonaws.com/scooters_data_generator/scooters_raw.sql) - SQL-дамп с данными из parquet-файлов
- [weather.json](s3://inzhenerka-public/scooters_data_generator/weather.json) - погодные данные по дням

## Автоматизированная загрузка

- [dbt Data Bot](https://t.me/inzhenerka_dbt_bot) - телеграм-бот для загрузки данных в базу через интернет
- [scooters_data_uploader](https://github.com/Inzhenerka/scooters_data_uploader) - приложение для загрузки данных в локальную базу
