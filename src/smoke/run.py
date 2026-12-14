"""Run the whole analysis and write tables, figures and metrics.json to reports/.

    python -m smoke.run
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from . import analysis, plots
from .data import county_daily, load_pm25, load_smoke

UNHEALTHY_FOR_SENSITIVE_OR_WORSE = {"Unhealthy for Sensitive Groups", "Unhealthy", "Very Unhealthy", "Hazardous"}


def official_aqi_days(aqi_path: Path, d: pd.DataFrame, county_code: str = "085") -> dict:
    """Use EPA's own daily county AQI (all pollutants) to ask: how many unhealthy days were smoke days?"""
    aqi = pd.read_csv(aqi_path, dtype=str)
    aqi = aqi[aqi["County Code"] == county_code].assign(date=lambda x: pd.to_datetime(x["Date"]))
    bad = aqi[aqi["Category"].isin(UNHEALTHY_FOR_SENSITIVE_OR_WORSE)].merge(d[["date", "smoke_day"]], on="date", how="left")
    bad["smoke_day"] = bad["smoke_day"].fillna(False).astype(bool)
    return {
        "unhealthy_for_sensitive_or_worse_days": int(len(bad)),
        "of_which_smoke_days": int(bad["smoke_day"].sum()),
        "of_which_ozone_days": int((bad["Defining Parameter"] == "Ozone").sum()),
        "unhealthy_or_worse_days": int(bad["Category"].isin({"Unhealthy", "Very Unhealthy", "Hazardous"}).sum()),
        "unhealthy_or_worse_on_smoke_days": int((bad["smoke_day"] & bad["Category"].isin({"Unhealthy", "Very Unhealthy", "Hazardous"})).sum()),
    }


def build(pm25_path: Path, smoke_path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The labelled Santa Clara daily series and the cleaned site-level data (used by the dashboard too)."""
    sites = load_pm25(pm25_path)
    daily = county_daily(sites)
    d = analysis.label_smoke_days(daily, load_smoke(smoke_path))
    return d, sites


def run(pm25_path: Path, smoke_path: Path, aqi_path: Path, counties_path: Path, out_dir: Path) -> dict:
    out_dir = Path(out_dir)
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    d, sites = build(pm25_path, smoke_path)
    valid = d.dropna(subset=["pm25"])
    print(f"Santa Clara County: {len(valid):,} days with data ({d['date'].min():%Y-%m-%d} to {d['date'].max():%Y-%m-%d}), "
          f"{sites['site_id'].nunique()} Bay Area monitors")

    yearly = analysis.yearly_summary(d)
    monthly = analysis.monthly_pattern(d)
    cats = analysis.category_counts(d)
    episodes = analysis.smoke_episodes(d)
    site_impact = analysis.site_smoke_impact(sites, d)
    periods = analysis.compare_periods(yearly)
    official = official_aqi_days(aqi_path, d)

    tables = {
        "yearly_summary": yearly,
        "monthly_pattern": monthly,
        "aqi_category_days": cats.reset_index(),
        "smoke_episodes": episodes,
        "site_smoke_impact": site_impact,
    }
    for name, table in tables.items():
        table.to_csv(out_dir / f"{name}.csv", index=False, float_format="%.3f", date_format="%Y-%m-%d")
    # The labelled daily series is what the dashboard reads.
    d[["date", "pm25", "monitors", "baseline", "excess", "smoke_overhead", "density", "smoke_day", "aqi_category"]].to_csv(
        out_dir / "santa_clara_daily.csv", index=False, float_format="%.3f", date_format="%Y-%m-%d")

    plots.timeline(d, fig_dir / "timeline.png")
    plots.smoke_days_per_year(yearly, fig_dir / "smoke_days_per_year.png")
    plots.annual_mean(yearly, fig_dir / "annual_mean.png")
    plots.seasonal(monthly, fig_dir / "seasonal_pattern.png")
    plots.aqi_categories(cats, fig_dir / "aqi_categories.png")
    plots.site_map(site_impact, counties_path, fig_dir / "site_map.png")

    smoke = valid[valid["smoke_day"]]
    over_standard = valid[valid["pm25"] > 35.4]
    worst = episodes.iloc[0]
    results = {
        "days_with_data": int(len(valid)),
        "years": [int(d["year"].min()), int(d["year"].max())],
        "smoke_days": int(len(smoke)),
        "heavy_smoke_days": int((smoke["density"] == "Heavy").sum()),
        "smoke_days_share_pct": 100 * len(smoke) / len(valid),
        "days_over_24h_standard": int(len(over_standard)),
        "days_over_24h_standard_on_smoke_days": int(over_standard["smoke_day"].sum()),
        "mean_pm25_smoke_days": float(smoke["pm25"].mean()),
        "mean_pm25_other_days": float(valid.loc[~valid["smoke_day"], "pm25"].mean()),
        "smoke_days_aug_to_nov_pct": 100 * float(smoke["month"].between(8, 11).mean()),
        "worst_episode": {"start": f"{worst['start']:%Y-%m-%d}", "end": f"{worst['end']:%Y-%m-%d}",
                          "days": int(worst["days"]), "peak_pm25": float(worst["peak_pm25"]),
                          "peak_date": f"{worst['peak_date']:%Y-%m-%d}"},
        "worst_year_by_smoke_added": {
            "year": int(yearly.loc[yearly["smoke_added"].idxmax(), "year"]),
            "smoke_added": float(yearly["smoke_added"].max()),
            "smoke_share_pct": float(yearly.loc[yearly["smoke_added"].idxmax(), "smoke_share_pct"]),
        },
        "periods": periods,
        "official_aqi": official,
    }
    (out_dir / "metrics.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"Smoke days: {results['smoke_days']} ({results['heavy_smoke_days']} heavy); "
          f"{results['days_over_24h_standard_on_smoke_days']} of {results['days_over_24h_standard']} days over the 24-hour "
          f"standard were smoke days")
    print(f"Wrote results to {out_dir}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pm25", type=Path, default=Path("data/pm25_daily_bay_area_2010_2024.csv.gz"))
    parser.add_argument("--smoke", type=Path, default=Path("data/hms_smoke_santa_clara.csv"))
    parser.add_argument("--aqi", type=Path, default=Path("data/aqi_daily_bay_area_2010_2024.csv.gz"))
    parser.add_argument("--counties", type=Path, default=Path("data/bay_area_counties.geojson"))
    parser.add_argument("--out", type=Path, default=Path("reports"))
    args = parser.parse_args()
    run(args.pm25, args.smoke, args.aqi, args.counties, args.out)


if __name__ == "__main__":
    main()
