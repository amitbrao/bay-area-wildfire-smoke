import pandas as pd
import pytest

from smoke.data import aqi_category, clean_pm25, county_daily


def test_clean_keeps_one_daily_value_per_site(raw):
    sites = clean_pm25(raw)
    assert len(sites) == len(raw) / 2                 # the hourly summary rows are gone
    assert sites["pm25"].max() < 100                   # and so are their +100 values
    assert set(sites["site_id"]) == {"085-0005", "085-0002", "001-0007"}


def test_clean_drops_excluded_event_rows_and_averages_instruments(raw):
    day = raw[(raw["Date Local"] == "2019-01-01") & (raw["Sample Duration"] == "24-HR BLK AVG")
              & (raw["Site Num"] == "0005")].iloc[0]
    extra = pd.DataFrame([day.to_dict() | {"POC": "3", "Arithmetic Mean": "20"},
                          day.to_dict() | {"Event Type": "Excluded", "Arithmetic Mean": "1"}])
    sites = clean_pm25(pd.concat([raw, extra], ignore_index=True))
    value = sites.loc[(sites["site_id"] == "085-0005") & (sites["date"] == "2019-01-01"), "pm25"].item()
    assert value == pytest.approx((float(day["Arithmetic Mean"]) + 20) / 2)


@pytest.mark.parametrize("pm, expected", [
    (0, "Good"), (9.0, "Good"), (9.04, "Good"), (9.1, "Moderate"), (35.4, "Moderate"),
    (35.5, "Unhealthy for sensitive groups"), (55.5, "Unhealthy"), (125.5, "Very unhealthy"), (300, "Hazardous"),
])
def test_aqi_categories_use_epa_breakpoints(pm, expected):
    assert aqi_category(pd.Series([pm]))[0] == expected


def test_county_daily_averages_only_that_county_and_fills_gaps(raw):
    sites = clean_pm25(raw)
    sites = sites[sites["date"] != "2019-03-01"]       # a day with no data at all
    daily = county_daily(sites, "085")
    assert daily["date"].is_monotonic_increasing and daily["date"].is_unique
    gap = daily[daily["date"] == "2019-03-01"]
    assert gap["pm25"].isna().all() and gap["monitors"].item() == 0
    jan1 = sites[(sites["date"] == "2019-01-01") & (sites["county_code"] == "085")]["pm25"].mean()
    assert daily.loc[daily["date"] == "2019-01-01", "pm25"].item() == pytest.approx(jan1)
    assert daily["monitors"].max() == 2


def test_county_daily_rejects_unknown_county(raw):
    with pytest.raises(ValueError):
        county_daily(clean_pm25(raw), "999")
