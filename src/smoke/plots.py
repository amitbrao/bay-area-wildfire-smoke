"""Static figures for the README (the interactive versions live in app.py)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from shapely.geometry import shape  # noqa: E402

from .data import AQI_ORDER  # noqa: E402

SMOKE = "#d9480f"      # orange-red for smoke
HEAVY = "#7a1f05"
CLEAN = "#8a8f98"      # grey for ordinary days
BASE = "#4a6fa5"       # blue for the no-smoke baseline
# EPA's official AQI colours (green, yellow, orange, red, purple, maroon).
AQI_COLORS = ["#00e400", "#ffff00", "#ff7e00", "#ff0000", "#8f3f97", "#7e0023"]

EVENTS = {  # well-known fires, for labels on the timeline (placed at the worst day nearby)
    "2017-10-13": "North Bay fires",
    "2018-11-15": "Camp Fire",
    "2020-09-01": "Lightning complex fires",
}


def _style(ax):
    ax.spines[["top", "right"]].set_visible(False)


def _save(fig, path: Path) -> None:
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def timeline(d: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 4.2))
    smoke = d[d["smoke_day"]]
    ax.plot(d["date"], d["pm25"], color=CLEAN, lw=0.5, label="Daily PM2.5")
    ax.scatter(smoke["date"], smoke["pm25"], s=9, color=SMOKE, zorder=3, label="Wildfire smoke day")
    ax.axhline(35.4, color="#333", lw=0.8, ls="--")
    ax.text(d["date"].min(), 37, "EPA 24-hour standard (35 µg/m³)", fontsize=8, va="bottom")
    for day, label in EVENTS.items():
        near = d[(d["date"] - pd.Timestamp(day)).abs() <= pd.Timedelta(days=14)].dropna(subset=["pm25"])
        if not near.empty:
            peak = near.loc[near["pm25"].idxmax()]
            ax.annotate(label, (peak["date"], peak["pm25"]), xytext=(8, 0),
                        textcoords="offset points", fontsize=8, va="center")
    ax.set_ylabel("PM2.5 (µg/m³, daily mean)")
    ax.set_title("Santa Clara County daily fine-particle pollution, 2010–2024")
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    ax.set_xlim(d["date"].min(), d["date"].max())
    ax.set_ylim(0, None)
    _style(ax)
    _save(fig, path)


def smoke_days_per_year(y: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 4))
    other = y["smoke_days"] - y["heavy_smoke_days"]
    ax.bar(y["year"], other, color=SMOKE, label="Light or medium plume overhead")
    ax.bar(y["year"], y["heavy_smoke_days"], bottom=other, color=HEAVY, label="Heavy plume overhead")
    for x, total in zip(y["year"], y["smoke_days"]):
        ax.text(x, total + 0.4, str(int(total)), ha="center", fontsize=8)
    ax.set_xticks(y["year"])
    ax.tick_params(axis="x", labelsize=8)
    ax.set_ylabel("Days")
    ax.set_title("Wildfire smoke days in Santa Clara County")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    _style(ax)
    _save(fig, path)


def annual_mean(y: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(y["year"], y["annual_mean_without_smoke"], color=BASE, label="Annual average without smoke days")
    ax.bar(y["year"], y["smoke_added"], bottom=y["annual_mean_without_smoke"], color=SMOKE,
           label="Added by wildfire smoke")
    ax.axhline(9.0, color="#333", lw=0.8, ls="--")
    ax.text(y["year"].min() - 0.4, 9.15, "EPA annual standard (9 µg/m³, set in 2024)", fontsize=8, va="bottom")
    ax.set_xticks(y["year"])
    ax.tick_params(axis="x", labelsize=8)
    ax.set_ylabel("PM2.5 (µg/m³)")
    ax.set_title("How much wildfire smoke added to each year's average")
    ax.legend(frameon=False, fontsize=9, loc="upper left", bbox_to_anchor=(0, 1.0))
    ax.set_ylim(0, max(12.5, (y["annual_mean"].max()) * 1.25))
    _style(ax)
    _save(fig, path)


def seasonal(m: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(m["month"], m["smoke_days_per_year"], color=SMOKE, label="Smoke days per year (left)")
    ax.set_ylabel("Smoke days per year")
    ax.set_xticks(m["month"], m["month_name"])
    ax2 = ax.twinx()
    ax2.plot(m["month"], m["median_pm25"], color=BASE, marker="o", label="Typical PM2.5, median (right)")
    ax2.set_ylabel("Median PM2.5 (µg/m³)")
    ax2.set_ylim(0, m["median_pm25"].max() * 1.4)
    ax.set_title("Two pollution seasons: winter wood smoke and fall wildfire smoke")
    lines = ax.get_legend_handles_labels()
    lines2 = ax2.get_legend_handles_labels()
    ax.legend(lines[0] + lines2[0], lines[1] + lines2[1], frameon=False, fontsize=9, loc="upper left")
    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)
    _save(fig, path)


def aqi_categories(cats: pd.DataFrame, path: Path) -> None:
    """Days at "Unhealthy for sensitive groups" or worse, by year and category."""
    bad = cats[AQI_ORDER[2:]]
    fig, ax = plt.subplots(figsize=(8, 4))
    bottom = np.zeros(len(bad))
    for name, color in zip(AQI_ORDER[2:], AQI_COLORS[2:]):
        if bad[name].sum() == 0:
            continue
        ax.bar(bad.index, bad[name], bottom=bottom, color=color, label=name.capitalize(), edgecolor="white", lw=0.3)
        bottom += bad[name].values
    for x, total in zip(bad.index, bottom):
        ax.text(x, total + 0.2, str(int(total)), ha="center", fontsize=8)
    ax.set_xticks(bad.index)
    ax.tick_params(axis="x", labelsize=8)
    ax.set_ylabel("Days")
    ax.set_title("Days with unhealthy fine-particle pollution (EPA Air Quality Index)")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    _style(ax)
    _save(fig, path)


def _county_outlines(ax, geojson_path: Path) -> None:
    geo = json.loads(Path(geojson_path).read_text())
    polys = []
    for feature in geo["features"]:
        geom = feature["geometry"]
        shapes = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for polygon in shapes:
            polys.append(np.asarray(polygon[0]))
    ax.add_collection(PolyCollection(polys, facecolor="#f2f2f2", edgecolor="#b0b0b0", lw=0.6, zorder=0))
    for feature in geo["features"]:
        # A point guaranteed to sit inside the county, away from the edges where monitors cluster.
        spot = shape(feature["geometry"]).buffer(-0.04).representative_point()
        ax.text(spot.x, spot.y - 0.08, feature["properties"]["county"], fontsize=7, color="#999",
                ha="center", zorder=1)


def site_map(sites: pd.DataFrame, geojson_path: Path, path: Path, min_coverage: float = 75) -> None:
    s = sites[sites["smoke_day_coverage_pct"] >= min_coverage].dropna(subset=["mean_pm25_smoke_days"])
    fig, ax = plt.subplots(figsize=(7, 7.5))
    _county_outlines(ax, geojson_path)
    values = s["mean_pm25_smoke_days"]
    sc = ax.scatter(s["lon"], s["lat"], c=values, cmap="YlOrRd", s=110, edgecolor="#333", lw=0.6, zorder=3,
                    vmin=np.floor(values.min()) - 2, vmax=np.ceil(values.max()))
    # Label the dirtiest and cleanest monitors; the two San Jose monitors sit almost on top of each other.
    shown = pd.concat([s.nlargest(3, "mean_pm25_smoke_days"), s.nsmallest(3, "mean_pm25_smoke_days")])
    for _, r in shown.drop_duplicates("site_id").iterrows():
        dx = -8 if r["site_name"] in {"San Jose - Jackson", "San Rafael"} else 8
        ax.annotate(f"{r['city']} {r['mean_pm25_smoke_days']:.0f}", (r["lon"], r["lat"]), xytext=(dx, 0),
                    textcoords="offset points", fontsize=7.5, va="center", ha="right" if dx < 0 else "left",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8), zorder=4)
    fig.colorbar(sc, ax=ax, shrink=0.6, label="Average PM2.5 on smoke days (µg/m³)")
    ax.set_title(f"Bay Area monitors on Santa Clara County smoke days\n(monitors that measured at least {min_coverage:.0f}% of them)", fontsize=11)
    ax.set_aspect(1 / np.cos(np.deg2rad(37.8)))
    ax.set_xlim(-123.2, -121.2)
    ax.set_ylim(36.9, 38.9)
    ax.set_axis_off()
    _save(fig, path)
