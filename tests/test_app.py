"""Smoke test: the app renders every card with a complete metadata footer (offline, from snapshots)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture(scope="module")
def app(monkeypatch_module):
    monkeypatch_module.setenv("DASHBOARD_OFFLINE", "1")
    return AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=120).run()


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def test_no_exceptions(app):
    assert not app.exception, [e.value for e in app.exception]


def test_header_and_status_bar(app):
    text = " ".join(m.value for m in app.markdown)
    assert "Is Costa Rica's economy" in text and "Investor lens" in text
    assert "Data last refreshed" in text
    assert any(b.label == "Refresh data" for b in app.button)


def test_kpi_row(app):
    labels = [m.label for m in app.metric]
    assert labels == ["Colones per US$", "Real exchange rate", "Inflation (YoY)", "Policy rate",
                      "Domestic economy (YoY)", "Arrivals, 12 months", "Political stability"]


def test_all_eight_cards_render(app):
    titles = [s.value for s in app.subheader]
    for n in range(1, 9):
        assert any(t.startswith(f"{n} ·") for t in titles), n
    assert not app.error, [e.value for e in app.error]


def test_every_card_has_complete_footer(app):
    footers = [c.value for c in app.caption if "**Source, units, frequency:**" in c.value]
    assert len(footers) >= 9  # card 1 has two footers (panel A and panel B)
    for f in footers:
        assert "latest observation" in f and "**Transformation:**" in f and "](http" in f
    assert any("**Quotation:** Colones per US dollar" in f for f in footers)
    whys = [m.value for m in app.markdown if m.value.startswith("**Why it matters for a tourist-rental investor:**")]
    assert len(whys) == 8


def test_snapshot_mode_shows_fallback_warnings(app):
    # Offline mode serves snapshots, so every card warns and names the snapshot date.
    assert app.warning and all("snapshot from" in w.value for w in app.warning)
