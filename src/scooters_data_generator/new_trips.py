"""New version of the trips from a rewritten pipeline with mistakes, for tasks about data quality"""

import datetime

import pandas as pd

PAGE_SIZE = 200  # trips in one response of the source API
NOT_FOUND_USER_ID = 404  # taken by the pipeline for the HTTP code "not found"
HOUR_S = 3600


def prepare_trips_new(trips: pd.DataFrame, payments: pd.DataFrame, lost_page_at: datetime.datetime) -> pd.DataFrame:
    """Trips as the new pipeline loads them. The page with the first trip after the given time is lost"""
    trips_new = _drop_hours_from_price(trips, payments)
    trips_new["user_id"] = trips_new["user_id"].astype("Int64").mask(trips_new["user_id"] == NOT_FOUND_USER_ID)
    return _repeat_page_instead_of_lost(trips_new, lost_page_at)


def _drop_hours_from_price(trips: pd.DataFrame, payments: pd.DataFrame) -> pd.DataFrame:
    """Only minutes and seconds of the duration are taken: a trip of 1:15:00 costs as much as one of 0:15:00"""
    duration_s = (trips["finished_at"] - trips["started_at"]).dt.total_seconds().round().astype(int)
    paid = trips[["id"]].merge(payments, left_on="id", right_on="trip_id", validate="one_to_one").set_index(trips.index)
    price = (duration_s % HOUR_S * paid["tariff"] // 60).where(~paid["promo"], 0)
    return trips.assign(price=trips["price"].where(duration_s < HOUR_S, price))


def _repeat_page_instead_of_lost(trips: pd.DataFrame, lost_page_at: datetime.datetime) -> pd.DataFrame:
    """The previous page is saved again after a failed request, so the number of rows stays the same"""
    lost_start = int((trips["started_at"] < lost_page_at).sum()) // PAGE_SIZE * PAGE_SIZE
    if not PAGE_SIZE <= lost_start <= len(trips) - PAGE_SIZE:
        raise ValueError("The lost page must be full and have a previous one")
    pages = [trips[:lost_start], trips[lost_start - PAGE_SIZE : lost_start], trips[lost_start + PAGE_SIZE :]]
    return pd.concat(pages, ignore_index=True)
