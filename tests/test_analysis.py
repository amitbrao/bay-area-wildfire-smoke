import pandas as pd
import pytest

from smoke import analysis
from smoke.data import clean_pm25, county_daily


@pytest.fixture
def daily(raw):
    return county_daily(clean_pm25(raw))


@pytest.fixture
def labelled(daily, smoke_table):
    return analysis.label_smoke_days(daily, smoke_table)


def test_baseline_is_the_monthly_median(daily):
    d = analysis.add_baseline(daily)
    july = d[d["date"].dt.month == 7]
    assert (july["baseline"] == july["pm25"].median()).all()
    assert d["excess"].equals(d["pm25"] - d["baseline"])


def test_smoke_day_needs_plume_and_dirty_air(labelled):
    assert set(labelled.loc[labelled["smoke_day"], "date"].dt.strftime("%Y-%m-%d")) == {
        "2018-11-10", "2018-11-11", "2018-11-12", "2018-11-14", "2020-09-09", "2020-09-10"}
    # A plume on a clean day (smoke passing high overhead) is not a smoke day.
    july4 = labelled[labelled["date"] == "2019-07-04"].iloc[0]
    assert july4["smoke_overhead"] and not july4["smoke_day"]


def test_candidates_include_every_smoke_date(daily):
    candidates = set(analysis.candidate_days(daily).dt.strftime("%Y-%m-%d"))
    assert {"2018-11-10", "2020-09-09"} <= candidates


def test_yearly_summary_counts_and_smoke_contribution(labelled):
    y = analysis.yearly_summary(labelled).set_index("year")
    assert y.loc[2018, "smoke_days"] == 4 and y.loc[2019, "smoke_days"] == 0 and y.loc[2020, "smoke_days"] == 2
    assert y.loc[2020, "heavy_smoke_days"] == 2 and y.loc[2018, "heavy_smoke_days"] == 0
    assert y.loc[2019, "smoke_added"] == pytest.approx(0)
    # Replacing four ~80 ug/m3 days with ~7 ug/m3 days lowers the 2018 average by about 4 * 73 / 365.
    assert y.loc[2018, "smoke_added"] == pytest.approx(4 * 73 / 365, rel=0.15)
    assert y.loc[2020, "worst_day"] in {"2020-09-09", "2020-09-10"}


def test_episodes_bridge_a_single_clean_day(labelled):
    ep = analysis.smoke_episodes(labelled)
    assert len(ep) == 2
    nov = ep[ep["start"] == "2018-11-10"].iloc[0]
    assert nov["end"] == pd.Timestamp("2018-11-14") and nov["days"] == 4


def test_monthly_pattern_and_categories(labelled):
    m = analysis.monthly_pattern(labelled)
    assert len(m) == 12
    assert m.loc[m["month"] == 11, "smoke_days_per_year"].item() == pytest.approx(4 / 3)
    cats = analysis.category_counts(labelled)
    assert cats.sum(axis=1).equals(labelled.dropna(subset=["pm25"]).groupby("year").size())
    assert cats.loc[2018, "Unhealthy"] == 4


def test_site_impact_uses_the_same_smoke_calendar(raw, labelled):
    impact = analysis.site_smoke_impact(clean_pm25(raw), labelled)
    assert len(impact) == 3
    assert (impact["smoke_increase"] > 60).all()


def test_compare_periods(labelled):
    p = analysis.compare_periods(analysis.yearly_summary(labelled), split=2020)
    assert p["years_before"] == [2018, 2019] and p["years_after"] == [2020, 2020]
    assert p["smoke_days_per_year_before"] == 2 and p["smoke_days_per_year_after"] == 2
