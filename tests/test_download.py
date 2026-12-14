"""The download scripts, tested without touching the network."""

import importlib.util
import io
import urllib.error
import zipfile
from pathlib import Path

import pandas as pd
import pytest
import shapefile
from shapely.geometry import Point

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


download_smoke = load_script("download_smoke")
download_epa = load_script("download_epa")


def hms_zip(plumes, stem="hms_smoke20200909"):
    """Build a NOAA-style daily smoke shapefile in memory."""
    shp, shx, dbf = io.BytesIO(), io.BytesIO(), io.BytesIO()
    w = shapefile.Writer(shp=shp, shx=shx, dbf=dbf, shapeType=shapefile.POLYGON)
    for field in ["Satellite", "Start", "End", "Density"]:
        w.field(field, "C", 20)
    for ring, density in plumes:
        w.poly([ring])
        w.record("GOES-WEST", "2020253 1700", "2020253 2300", density)
    w.close()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr(stem + ".shp", shp.getvalue())
        zf.writestr(stem + ".shx", shx.getvalue())
        zf.writestr(stem + ".dbf", dbf.getvalue())
    return out.getvalue()


def square(x0, y0, size):
    return [[x0, y0], [x0, y0 + size], [x0 + size, y0 + size], [x0 + size, y0], [x0, y0]]


SAN_JOSE = [Point(-121.895, 37.349)]


def test_plume_over_monitor_reports_densest():
    data = hms_zip([(square(-123, 36, 3), "Light"), (square(-122.5, 37, 1), "Heavy"), (square(-110, 40, 1), "Heavy")])
    overhead, density, n = download_smoke.smoke_over(SAN_JOSE, download_smoke.plumes(data))
    assert overhead and density == "Heavy" and n == 2


def test_no_plume_overhead():
    data = hms_zip([(square(-110, 40, 1), "Medium")])
    assert download_smoke.smoke_over(SAN_JOSE, download_smoke.plumes(data)) == (False, "", 0)


def test_missing_noaa_day_returns_none(monkeypatch, tmp_path):
    monkeypatch.setattr(download_smoke, "CACHE", tmp_path)

    def not_found(*args, **kwargs):
        raise urllib.error.HTTPError("url", 404, "Not Found", {}, None)

    monkeypatch.setattr(download_smoke.urllib.request, "urlopen", not_found)
    assert download_smoke.fetch(pd.Timestamp("2011-02-28")) is None


def epa_zip(rows):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr("daily_88101_2020.csv", pd.DataFrame(rows).to_csv(index=False))
    return out.getvalue()


def test_epa_download_keeps_only_bay_area(monkeypatch):
    base = {c: "x" for c in download_epa.PM25_COLUMNS}
    rows = [base | {"State Code": "06", "County Code": "085"},   # Santa Clara: keep
            base | {"State Code": "06", "County Code": "037"},   # Los Angeles: drop
            base | {"State Code": "32", "County Code": "085"}]   # Nevada's county 085: drop
    monkeypatch.setattr(download_epa, "fetch", lambda name: epa_zip(rows))
    out = download_epa.bay_area_pm25(2020)
    assert len(out) == 1 and out.iloc[0]["County Code"] == "085"
