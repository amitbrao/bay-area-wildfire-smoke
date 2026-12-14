"""Load and clean EPA daily PM2.5 data and the NOAA smoke-plume record."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

SANTA_CLARA = "085"

# Daily rows we keep. The EPA files also contain a summary of hourly readings
# ("1 HOUR") that repeats the same day; the 24-hour values are the ones used
# for the health standard.
DAILY_DURATIONS = {"24 HOUR", "24-HR BLK AVG"}

# EPA 24-hour PM2.5 Air Quality Index breakpoints (2024 revision), ug/m3.
AQI_CATEGORIES = [
    (0.0, 9.0, "Good"),
    (9.1, 35.4, "Moderate"),
    (35.5, 55.4, "Unhealthy for sensitive groups"),
    (55.5, 125.4, "Unhealthy"),
    (125.5, 225.4, "Very unhealthy"),
    (225.5, float("inf"), "Hazardous"),
]
AQI_ORDER = [label for _, _, label in AQI_CATEGORIES]


def aqi_category(pm25: pd.Series) -> pd.Series:
    """EPA AQI category for a daily PM2.5 value (values are rounded to 0.1 first, as EPA does)."""
    rounded = pm25.round(1)
    out = pd.Series(pd.NA, index=pm25.index, dtype="object")
    for low, high, label in AQI_CATEGORIES:
        out[(rounded >= low) & (rounded <= high)] = label
    return pd.Categorical(out, categories=AQI_ORDER, ordered=True)


def clean_pm25(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per monitor per day: site id, county, location and the daily mean PM2.5.

    * keeps only the 24-hour daily rows (drops the repeated hourly summary)
    * drops "Excluded" rows: when an agency flags a day as an exceptional event
      (often wildfire smoke), EPA publishes the day twice, once with and once
      without the event data. We want what people actually breathed.
    * averages instruments (POCs) at the same site on the same day
    """
    df = raw[raw["Sample Duration"].isin(DAILY_DURATIONS) & (raw["Event Type"].fillna("") != "Excluded")].copy()
    df["site_id"] = df["County Code"] + "-" + df["Site Num"]
    df["date"] = pd.to_datetime(df["Date Local"])
    df["pm25"] = pd.to_numeric(df["Arithmetic Mean"])
    df["lat"] = pd.to_numeric(df["Latitude"])
    df["lon"] = pd.to_numeric(df["Longitude"])
    out = (df.groupby(["site_id", "date"], as_index=False)
             .agg(county_code=("County Code", "first"), county=("County Name", "first"),
                  site_name=("Local Site Name", "first"), city=("City Name", "first"),
                  lat=("lat", "mean"), lon=("lon", "mean"), pm25=("pm25", "mean")))
    # A handful of readings are slightly negative (instrument noise near zero).
    out["pm25"] = out["pm25"].clip(lower=0)
    return out.sort_values(["site_id", "date"]).reset_index(drop=True)


def load_pm25(path: str | Path) -> pd.DataFrame:
    raw = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    needed = {"County Code", "Site Num", "Sample Duration", "Date Local", "Arithmetic Mean", "Latitude", "Longitude"}
    missing = needed - set(raw.columns)
    if missing:
        raise ValueError(f"{path} is missing columns: {sorted(missing)}")
    return clean_pm25(raw)


def county_daily(sites: pd.DataFrame, county_code: str = SANTA_CLARA) -> pd.DataFrame:
    """Daily county PM2.5 = the average of the county's monitors that reported that day."""
    c = sites[sites["county_code"] == county_code]
    if c.empty:
        raise ValueError(f"No monitors for county {county_code}")
    daily = c.groupby("date").agg(pm25=("pm25", "mean"), monitors=("site_id", "nunique"))
    full = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
    daily = daily.reindex(full).rename_axis("date")
    daily["monitors"] = daily["monitors"].fillna(0).astype(int)
    return daily.reset_index()


def load_smoke(path: str | Path) -> pd.DataFrame:
    """NOAA HMS smoke-plume result per checked day: date, smoke_overhead, density."""
    smoke = pd.read_csv(path, parse_dates=["date"])
    if smoke["date"].duplicated().any():
        raise ValueError(f"{path} has duplicate dates")
    return smoke
