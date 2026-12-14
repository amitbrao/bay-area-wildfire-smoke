# Walkthrough

This explains the project one step at a time, with why each choice was made. Each section ends with
something to run or change. Run the commands from the project folder, with the virtual environment
active (see the README).

## 1. Two kinds of evidence

The question is how much **wildfire smoke** changed the air. That needs two things:

- **What people breathed.** EPA's Air Quality System (AQS) has the daily average of fine particles
  (PM2.5) at every regulatory monitor. These are the official numbers used to enforce the Clean Air Act.
- **Whether the dirt was smoke.** PM2.5 also comes from traffic, fireplaces and industry. NOAA's Hazard
  Mapping System (HMS) publishes a daily map of the smoke plumes analysts trace on satellite images.

Neither is enough alone. Plumes often pass a mile or more overhead without reaching the ground. And on a
still winter night, fireplaces push PM2.5 up with no wildfire anywhere. So a **smoke day** needs both: a
plume over the county *and* PM2.5 clearly above normal.

## 2. Getting the EPA data

`scripts/download_epa.py` downloads one zip per year (about 8 MB each, the whole country) and keeps only
the nine Bay Area counties. The zips are cached in `data/raw/`, which isn't committed, so a rerun is
instant.

Two details matter when cleaning (`src/smoke/data.py`):

- **Each day appears twice per monitor.** One row is the 24-hour average and one summarizes the hourly
  readings. Keeping both would double-count, so only the 24-hour rows are kept.
- **"Exceptional events".** When an agency flags a day as affected by something outside its control
  (often wildfire smoke), EPA publishes the day twice: once with the event data and once without it
  ("Excluded"). For this question we want the smoke *in*, so the "Excluded" copies are dropped.

The EPA had not published California's 2025 data when this was downloaded, so the analysis stops at 2024.

**Try it:**

```python
from smoke.data import load_pm25, county_daily
sites = load_pm25("data/pm25_daily_bay_area_2010_2024.csv.gz")
sites.groupby(["site_name", "city"])["date"].agg(["min", "max"])
```

## 3. What counts as "normal"?

`analysis.add_baseline` finds the typical PM2.5 for each calendar month: the **median** over all 15
years. The median is used instead of the mean because smoke days are rare, extreme outliers. A handful
of 150 µg/m³ days pulls a September average way up but barely moves the median.

The `excess` column is how far each day sits above that normal. Only days at least 3 µg/m³ above normal
are checked against the satellite maps, because smoke cannot have made a cleaner-than-usual day worse.
That cuts the number of NOAA files to download from about 5,500 to about 1,300.

**Try it:** open `reports/monthly_pattern.csv` and look at `median_pm25`. January is the dirtiest
"normal" month. Why? (See section 6.)

## 4. Reading satellite smoke maps

`scripts/download_smoke.py` downloads each day's NOAA shapefile and asks a geometry question: does any
smoke polygon contain one of Santa Clara County's three monitors? It uses `pyshp` to read the shapefile
and `shapely` for the point-in-polygon test. Each plume is labelled Light, Medium or Heavy, and the
densest plume overhead is kept.

**Try it:** `pytest tests/test_download.py -v`. These tests build small fake shapefiles in memory to
check the logic without touching the network.

## 5. How much did smoke add?

`analysis.yearly_summary` answers the headline question with a simple counterfactual. It takes each
year's real average, then recomputes it as if every smoke day had been an ordinary day for its month
(replacing it with the baseline). The difference is **how much smoke added** to that year's average.

This is a *lower bound* in one sense, since smoke on days that weren't flagged is not counted. And it's
an *upper bound* in another, since some of the extra PM2.5 on a smoke day may have come from other
sources. The baseline approach is a common, transparent way to separate the two.

**Try it:** in the dashboard, move the "How far above normal" slider from 3 to 10. The number of smoke
days drops a lot, but the share of PM2.5 added by smoke drops much less. Most of smoke's effect comes
from a few very bad days.

## 6. Two pollution seasons

The seasonal chart shows two different problems:

- **Winter (Nov–Jan):** higher *typical* PM2.5. Cold, still air (temperature inversions) traps smoke
  from fireplaces and exhaust near the ground. That's why the Bay Area has "Spare the Air" no-burn days.
- **Late summer and fall (Aug–Nov):** rare but extreme wildfire smoke days.

Keeping these apart is exactly why the satellite check is needed.

## 7. The dashboard

`app.py` is a Streamlit app. Streamlit turns a Python script into a web page and reruns it whenever you
move a control. `@st.cache_data` keeps the data in memory between reruns, so only the cheap steps repeat.
The charts are Plotly, so you can hover, zoom and pan. The map uses free OpenStreetMap-based tiles, so no
API key is needed.

**Try it:** `streamlit run app.py`, then change the year range and pick a single episode on the Map tab.

## 8. Tests

The tests use **synthetic** data shaped like the real EPA files, with smoke planted on known dates. They
check that:

- cleaning drops the duplicate rows
- the AQI categories match EPA's breakpoints exactly
- a plume over clean air does *not* count as a smoke day
- the "smoke added" number matches a hand calculation

`tests/test_app.py` also runs the real dashboard headlessly and checks that the slider changes the
results.

**Try it:** in `analysis.label_smoke_days`, change `&` to `|` (plume *or* dirty air) and run `pytest`.
The test that a plume over clean air isn't a smoke day fails, which is the point of that test.

## 9. Reading the results honestly

- **Satellites miss smoke under clouds.** Analysts can't trace what they can't see, so some smoky days
  may be missed.
- **Plume edges are hand-drawn and approximate.** A monitor near the edge of a plume could be counted
  either way.
- **PM2.5 monitors measure all fine particles, not only smoke.** On a smoke day, part of the PM2.5 still
  comes from other sources.
- **The county value averages two or three monitors.** One monitor (San Jose, Knox Ave) only started in
  2014, and it sits next to a busy road.
- **15 years is a short record.** A few huge fire years (2017, 2018, 2020) dominate, so it's too early to
  call this a steady trend rather than a run of bad luck.
