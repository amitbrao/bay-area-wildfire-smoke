"""Synthetic data shaped like the EPA and NOAA files, so tests need no network."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

SITES = [  # county code, site number, name, lat, lon
    ("085", "0005", "San Jose - Jackson", 37.349, -121.895),
    ("085", "0002", "Gilroy", 36.9996, -121.5747),
    ("001", "0007", "Livermore", 37.687, -121.784),
]


def make_raw(start="2018-01-01", end="2020-12-31", seed=0, smoke_dates=()) -> pd.DataFrame:
    """Daily rows for three monitors. PM2.5 is ~7 normally and ~80 on `smoke_dates`."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, end)
    smoke = pd.DatetimeIndex(pd.to_datetime(list(smoke_dates)))
    rows = []
    for county, site, name, lat, lon in SITES:
        base = rng.gamma(4, 1.8, len(dates))
        value = np.where(dates.isin(smoke), 80 + rng.normal(0, 5, len(dates)), base)
        for day, v in zip(dates, value):
            common = {"State Code": "06", "County Code": county, "Site Num": site, "POC": "1",
                      "Latitude": str(lat), "Longitude": str(lon), "Date Local": day.strftime("%Y-%m-%d"),
                      "Event Type": "None", "Observation Count": "24", "Observation Percent": "100.0",
                      "1st Max Value": f"{v * 1.5:.1f}", "AQI": "", "Method Code": "170",
                      "Local Site Name": name, "County Name": "Santa Clara" if county == "085" else "Alameda",
                      "City Name": name.split(" -")[0]}
            # The 24-hour row used for the standard ...
            rows.append(common | {"Sample Duration": "24-HR BLK AVG", "Pollutant Standard": "PM25 24-hour 2012",
                                  "Arithmetic Mean": f"{v:.3f}"})
            # ... and the summary of hourly readings that repeats the same day (must be dropped).
            rows.append(common | {"Sample Duration": "1 HOUR", "Pollutant Standard": "",
                                  "Arithmetic Mean": f"{v + 100:.3f}"})
    return pd.DataFrame(rows)


SMOKE_DATES = ["2018-11-10", "2018-11-11", "2018-11-12", "2018-11-14", "2020-09-09", "2020-09-10"]


@pytest.fixture
def raw() -> pd.DataFrame:
    return make_raw(smoke_dates=SMOKE_DATES)


@pytest.fixture
def smoke_table() -> pd.DataFrame:
    """NOAA result for checked days: plumes on the smoke dates plus one 'aloft only' day."""
    rows = [{"date": d, "smoke_overhead": True, "density": "Heavy" if d.startswith("2020") else "Medium",
             "plumes": 2, "status": "ok"} for d in SMOKE_DATES]
    rows.append({"date": "2019-07-04", "smoke_overhead": True, "density": "Light", "plumes": 1, "status": "ok"})
    return pd.DataFrame(rows).assign(date=lambda x: pd.to_datetime(x["date"]))


@pytest.fixture
def files(tmp_path, raw, smoke_table):
    pm = tmp_path / "pm25.csv.gz"
    raw.to_csv(pm, index=False)
    smoke = tmp_path / "smoke.csv"
    smoke_table.to_csv(smoke, index=False)
    aqi = tmp_path / "aqi.csv.gz"
    pd.DataFrame({"County Code": "085", "Date": ["2018-11-10", "2019-07-15", "2020-09-09"],
                  "Category": ["Unhealthy", "Unhealthy for Sensitive Groups", "Very Unhealthy"],
                  "Defining Parameter": ["PM2.5", "Ozone", "PM2.5"]}).to_csv(aqi, index=False)
    counties = tmp_path / "counties.geojson"
    square = [[[-122.2, 37.0], [-121.4, 37.0], [-121.4, 37.5], [-122.2, 37.5], [-122.2, 37.0]]]
    counties.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"county": "Santa Clara"}, "geometry": {"type": "Polygon", "coordinates": square}}]}))
    return pm, smoke, aqi, counties
