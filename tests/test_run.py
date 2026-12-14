import json

from smoke.run import run


def test_run_end_to_end(files, tmp_path):
    out = tmp_path / "reports"
    results = run(*files, out)
    for name in ["timeline", "smoke_days_per_year", "annual_mean", "seasonal_pattern", "aqi_categories", "site_map"]:
        assert (out / "figures" / f"{name}.png").stat().st_size > 10_000
    for name in ["yearly_summary", "monthly_pattern", "aqi_category_days", "smoke_episodes",
                 "site_smoke_impact", "santa_clara_daily"]:
        assert (out / f"{name}.csv").exists()
    saved = json.loads((out / "metrics.json").read_text())
    assert saved == json.loads(json.dumps(results))
    assert results["smoke_days"] == 6 and results["heavy_smoke_days"] == 2
    assert results["days_over_24h_standard_on_smoke_days"] == results["days_over_24h_standard"] == 6
    assert results["worst_episode"]["start"] == "2020-09-09" or results["worst_episode"]["start"] == "2018-11-10"
    # Two of the three unhealthy days in the fake EPA AQI file are smoke days; the third is ozone.
    assert results["official_aqi"] == {
        "unhealthy_for_sensitive_or_worse_days": 3, "of_which_smoke_days": 2, "of_which_ozone_days": 1,
        "unhealthy_or_worse_days": 2, "unhealthy_or_worse_on_smoke_days": 2}
