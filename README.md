# Wildfire Smoke and Air Quality in Santa Clara County

**How have wildfire smoke events changed air quality in Santa Clara County over the past 15 years?**

This project combines two free government data sources:

- **EPA's daily air-quality measurements:** 15 years of fine-particle pollution (PM2.5) from 21 Bay
  Area monitors, 2010–2024.
- **NOAA's satellite smoke maps:** the plumes analysts trace on satellite images every day.

Together they pick out the days when wildfire smoke, rather than traffic or fireplaces, made the air
dirty.

**[▶ Open the interactive dashboard](https://santa-clara-smoke.streamlit.app/)** · built with Streamlit and Plotly

![Daily PM2.5 timeline](reports/figures/timeline.png)

## Key findings

| | |
|---|---|
| Days analysed | 5,450 (2010–2024) |
| Wildfire smoke days | **211** (45 under a heavy plume) |
| Smoke days per year, 2010–2016 vs 2017–2024 | **3.3 vs 23.5**, about 7 times as many |
| Days over the EPA 24-hour PM2.5 limit that were smoke days | **31 of 37** |
| "Unhealthy" or worse days on EPA's official AQI (all pollutants) that were smoke days | **22 of 27** |
| Average PM2.5 on smoke days vs other days | 23.0 vs 8.0 µg/m³ |
| Worst smoke episode | Camp Fire, 8–20 Nov 2018: peak 118.5 µg/m³ on 15 Nov |

### 1. Smoke days became about seven times more common

From 2010 to 2016, Santa Clara County averaged **3.3 smoke days a year**. From 2017 to 2024 it
averaged **23.5**. The record was 2020 with **55 smoke days**, 26 of them under a heavy plume.
Big years and quiet years alternate: 2019 had only 4, and 2022–2024 had about a dozen each.

![Smoke days per year](reports/figures/smoke_days_per_year.png)

### 2. Smoke cancelled out a decade of cleaner air

Leave out the smoke days and the county's everyday air got cleaner. The average without smoke fell
from 8.5 µg/m³ in 2010–2016 to 7.6 µg/m³ in 2017–2024, an 11% drop. Cleaner cars, ships and fireplace
rules all contributed.

Smoke took that gain back. It added almost nothing to annual averages before 2017 (0.06 µg/m³ a year)
but about **1.05 µg/m³ a year** after. So the actual average barely moved: 8.5 then 8.6.

In 2018 and 2020, smoke alone pushed the county over EPA's annual standard of 9 µg/m³:

| Year | Annual average | Without smoke | Share added by smoke |
|---|---:|---:|---:|
| 2018 | 10.7 | 8.3 | 23% |
| 2020 | 11.3 | 7.9 | 30% |

![Annual average with and without smoke](reports/figures/annual_mean.png)

### 3. Almost all of the worst days are smoke days

Over 15 years, PM2.5 went above EPA's 24-hour limit (35 µg/m³) on 37 days, and **31 of them were
smoke days**. The other six:

- **Four winter days in 2010–2014**, on still nights when fireplace smoke builds up.
- **Two likely misses by the satellite:** 16 Aug 2015 and 13 Nov 2018. The second is in the middle of
  the Camp Fire smoke, but no plume was drawn that day, perhaps because of cloud.

EPA's official daily Air Quality Index, which covers all pollutants, tells the same story. Of the
county's **27 days rated "Unhealthy" or worse, 22 were smoke days**. Ozone, the summer smog problem,
causes most of the milder "Unhealthy for sensitive groups" days.

![Unhealthy days by year](reports/figures/aqi_categories.png)

### 4. Two pollution seasons

Typical PM2.5 is highest in **winter** (Nov–Jan), when cold, still air traps smoke from fireplaces and
traffic. Wildfire smoke comes in **late summer and fall**: 4 out of 5 smoke days fall between August and
November. November smoke days are the worst of all, averaging 54 µg/m³, mostly because of the Camp
Fire.

![Seasonal pattern](reports/figures/seasonal_pattern.png)

### 5. The worst episodes

| Episode | Smoke days | Average PM2.5 | Peak |
|---|---:|---:|---|
| Camp Fire (Butte County, about 150 miles away), 8–20 Nov 2018 | 12 | 69.5 | 118.5 on 15 Nov |
| Lightning complex fires, 16 Aug – 15 Sep 2020 | 30 | 36.6 | 111.2 on 11 Sep |
| Late Sep – early Oct 2020 | 11 | 30.1 | 78.5 on 2 Oct |
| North Bay (Wine Country) fires, 11–14 Oct 2017 | 4 | 37.3 | 48.4 on 13 Oct |

In 2020 the county had smoke on **30 of 31 days** from mid-August to mid-September. That stretch
included the SCU Lightning Complex, which burned in the hills of eastern Santa Clara County.

### 6. Where smoke hits hardest

The same smoke days look different across the Bay Area. Inland valleys, where air settles, got the most:

- Livermore: 25.7 µg/m³
- San Jose: 24.8–25.9 µg/m³
- Concord: 24.9 µg/m³

The coast and the far south of the county got less:

- San Rafael: 20.9 µg/m³
- Sebastopol: 19.1 µg/m³
- Gilroy: 18.9 µg/m³

![Map of monitors on smoke days](reports/figures/site_map.png)

## How a "smoke day" is defined

A day counts as a **smoke day** only when both of these are true:

1. **Satellite:** a NOAA smoke plume covered at least one of Santa Clara County's three air monitors.
2. **Ground:** the county's PM2.5 was at least **3 µg/m³ above normal** for that month. "Normal" is the
   median for that calendar month over all 15 years.

Neither alone is enough. Smoke plumes often pass high overhead without reaching the ground. And winter
fireplaces push PM2.5 up with no wildfire at all. Requiring both keeps the two apart. The dashboard
has a slider to make the "above normal" rule stricter.

## Limitations

- **Satellites miss smoke under clouds.** Plumes are traced by hand, so their edges are approximate,
  and the count of smoke days is a *minimum*. Two of the days that broke the EPA limit were almost
  certainly missed smoke days (see finding 3).
- **PM2.5 isn't only smoke.** On a smoke day some of the particles still come from traffic and other
  sources. The "added by smoke" numbers subtract a normal day for that month to allow for this.
- **The county value averages the monitors that reported that day.** There are three: San Jose
  (Jackson St), San Jose (Knox Ave, a near-freeway monitor from 2014) and Gilroy.
- **15 years is short.** A few huge fire years (2017, 2018, 2020, 2021) drive the change, so this shows
  a big shift but can't yet say how steady the trend is.
- **2025 isn't included.** EPA hadn't published California's 2025 data when this was downloaded.

## The dashboard

The Streamlit app (`app.py`) is live at **[santa-clara-smoke.streamlit.app](https://santa-clara-smoke.streamlit.app/)**. It has six tabs:

- **Timeline:** zoom into any fire season.
- **Year by year:** smoke days, how much smoke added to each year's average, and days in each Air
  Quality Index category.
- **Seasons:** smoke days by month and year.
- **Map:** every Bay Area monitor during any smoke episode.
- **Worst episodes**
- **Method**

## How to run it

Requires Python 3.11+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

python -m smoke.run      # tables, figures and metrics.json in reports/
streamlit run app.py     # the dashboard, at http://localhost:8501
pytest                   # tests (synthetic data, plus a headless run of the dashboard)
```

The data snapshot is already in `data/`, so everything runs offline. To rebuild it from the source
servers:

```bash
python scripts/download_epa.py     # EPA daily PM2.5 + county AQI, 2010-2024 (~100 MB of zips, cached)
python scripts/download_smoke.py   # NOAA smoke maps for ~1,300 candidate days (~10 minutes)
```

### Hosting it yourself on Streamlit Community Cloud (free)

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with this GitHub account.
2. Click **Create app**, then choose this repository, the `main` branch, and `app.py`.
3. Deploy. The app gets a public `*.streamlit.app` address that can go on a résumé.

## Project layout

```
app.py                       the Streamlit dashboard
scripts/download_epa.py      EPA AQS yearly files -> Bay Area rows; Census county outlines
scripts/download_smoke.py    NOAA HMS smoke shapefiles -> was a plume over the county's monitors?
src/smoke/
    data.py                  cleaning: one value per monitor per day, county averages, AQI categories
    analysis.py              baseline, smoke-day labels, yearly/monthly summaries, episodes, map data
    plots.py                 the six static figures
    run.py                   runs everything and writes reports/
tests/                       pytest suite (synthetic data, fake shapefiles, headless dashboard run)
data/                        the snapshot used here
reports/                     CSV tables, figures and metrics.json
```

See [WALKTHROUGH.md](WALKTHROUGH.md) for a step-by-step explanation of the method.

## Data and credit

- **Air quality:** U.S. Environmental Protection Agency, Air Quality System (AQS), pre-generated daily
  data files ([aqs.epa.gov/aqsweb/airdata](https://aqs.epa.gov/aqsweb/airdata/download_files.html)).
  Parameter 88101 (PM2.5, FRM/FEM) and the daily county AQI. Public domain.
- **Smoke plumes:** NOAA NESDIS Hazard Mapping System Fire and Smoke Product
  ([ospo.noaa.gov](https://www.ospo.noaa.gov/products/land/hms.html)). Public domain.
- **County outlines:** U.S. Census Bureau cartographic boundary files, 2023. Public domain.
- **Map tiles in the dashboard:** © OpenStreetMap contributors, © CARTO.

The data was downloaded in December 2026. The EPA had not yet published California's 2025 data,
so the analysis stops at 2024. This project is not affiliated with or endorsed by any of these
agencies.

Author: Amit Rao
