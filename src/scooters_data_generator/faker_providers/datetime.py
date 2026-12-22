import datetime

from faker.providers import BaseProvider


class DatetimeProvider(BaseProvider):
    def datetime_within_day(
        self, date: datetime.date, start_hour: int = 6, peak_hour: int = 18, end_hour: int = 24
    ) -> datetime.datetime:
        """Random time that is most likely near the peak hour; hours after 24 belong to the next day"""
        hour: float = self.generator.random.triangular(start_hour, end_hour, peak_hour)
        return datetime.datetime.combine(date, datetime.time()) + datetime.timedelta(seconds=int(hour * 3600))

    def datetime_near(self, dt: datetime.datetime, std_seconds: int) -> datetime.datetime:
        """Random time with a normally distributed deviation from the given one"""
        return dt + datetime.timedelta(seconds=int(self.generator.random.gauss(mu=0, sigma=std_seconds)))
