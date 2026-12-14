"""Check NOAA satellite smoke maps for the days Santa Clara County's air was dirtier than normal.

NOAA's Hazard Mapping System (HMS) publishes one shapefile per day with the
smoke plumes analysts traced on satellite images, each marked Light, Medium or
Heavy. Source: https://www.ospo.noaa.gov/products/land/hms.html (public domain).

Only "candidate" days are checked: days when PM2.5 was at least 3 ug/m3 above
normal for the month (about 1,300 of 5,479 days). Smoke cannot have made the
air worse on the other days, so there is no need to download them.

Writes data/hms_smoke_santa_clara.csv with one row per checked day.
Needs data/pm25_daily_bay_area_2010_2024.csv.gz (run download_epa.py first).
"""

from __future__ import annotations

import io
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd
import shapefile
from shapely.geometry import Point, Polygon

from smoke.analysis import candidate_days
from smoke.data import SANTA_CLARA, county_daily, load_pm25

BASE = "https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/Shapefile"
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CACHE = DATA / "raw" / "hms"
USER_AGENT = "bay-area-smoke-analysis/0.1 (student data science project)"
DENSITY_RANK = {"": 0, "Light": 1, "Medium": 2, "Heavy": 3}


def fetch(day: pd.Timestamp, retries: int = 4) -> bytes | None:
    """The day's HMS zip, or None if NOAA has no file for that day."""
    name = f"hms_smoke{day:%Y%m%d}.zip"
    cached = CACHE / name
    if cached.exists():
        return cached.read_bytes()
    url = f"{BASE}/{day:%Y}/{day:%m}/{name}"
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            zipfile.ZipFile(io.BytesIO(data)).testzip()
            CACHE.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(data)
            time.sleep(0.3)  # be polite to NOAA's server
            return data
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            err = exc
        except Exception as exc:  # network hiccup: wait and retry
            err = exc
        if attempt == retries:
            raise err
        time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def plumes(data: bytes) -> list[tuple[Polygon, str]]:
    """Every smoke plume in one daily file as (polygon, density)."""
    zf = zipfile.ZipFile(io.BytesIO(data))
    (shp,) = [n for n in zf.namelist() if n.lower().endswith(".shp")]
    stem = shp[:-4]
    reader = shapefile.Reader(shp=io.BytesIO(zf.read(stem + ".shp")),
                              shx=io.BytesIO(zf.read(stem + ".shx")),
                              dbf=io.BytesIO(zf.read(stem + ".dbf")))
    fields = [f[0] for f in reader.fields[1:]]
    out = []
    for shape, record in zip(reader.shapes(), reader.records()):
        density = str(dict(zip(fields, record)).get("Density", "") or "").strip().title()
        # Each ring is treated as its own plume outline; HMS plumes have no holes.
        bounds = list(shape.parts) + [len(shape.points)]
        for a, b in zip(bounds, bounds[1:]):
            ring = shape.points[a:b]
            if len(ring) >= 3:
                out.append((Polygon(ring), density))
    return out


def smoke_over(points: list[Point], day_plumes: list[tuple[Polygon, str]]) -> tuple[bool, str, int]:
    """Was any monitor under a plume? Returns (overhead, densest plume, number of plumes overhead)."""
    over = [density for poly, density in day_plumes if any(poly.contains(p) for p in points)]
    densest = max(over, key=lambda d: DENSITY_RANK.get(d, 0), default="")
    return bool(over), densest, len(over)


def main() -> None:
    sites = load_pm25(DATA / "pm25_daily_bay_area_2010_2024.csv.gz")
    monitors = sites[sites["county_code"] == SANTA_CLARA].groupby("site_id")[["lon", "lat"]].mean()
    points = [Point(lon, lat) for lon, lat in monitors.itertuples(index=False)]
    days = candidate_days(county_daily(sites))
    print(f"Checking {len(days):,} candidate days against NOAA smoke maps "
          f"({len(points)} Santa Clara County monitors)")

    rows = []
    for i, day in enumerate(days, 1):
        data = fetch(day)
        if data is None:
            rows.append({"date": day.date(), "smoke_overhead": pd.NA, "density": "", "plumes": 0, "status": "no file"})
        else:
            overhead, density, n = smoke_over(points, plumes(data))
            rows.append({"date": day.date(), "smoke_overhead": overhead, "density": density, "plumes": n, "status": "ok"})
        if i % 100 == 0 or i == len(days):
            print(f"  {i:,} / {len(days):,}")

    out = pd.DataFrame(rows)
    out.to_csv(DATA / "hms_smoke_santa_clara.csv", index=False)
    ok = out[out["status"] == "ok"]
    print(f"Smoke overhead on {int(ok['smoke_overhead'].sum()):,} of {len(ok):,} checked days; "
          f"{(out['status'] != 'ok').sum()} days had no NOAA file")


if __name__ == "__main__":
    main()
