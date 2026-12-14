"""Run the Streamlit dashboard headlessly on the real data and check it renders without errors."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

needs_data = pytest.mark.skipif(not (ROOT / "data" / "hms_smoke_santa_clara.csv").exists(),
                                reason="data snapshot not present")


@needs_data
def test_dashboard_renders():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
    assert at.title[0].value.startswith("🔥")
    assert len(at.metric) == 4
    assert len(at.tabs) == 6


@needs_data
def test_dashboard_threshold_slider_reduces_smoke_days():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    before = int(at.metric[0].value.replace(",", ""))
    at.sidebar.slider[1].set_value(12.0).run()
    assert not at.exception
    assert int(at.metric[0].value.replace(",", "")) < before
