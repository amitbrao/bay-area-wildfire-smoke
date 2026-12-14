"""Interactive dashboard: how wildfire smoke has changed Santa Clara County's air.

    streamlit run app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from smoke import analysis  # noqa: E402
from smoke.data import AQI_ORDER, county_daily, load_pm25, load_smoke  # noqa: E402

DATA = ROOT / "data"
SMOKE = "#d9480f"
CLEAN = "#8a8f98"
BASE = "#4a6fa5"
AQI_COLORS = dict(zip(AQI_ORDER, ["#00e400", "#ffff00", "#ff7e00", "#ff0000", "#8f3f97", "#7e0023"]))

st.set_page_config(page_title="Bay Area Wildfire Smoke", page_icon="🔥", layout="wide")


@st.cache_data
def load():
    sites = load_pm25(DATA / "pm25_daily_bay_area_2010_2024.csv.gz")
    smoke = load_smoke(DATA / "hms_smoke_santa_clara.csv")
    counties = json.loads((DATA / "bay_area_counties.geojson").read_text())
    return sites, county_daily(sites), smoke, counties


sites, daily, smoke, counties = load()

# ---------------------------------------------------------------- sidebar
st.sidebar.header("Settings")
first, last = int(daily["date"].dt.year.min()), int(daily["date"].dt.year.max())
years = st.sidebar.slider("Years", first, last, (first, last))
min_excess = st.sidebar.slider(
    "How far above normal PM2.5 must be (µg/m³)", 3.0, 15.0, analysis.MIN_EXCESS, 0.5, format="%.1f",
    help="A smoke day needs a NOAA satellite smoke plume over the county AND PM2.5 at least this far "
         "above the typical level for that month. Raise it to count only the clearly smoky days.")
st.sidebar.markdown(
    "**Data:** EPA Air Quality System daily PM2.5 (2010–2024) and NOAA Hazard Mapping System smoke plumes.  \n"
    "[Code on GitHub](https://github.com/amitbrao/bay-area-wildfire-smoke)")

d_all = analysis.label_smoke_days(daily, smoke, min_excess=min_excess)
d = d_all[d_all["year"].between(*years)]
valid = d.dropna(subset=["pm25"])
yearly = analysis.yearly_summary(d)

# ---------------------------------------------------------------- header
st.title("🔥 How wildfire smoke changed Santa Clara County's air")
st.markdown(
    "Daily fine-particle pollution (**PM2.5**) from the county's air monitors, matched with satellite "
    "maps of wildfire smoke. A **smoke day** is a day with a smoke plume over the county *and* "
    "PM2.5 clearly above normal for the time of year.")

smoke_days = valid[valid["smoke_day"]]
over = valid[valid["pm25"] > 35.4]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Smoke days", f"{len(smoke_days):,}", f"{100 * len(smoke_days) / len(valid):.1f}% of days", delta_color="off", delta_arrow="off")
c2.metric("Days over the EPA 24-hour limit", f"{len(over):,}",
          f"{int(over['smoke_day'].sum())} of them smoke days", delta_color="off", delta_arrow="off")
c3.metric("Average PM2.5 on smoke days", f"{smoke_days['pm25'].mean():.1f} µg/m³",
          f"vs {valid.loc[~valid['smoke_day'], 'pm25'].mean():.1f} on other days", delta_color="off", delta_arrow="off")
worst = valid.loc[valid["pm25"].idxmax()]
c4.metric("Worst day", f"{worst['pm25']:.0f} µg/m³", f"{worst['date']:%b %d, %Y}", delta_color="off", delta_arrow="off")

tab_time, tab_year, tab_season, tab_map, tab_episodes, tab_method = st.tabs(
    ["📈 Timeline", "📅 Year by year", "🍂 Seasons", "🗺️ Map", "🔥 Worst episodes", "🔍 Method"])

# ---------------------------------------------------------------- timeline
with tab_time:
    fig = go.Figure()
    fig.add_scatter(x=d["date"], y=d["pm25"], mode="lines", line=dict(color=CLEAN, width=1), name="Daily PM2.5")
    fig.add_scatter(x=smoke_days["date"], y=smoke_days["pm25"], mode="markers",
                    marker=dict(color=SMOKE, size=6), name="Smoke day",
                    customdata=smoke_days[["density"]],
                    hovertemplate="%{x|%b %d, %Y}<br>%{y:.1f} µg/m³<br>%{customdata[0]} plume<extra></extra>")
    fig.add_hline(y=35.4, line_dash="dash", line_color="#333", annotation_text="EPA 24-hour limit")
    fig.update_layout(height=430, yaxis_title="PM2.5 (µg/m³)", hovermode="closest",
                      legend=dict(orientation="h", y=1.08), margin=dict(t=30, b=10))
    fig.update_xaxes(rangeslider_visible=True)
    st.plotly_chart(fig, width="stretch")
    st.caption("Drag the slider under the chart to zoom in on a fire season. Try Sep 2020 or Nov 2018.")

# ---------------------------------------------------------------- year by year
with tab_year:
    left, right = st.columns(2)
    with left:
        fig = px.bar(yearly, x="year", y="smoke_days", color_discrete_sequence=[SMOKE],
                     labels={"smoke_days": "Smoke days", "year": ""}, title="Smoke days per year")
        fig.update_layout(height=380, margin=dict(t=50, b=10))
        st.plotly_chart(fig, width="stretch")
    with right:
        fig = go.Figure()
        fig.add_bar(x=yearly["year"], y=yearly["annual_mean_without_smoke"], name="Without smoke days",
                    marker_color=BASE)
        fig.add_bar(x=yearly["year"], y=yearly["smoke_added"], name="Added by smoke", marker_color=SMOKE)
        fig.add_hline(y=9, line_dash="dash", line_color="#333", annotation_text="EPA annual limit")
        fig.update_layout(barmode="stack", height=380, title="Annual average PM2.5 (µg/m³)",
                          legend=dict(orientation="h", y=-0.15), margin=dict(t=50, b=10))
        st.plotly_chart(fig, width="stretch")
    cats = analysis.category_counts(d).reset_index().melt(id_vars="year", var_name="category", value_name="days")
    cats = cats[cats["category"] != "Good"]
    fig = px.bar(cats, x="year", y="days", color="category", color_discrete_map=AQI_COLORS,
                 category_orders={"category": AQI_ORDER}, title="Days worse than \"Good\" (EPA Air Quality Index for PM2.5)")
    fig.update_layout(height=380, margin=dict(t=50, b=10), legend_title_text="")
    st.plotly_chart(fig, width="stretch")
    show = yearly[["year", "smoke_days", "heavy_smoke_days", "annual_mean", "annual_mean_without_smoke",
                   "smoke_share_pct", "worst_day", "worst_day_pm25"]]
    st.dataframe(show.rename(columns={
        "smoke_days": "Smoke days", "heavy_smoke_days": "Heavy", "annual_mean": "Annual mean",
        "annual_mean_without_smoke": "Without smoke", "smoke_share_pct": "Smoke share %",
        "worst_day": "Worst day", "worst_day_pm25": "Worst PM2.5"}).round(1), hide_index=True, width="stretch")

# ---------------------------------------------------------------- seasons
with tab_season:
    m = analysis.monthly_pattern(d)
    fig = go.Figure()
    fig.add_bar(x=m["month_name"], y=m["smoke_days_per_year"], name="Smoke days per year", marker_color=SMOKE)
    fig.add_scatter(x=m["month_name"], y=m["median_pm25"], name="Typical PM2.5 (median)", yaxis="y2",
                    line=dict(color=BASE), mode="lines+markers")
    fig.update_layout(height=400, yaxis=dict(title="Smoke days per year"),
                      yaxis2=dict(title="Median PM2.5 (µg/m³)", overlaying="y", side="right", rangemode="tozero"),
                      legend=dict(orientation="h", y=1.1), margin=dict(t=40, b=10))
    st.plotly_chart(fig, width="stretch")
    st.markdown("Typical pollution peaks in **winter**, when cold, still air traps smoke from fireplaces and "
                "traffic. Wildfire smoke comes in **late summer and fall**, and on those days it is far worse.")
    grid = (valid.groupby(["year", "month"])["smoke_day"].sum().unstack(fill_value=0)
            .reindex(columns=range(1, 13), fill_value=0))
    fig = px.imshow(grid, color_continuous_scale="OrRd", aspect="auto", text_auto=True,
                    labels=dict(x="", y="", color="Smoke days"),
                    x=analysis.MONTHS, y=[str(y) for y in grid.index], title="Smoke days by month and year")
    fig.update_layout(height=480, margin=dict(t=50, b=10))
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- map
with tab_map:
    episodes = analysis.smoke_episodes(d)
    labels = ["All smoke days in the selected years"] + [
        f"{e['start']:%b %d, %Y} – {e['end']:%b %d} ({e['days']} days, peak {e['peak_pm25']:.0f} µg/m³)"
        for _, e in episodes.head(15).iterrows()]
    choice = st.selectbox("Which smoke days?", labels)
    if choice == labels[0]:
        dates = set(smoke_days["date"])
    else:
        e = episodes.iloc[labels.index(choice) - 1]
        dates = set(pd.date_range(e["start"], e["end"]))
    s = sites[sites["date"].isin(dates)]
    by_site = (s.groupby(["site_id", "site_name", "city", "county"])
                .agg(lat=("lat", "mean"), lon=("lon", "mean"), pm25=("pm25", "mean"), days=("pm25", "size"))
                .reset_index())
    # Monitors opened and closed in different years. To compare like with like, show only
    # monitors that measured at least 75% of the chosen days.
    measured_days = s["date"].nunique()
    full = by_site[by_site["days"] >= 0.75 * measured_days]
    hidden = len(by_site) - len(full)
    by_site = full if not full.empty else by_site
    if by_site.empty:
        st.info("No monitor data for these days.")
    else:
        fig = px.scatter_map(by_site, lat="lat", lon="lon", color="pm25", size="pm25", size_max=28,
                             color_continuous_scale="YlOrRd", range_color=(0, max(35, by_site["pm25"].max())),
                             hover_name="site_name",
                             hover_data={"city": True, "county": True, "pm25": ":.1f", "days": True, "lat": False, "lon": False},
                             labels={"pm25": "PM2.5 (µg/m³)"}, zoom=7.6, center={"lat": 37.75, "lon": -122.1},
                             map_style="carto-positron")
        fig.update_layout(height=600, margin=dict(t=10, b=10, l=0, r=0),
                          map_layers=[{"source": counties, "type": "line", "color": "#777", "line": {"width": 1}}])
        st.plotly_chart(fig, width="stretch")
        note = f" {hidden} monitor(s) that measured fewer than 75% of these days are hidden." if hidden else ""
        st.caption("Average PM2.5 at each Bay Area monitor on the chosen days. Bigger, redder circles = dirtier air."
                   + note)

# ---------------------------------------------------------------- episodes
with tab_episodes:
    episodes = analysis.smoke_episodes(d)
    st.markdown("Smoke days grouped into episodes (a gap of one clean day still counts as the same episode), "
                "worst peak first.")
    st.dataframe(episodes.head(25).assign(
        start=lambda x: x["start"].dt.strftime("%Y-%m-%d"), end=lambda x: x["end"].dt.strftime("%Y-%m-%d"),
        peak_date=lambda x: x["peak_date"].dt.strftime("%Y-%m-%d")).rename(columns={
            "start": "Start", "end": "End", "days": "Smoke days", "peak_pm25": "Peak PM2.5",
            "mean_pm25": "Average PM2.5", "peak_date": "Peak day"}).round(1), hide_index=True, width="stretch")

# ---------------------------------------------------------------- method
with tab_method:
    st.markdown(f"""
**Ground measurements.** EPA's Air Quality System has daily average PM2.5 for every regulatory monitor.
Santa Clara County has three: San Jose (Jackson St), San Jose (Knox Ave, from 2014) and Gilroy. The county
value for a day is the average of the monitors that reported.

**Normal for the time of year.** For each calendar month, the typical level is the median over all
15 years. The median barely moves when a few extreme smoke days are added, so it is a fair "normal".

**Satellite smoke maps.** Every day, NOAA analysts trace smoke plumes on satellite images (the Hazard
Mapping System) and mark each plume Light, Medium or Heavy. We check whether any plume covered one of
the county's monitors.

**Smoke day = both.** A plume overhead *and* PM2.5 at least **{min_excess:g} µg/m³** above normal.
Plumes often pass high overhead without reaching the ground, and winter wood-burning raises PM2.5
without any plume, so neither piece of evidence is enough alone.

**Limits.** Satellites can miss smoke under clouds, so some smoky days are missed. Plumes are drawn by
hand, so their edges are approximate. PM2.5 monitors measure all fine particles, not only smoke.
""")
