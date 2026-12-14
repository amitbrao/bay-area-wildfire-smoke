"""Download EPA daily PM2.5 and AQI data for the nine Bay Area counties.

Source: EPA Air Quality System (AQS) pre-generated files,
https://aqs.epa.gov/aqsweb/airdata/download_files.html (public domain, no API key).

Each yearly file covers every monitor in the country (about 8 MB zipped). The
zips are cached in data/raw/ (not committed); only the Bay Area rows are kept.

    python scripts/download_epa.py              # 2010-2024
    python scripts/download_epa.py --start 2015 --end 2020
"""

from __future__ import annotations

import argparse
import io
import json
import time
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

BASE = "https://aqs.epa.gov/aqsweb/airdata"
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
USER_AGENT = "bay-area-smoke-analysis/0.1 (student data science project)"

CALIFORNIA = "06"
BAY_AREA = {  # county FIPS code -> name
    "001": "Alameda", "013": "Contra Costa", "041": "Marin", "055": "Napa", "075": "San Francisco",
    "081": "San Mateo", "085": "Santa Clara", "095": "Solano", "097": "Sonoma",
}

PM25_COLUMNS = [
    "State Code", "County Code", "Site Num", "POC", "Latitude", "Longitude", "Sample Duration",
    "Pollutant Standard", "Date Local", "Event Type", "Observation Count", "Observation Percent",
    "Arithmetic Mean", "1st Max Value", "AQI", "Method Code", "Local Site Name", "County Name", "City Name",
]


def fetch(name: str, retries: int = 4) -> bytes:
    """Return the bytes of one EPA zip, using the cached copy if there is one."""
    RAW.mkdir(parents=True, exist_ok=True)
    cached = RAW / name
    if cached.exists():
        return cached.read_bytes()
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(f"{BASE}/{name}", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = resp.read()
            zipfile.ZipFile(io.BytesIO(data)).testzip()  # fail early on a truncated download
            cached.write_bytes(data)
            time.sleep(1)  # be polite to the EPA server
            return data
        except Exception as exc:
            if attempt == retries:
                raise
            print(f"  {name}: {exc}; retrying in {2 ** attempt}s")
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def read_zip(data: bytes, usecols=None) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        (member,) = [n for n in zf.namelist() if n.endswith(".csv")]
        with zf.open(member) as fh:
            return pd.read_csv(fh, dtype=str, usecols=usecols)


def bay_area_pm25(year: int) -> pd.DataFrame:
    df = read_zip(fetch(f"daily_88101_{year}.zip"), usecols=PM25_COLUMNS)
    return df[(df["State Code"] == CALIFORNIA) & df["County Code"].isin(BAY_AREA)]


def bay_area_aqi(year: int) -> pd.DataFrame:
    df = read_zip(fetch(f"daily_aqi_by_county_{year}.zip"))
    return df[(df["State Code"] == CALIFORNIA) & df["County Code"].isin(BAY_AREA)]


def bay_area_counties() -> dict:
    """County outlines (US Census cartographic boundaries, 1:5M) as GeoJSON, for maps."""
    import shapefile  # pyshp

    name = "cb_2023_us_county_5m.zip"
    cached = RAW / name
    if not cached.exists():
        req = urllib.request.Request(f"https://www2.census.gov/geo/tiger/GENZ2023/shp/{name}",
                                     headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as resp:
            cached.write_bytes(resp.read())
    zf = zipfile.ZipFile(cached)
    stem = name[:-4]
    reader = shapefile.Reader(shp=io.BytesIO(zf.read(stem + ".shp")), shx=io.BytesIO(zf.read(stem + ".shx")),
                              dbf=io.BytesIO(zf.read(stem + ".dbf")))
    features = []
    for sr in reader.shapeRecords():
        rec = sr.record.as_dict()
        if rec["STATEFP"] == CALIFORNIA and rec["COUNTYFP"] in BAY_AREA:
            geom = sr.shape.__geo_interface__
            features.append({"type": "Feature", "id": rec["COUNTYFP"],
                             "properties": {"county_code": rec["COUNTYFP"], "county": rec["NAME"]},
                             "geometry": geom})
    if len(features) != len(BAY_AREA):
        raise RuntimeError(f"Expected {len(BAY_AREA)} Bay Area counties, found {len(features)}")
    return {"type": "FeatureCollection", "features": features}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=int, default=2010)
    parser.add_argument("--end", type=int, default=2024)
    args = parser.parse_args()

    pm, aqi = [], []
    for year in range(args.start, args.end + 1):
        pm.append(bay_area_pm25(year))
        aqi.append(bay_area_aqi(year))
        print(f"{year}: {len(pm[-1]):>6,} PM2.5 rows, {len(aqi[-1]):>5,} county AQI rows")

    pm25 = pd.concat(pm, ignore_index=True)
    county_aqi = pd.concat(aqi, ignore_index=True)
    if pm25.empty or county_aqi.empty:
        raise RuntimeError("No Bay Area rows found; did the EPA file format change?")

    DATA.mkdir(exist_ok=True)
    pm25.to_csv(DATA / f"pm25_daily_bay_area_{args.start}_{args.end}.csv.gz", index=False)
    county_aqi.to_csv(DATA / f"aqi_daily_bay_area_{args.start}_{args.end}.csv.gz", index=False)
    counties = bay_area_counties()
    (DATA / "bay_area_counties.geojson").write_text(json.dumps(counties, separators=(",", ":")))
    sites = (pm25["County Code"] + "-" + pm25["Site Num"]).nunique()
    print(f"Saved {len(pm25):,} PM2.5 rows from {sites} monitoring sites, {len(county_aqi):,} county AQI rows "
          f"and {len(counties['features'])} county outlines to {DATA}")


if __name__ == "__main__":
    main()
