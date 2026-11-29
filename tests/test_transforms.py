"""Transformations on small synthetic inputs with hand-computed answers."""
import math

import pandas as pd
import pytest

from dashboard import transforms as T
from dashboard.indicators import compute_all


def monthly(values, start="2020-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


# ------------------------------------------------------------------ year over year
def test_yoy_pct_basic():
    s = monthly([100.0] * 12 + [110.0, 99.0])
    yoy = T.yoy_pct(s).dropna()
    assert yoy.round(10).tolist() == [10.0, -1.0]
    assert yoy.index[0] == pd.Timestamp("2021-01-01")


def test_yoy_pct_is_calendar_aligned_across_gaps():
    s = monthly([100.0] * 13 + [130.0]).drop(pd.Timestamp("2020-02-01"))  # Jan 2020-Feb 2021, Feb 2020 missing
    yoy = T.yoy_pct(s)
    assert math.isnan(yoy[pd.Timestamp("2021-02-01")])  # base month missing -> NaN, not a shifted value
    assert yoy[pd.Timestamp("2021-01-01")] == 0.0


def test_yoy_pct_quarterly():
    q = pd.Series([10.0, 20.0, 30.0, 40.0, 12.0], index=pd.to_datetime(
        ["2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31"]))
    assert T.yoy_pct(q).dropna().tolist() == pytest.approx([20.0])


# ------------------------------------------------------------------ rolling totals
def test_rolling_sum_12_months():
    s = monthly(list(range(1, 15)))  # 1..14
    r = T.rolling_sum(s, 12)
    assert r.tolist() == [78.0, 90.0, 102.0]  # 1..12, 2..13, 3..14
    assert r.index[0] == pd.Timestamp("2020-12-01")


def test_rolling_sum_requires_complete_window():
    s = monthly([1.0] * 13).drop(pd.Timestamp("2020-06-01"))
    assert T.rolling_sum(s, 12).empty  # every window contains the gap


def test_rolling_sum_quarterly():
    q = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0], index=pd.date_range("2024-03-31", periods=5, freq="QE"))
    assert T.rolling_sum(q, 4, freq="QE").tolist() == [10.0, 14.0]


def test_moving_average():
    assert T.moving_average(monthly([3.0, 6.0, 9.0, 12.0]), 3).tolist() == [6.0, 9.0]


def test_monthly_average_of_daily():
    d = pd.Series([1.0, 3.0, 10.0], index=pd.to_datetime(["2024-01-01", "2024-01-31", "2024-02-15"]))
    m = T.monthly_average(d)
    assert m.to_dict() == {pd.Timestamp("2024-01-01"): 2.0, pd.Timestamp("2024-02-01"): 10.0}


# ------------------------------------------------------------------ rebasing
def test_rebase_uses_latest_120_months_only():
    s = monthly([1000.0] * 10 + [2.0] * 60 + [4.0] * 60)  # 130 months; first 10 are outside the window
    rb = T.rebase_to_trailing_mean(s)
    window = T.trailing_window(rb)
    assert len(window) == 120 and window.index.min() == pd.Timestamp("2020-11-01")
    assert window.mean() == pytest.approx(100.0)
    assert rb.iloc[-1] == pytest.approx(4.0 / 3.0 * 100)  # mean of window = 3


def test_rebase_with_short_history_uses_all_available():
    s = monthly([2.0, 4.0])
    assert T.rebase_to_trailing_mean(s).tolist() == pytest.approx([200 / 3, 400 / 3])


# ------------------------------------------------------------------ real exchange rate
def test_bilateral_rer_formula():
    e = monthly([500.0, 400.0])
    cr = monthly([100.0, 110.0])
    us = monthly([100.0, 100.0])
    rer = T.bilateral_rer(e, cr, us)
    assert rer.tolist() == pytest.approx([1 / 500, 1.1 / 400])
    assert rer.iloc[1] > rer.iloc[0]  # colón appreciated nominally and CR inflation higher -> stronger real colón


def test_bilateral_rer_drops_months_missing_any_input():
    e, cr = monthly([500.0, 500.0, 500.0]), monthly([100.0, 100.0, 100.0])
    us = monthly([100.0, 100.0, 100.0]).drop(pd.Timestamp("2020-02-01"))  # e.g. BLS Oct 2025 gap
    assert list(T.bilateral_rer(e, cr, us).index) == [pd.Timestamp("2020-01-01"), pd.Timestamp("2020-03-01")]


# ------------------------------------------------------------------ ITCER inversion
def test_invert_index_flips_direction():
    itcer = monthly([80.0, 100.0, 120.0])  # rising = real depreciation (BCCR convention)
    inv = T.invert_index(itcer)
    assert inv.tolist() == pytest.approx([125.0, 100.0, 100 / 1.2])  # mean=100 -> 100/value*100
    assert inv.is_monotonic_decreasing  # now up = stronger colón
    rb = T.rebase_to_trailing_mean(inv)
    assert rb.mean() == pytest.approx(100.0)


# ------------------------------------------------------------------ valuation label
@pytest.mark.parametrize("latest,expected", [
    (106.0, T.OVERVALUED), (105.0, T.NEAR), (100.0, T.NEAR), (95.0, T.NEAR), (94.9, T.UNDERVALUED),
])
def test_valuation_label_band(latest, expected):
    assert T.valuation_label(latest, sd=5.0) == expected


def test_window_std_matches_sample_sd():
    s = monthly([90.0, 110.0, 90.0, 110.0])
    assert T.window_std(s) == pytest.approx(pd.Series([90.0, 110.0, 90.0, 110.0]).std(ddof=1))


def test_change_points():
    s = pd.Series([4.0, 4.0, 3.75, 3.75, 3.5], index=pd.date_range("2025-01-01", periods=5, freq="D"))
    assert T.change_points(s).tolist() == [4.0, 3.75, 3.5]


# ------------------------------------------------------------------ composition
def test_compute_all_isolates_missing_inputs():
    frames = {"tpm": pd.DataFrame({"date": ["2026-11-27"], "value": [2.75], "series_id": "tpm"})}
    out = compute_all(frames)
    assert out["policy_rate"]["latest"] == 2.75
    assert "error" in out["exchange_rate"] and "fx_sell" in out["exchange_rate"]["error"]
