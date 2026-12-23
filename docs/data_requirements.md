# Data requirements

What the dataset must provide to be useful for teaching analytics. Exact numbers may change with the generator, these
requirements must hold. Each one is checked by the test with the same number in `tests/test_data_requirements.py`:

```bash
uv run poe check
```

## A. Scope

| # | Requirement |
|---|---|
| A1 | Trips and weather for every day from 1 June to 31 August 2023 |
| A2 | 30-60 thousand trips, 900-1100 users, a database of up to 5 MB |
| A3 | The database contains the same trips, users, events and metadata (version and source) as the separate files |
| A4 | Texts are in English letters without diacritics, phone numbers are fictional |

## B. Consistency

| # | Requirement |
|---|---|
| B1 | Identifiers are unique, trip identifiers grow with time |
| B2 | Every trip has an existing user, a known scooter model and exactly one payment |
| B3 | A person rides one scooter at a time, with at least 15 minutes between trips |
| B4 | The speed is 3-25 km/h, repeated trips on the same route take different time |
| B5 | A trip is not shorter than the straight line between its ends, with a tolerance of 100 m |
| B6 | Trips start and finish within the city districts |
| B7 | The price is the duration multiplied by the day or night tariff, or zero with a promo code |
| B8 | Every search ends with a booking or a cancellation, every booking ends with a release |
| B9 | Bookings and releases match the starts and finishes of trips |
| B10 | All users are at least 18 at the start of the season, according to their profiles |

## C. Deliberate defects

| # | Requirement |
|---|---|
| C1 | 3-7% of events are full duplicates |
| C2 | Sex is missing for 5-15% of users and surname for 30-45%, nothing else is missing |
| C3 | Up to 1% of trips have zero distance and duration |
| C4 | Teenagers claim to be 18: users of 18 are at least twice as many as users of 19 and make at least 1.3 times more trips than users of 20 |
| C5 | Up to 3% of users claim to be 98-100 |

## D. Patterns to discover

| # | Requirement |
|---|---|
| D1 | Workdays have morning and evening peaks and at least 10% more trips than weekends |
| D2 | Less than 10% of trips are at night, weekend nights have at least 3 times more trips than workday ones |
| D3 | 5-25% of days are rainy, they have at least 25% fewer trips and are most of the 5 worst days |
| D4 | 5-20% of searches are cancelled |
| D5 | At least 15% of riders make up to 10 trips, at least 20 people ride daily on average, a few users never ride |
| D6 | 10-40% of riders make their first trip after the first 30 days |
| D7 | Promo codes cover at least 30% of trips in the first week and up to 2% in the last four |
| D8 | The most popular place has at least 3 times more trips than the median one |
| D9 | A small sample is misleading: the average price differs between manufacturers by at least 25% in the sample and by up to 10% in all trips |
| D10 | Some trips have different dates in local time and in UTC, some finish on the next day |
| D11 | The first day has trips before 7:00, a small first batch for incremental processing |
| D12 | The manufacturer with the most trips per scooter is at least 10% ahead, and its fleet is at most half of the largest one |
| D13 | Public holidays have at most half as many trips from 7:00 to 10:00 as other dry days of the same weekday |
| D14 | On the nights of 21 June and 14 July there are at least 2 times more trips than on any other night of the same weekday |

## E. Additional files

| # | Requirement |
|---|---|
| E1 | 10 scooter models, some of the same manufacturer, and one manufacturer with the largest fleet |
| E2 | Costs for every month, each month is profitable |
| E3 | Monthly statistics for at least 3 cities, the generated city matches the trips |
| E4 | 11 districts with unique names and borders that do not overlap |
| E5 | Up to 7 age groups that cover the ages 0-100 without gaps and overlaps |
| E6 | Descriptions of all event types |
| E7 | An average scooter travels far enough for at least one type of maintenance |
| E8 | A sample of the first 50 trips |

## F. New version of the trips

`trips_new.parquet` is a replacement for `trips.parquet` offered by the data supplier: the pipeline was rewritten, the
data is said to be the same. Simple checks confirm it, but the pipeline has three mistakes. The descriptions below are
the answers to the tasks about data quality.

| # | Requirement |
|---|---|
| F1 | Simple checks find no difference: the same columns, types, number of rows and range of identifiers, an inner join by the identifier returns as many rows as there are trips, the first 100 trips are equal |
| F2 | A page of 200 trips in a row is lost and the previous one is repeated instead of it. The lost page covers midnight of the last festive night, all its trips are booked in the events |
| F3 | User 404 is taken for the error "not found": the user identifier is missing in all their trips, at least 30, and only in them |
| F4 | Whole hours are lost in the price: only the trips of an hour or longer are cheaper, 100-300 of them |
| F5 | 1-10 trips are free because of F4, all the other free trips have a promo code or zero duration |
| F6 | There are no other differences from the original trips |
