"""Find wildfire-smoke days and measure how much they changed Santa Clara County's air."""

from __future__ import annotations

import pandas as pd

from .data import AQI_ORDER, aqi_category

# A day is a candidate for smoke if PM2.5 is at least this far above normal for the month.
MIN_EXCESS = 3.0  # ug/m3
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def add_baseline(daily: pd.DataFrame) -> pd.DataFrame:
    """Add the typical PM2.5 for each calendar month and how far each day sits above it.

    The median is used because smoke days are rare, extreme outliers: they pull
    an average up a lot but barely move the median.
    """
    out = daily.copy()
    month = out["date"].dt.month
    out["baseline"] = out.groupby(month)["pm25"].transform("median")
    out["excess"] = out["pm25"] - out["baseline"]
    return out


def candidate_days(daily: pd.DataFrame, min_excess: float = MIN_EXCESS) -> pd.Series:
    """Dates worth checking against satellite smoke maps."""
    d = add_baseline(daily)
    return d.loc[d["excess"] >= min_excess, "date"].reset_index(drop=True)


def label_smoke_days(daily: pd.DataFrame, smoke: pd.DataFrame, min_excess: float = MIN_EXCESS) -> pd.DataFrame:
    """A smoke day needs both pieces of evidence:

    1. satellite: a NOAA smoke plume was drawn over the county's monitors, and
    2. ground: PM2.5 was at least `min_excess` above normal for the month.

    Either alone is not enough: plumes often pass high overhead without
    reaching the ground, and winter wood-burning raises PM2.5 with no plume.
    """
    d = add_baseline(daily).merge(smoke[["date", "smoke_overhead", "density"]], on="date", how="left")
    d["smoke_overhead"] = d["smoke_overhead"].fillna(False).astype(bool)
    d["density"] = d["density"].fillna("")
    d["smoke_day"] = d["smoke_overhead"] & (d["excess"] >= min_excess)
    d["year"] = d["date"].dt.year
    d["month"] = d["date"].dt.month
    d["aqi_category"] = aqi_category(d["pm25"])
    return d


def yearly_summary(d: pd.DataFrame) -> pd.DataFrame:
    """Per year: smoke days, the worst day, and how much smoke added to the annual average.

    `smoke_added` is the annual mean minus what the annual mean would have been
    if every smoke day had been an ordinary day for its month (its baseline).
    """
    valid = d.dropna(subset=["pm25"])
    no_smoke = valid["pm25"].where(~valid["smoke_day"], valid["baseline"])
    g = valid.assign(no_smoke=no_smoke).groupby("year")
    out = pd.DataFrame({
        "days_measured": g.size(),
        "smoke_days": g["smoke_day"].sum(),
        "heavy_smoke_days": g.apply(lambda x: (x["smoke_day"] & x["density"].eq("Heavy")).sum(), include_groups=False),
        "unhealthy_for_sensitive_or_worse": g["aqi_category"].apply(lambda s: (s >= AQI_ORDER[2]).sum()),
        "annual_mean": g["pm25"].mean(),
        "annual_mean_without_smoke": g["no_smoke"].mean(),
        "worst_day_pm25": g["pm25"].max(),
        "worst_day": g.apply(lambda x: x.loc[x["pm25"].idxmax(), "date"].date().isoformat(), include_groups=False),
    })
    out["smoke_added"] = out["annual_mean"] - out["annual_mean_without_smoke"]
    out["smoke_share_pct"] = 100 * out["smoke_added"] / out["annual_mean"]
    return out.reset_index()


def monthly_pattern(d: pd.DataFrame) -> pd.DataFrame:
    """Smoke days and typical PM2.5 by calendar month, across all years."""
    years = d["year"].nunique()
    valid = d.dropna(subset=["pm25"])
    g = valid.groupby("month")
    out = pd.DataFrame({
        "month_name": MONTHS,
        "median_pm25": g["pm25"].median().reindex(range(1, 13)).values,
        "smoke_days_per_year": (g["smoke_day"].sum().reindex(range(1, 13), fill_value=0) / years).values,
        "mean_pm25_smoke_days": valid[valid["smoke_day"]].groupby("month")["pm25"].mean().reindex(range(1, 13)).values,
    }, index=pd.RangeIndex(1, 13, name="month"))
    return out.reset_index()


def category_counts(d: pd.DataFrame) -> pd.DataFrame:
    """Days in each AQI category per year (rows = years, columns = categories)."""
    valid = d.dropna(subset=["pm25"])
    table = pd.crosstab(valid["year"], valid["aqi_category"]).reindex(columns=AQI_ORDER, fill_value=0)
    table.columns.name = None
    return table


def smoke_episodes(d: pd.DataFrame, max_gap: int = 1) -> pd.DataFrame:
    """Group smoke days into episodes (runs of smoke days with at most `max_gap` clean days between)."""
    days = d.loc[d["smoke_day"], ["date", "pm25", "density"]].sort_values("date").reset_index(drop=True)
    if days.empty:
        return pd.DataFrame(columns=["start", "end", "days", "peak_pm25", "mean_pm25", "peak_date"])
    new = days["date"].diff().dt.days.gt(max_gap + 1).cumsum()
    ep = days.groupby(new).agg(start=("date", "min"), end=("date", "max"), days=("date", "size"),
                               peak_pm25=("pm25", "max"), mean_pm25=("pm25", "mean"))
    ep["peak_date"] = days.loc[days.groupby(new)["pm25"].idxmax(), "date"].values
    return ep.sort_values("peak_pm25", ascending=False).reset_index(drop=True)


def site_smoke_impact(sites: pd.DataFrame, d: pd.DataFrame) -> pd.DataFrame:
    """For every Bay Area monitor: average PM2.5 on Santa Clara smoke days vs other days.

    Uses the same smoke-day calendar for every site so the map compares like with like.
    """
    smoke_dates = set(d.loc[d["smoke_day"], "date"])
    s = sites.assign(smoke_day=sites["date"].isin(smoke_dates))
    g = s.groupby(["site_id", "site_name", "city", "county"])
    out = g.agg(lat=("lat", "mean"), lon=("lon", "mean"), first=("date", "min"), last=("date", "max"),
                days=("pm25", "size")).join(
        s[s["smoke_day"]].groupby(["site_id", "site_name", "city", "county"])["pm25"].mean().rename("mean_pm25_smoke_days")).join(
        s[~s["smoke_day"]].groupby(["site_id", "site_name", "city", "county"])["pm25"].mean().rename("mean_pm25_other_days"))
    out["smoke_increase"] = out["mean_pm25_smoke_days"] - out["mean_pm25_other_days"]
    # Monitors opened and closed at different times. Only sites that measured most smoke days
    # can be compared fairly, since otherwise they average over different fires.
    measured = s[s["smoke_day"]].groupby(["site_id", "site_name", "city", "county"])["date"].nunique()
    out["smoke_days_measured"] = measured.reindex(out.index, fill_value=0)
    out["smoke_day_coverage_pct"] = 100 * out["smoke_days_measured"] / max(len(smoke_dates), 1)
    return out.reset_index().sort_values("mean_pm25_smoke_days", ascending=False).reset_index(drop=True)


def compare_periods(y: pd.DataFrame, split: int = 2017) -> dict:
    """Before vs from `split` on: smoke days per year and smoke's share of annual PM2.5."""
    before, after = y[y["year"] < split], y[y["year"] >= split]
    if before.empty or after.empty:
        return {"split_year": split, "note": "not enough years on both sides of the split"}
    return {
        "split_year": split,
        "years_before": [int(before["year"].min()), int(before["year"].max())],
        "years_after": [int(after["year"].min()), int(after["year"].max())],
        "smoke_days_per_year_before": float(before["smoke_days"].mean()),
        "smoke_days_per_year_after": float(after["smoke_days"].mean()),
        "smoke_added_before": float(before["smoke_added"].mean()),
        "smoke_added_after": float(after["smoke_added"].mean()),
        "annual_mean_before": float(before["annual_mean"].mean()),
        "annual_mean_after": float(after["annual_mean"].mean()),
        "annual_mean_without_smoke_before": float(before["annual_mean_without_smoke"].mean()),
        "annual_mean_without_smoke_after": float(after["annual_mean_without_smoke"].mean()),
    }
