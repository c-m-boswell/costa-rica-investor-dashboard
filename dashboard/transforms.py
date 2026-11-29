"""Pure transformation functions. All take/return pandas Series indexed by date.

Conventions: monthly dates are the first of the month; quarterly dates are quarter-end.
Calendar offsets (not row shifts) are used, so a missing observation never shifts a
comparison onto the wrong period.
"""
from __future__ import annotations

import pandas as pd

WINDOW_MONTHS = 120  # 10-year window for the real-exchange-rate valuation


def as_series(df: pd.DataFrame) -> pd.Series:
    """Tidy frame (date, value, ...) -> float Series indexed by date."""
    s = df.set_index(pd.to_datetime(df["date"]))["value"].astype(float).sort_index()
    s.index.name = "date"
    return s[~s.index.duplicated(keep="last")]


def yoy_pct(s: pd.Series, months: int = 12) -> pd.Series:
    """Percent change versus the same period `months` earlier (calendar-aligned)."""
    prior = s.reindex(s.index - pd.DateOffset(months=months))
    prior.index = s.index
    return (s / prior - 1.0) * 100.0


def _regular(s: pd.Series, freq: str) -> pd.Series:
    """Reindex to a complete calendar grid so that missing periods become NaN."""
    if s.empty:
        return s
    grid = pd.date_range(s.index.min(), s.index.max(), freq=freq)
    return s.reindex(grid).rename_axis("date")


def rolling_sum(s: pd.Series, periods: int, freq: str = "MS") -> pd.Series:
    """Sum of the last `periods` periods; NaN unless every period in the window is present."""
    return _regular(s, freq).rolling(periods, min_periods=periods).sum().dropna()


def moving_average(s: pd.Series, periods: int = 3, freq: str = "MS") -> pd.Series:
    return _regular(s, freq).rolling(periods, min_periods=periods).mean().dropna()


def monthly_average(daily: pd.Series) -> pd.Series:
    """Calendar-month mean of a daily series, dated the first of the month."""
    out = daily.groupby(daily.index.to_period("M")).mean()
    out.index = out.index.to_timestamp()
    out.index.name = "date"
    return out


def bilateral_rer(fx_monthly: pd.Series, cpi_cr: pd.Series, cpi_us: pd.Series) -> pd.Series:
    """RER_t = (CPI_CR_t / CPI_US_t) / E_t, E in colones per US$.

    Higher = stronger colón in real terms (Costa Rica dearer for dollar earners).
    Defined only where all three inputs exist.
    """
    df = pd.concat({"e": fx_monthly, "cr": cpi_cr, "us": cpi_us}, axis=1, sort=True).dropna()
    return (df["cr"] / df["us"]) / df["e"]


def trailing_window(s: pd.Series, months: int = WINDOW_MONTHS) -> pd.Series:
    """Observations in the latest `months` calendar months (ending at the last observation)."""
    s = s.dropna()
    if s.empty:
        return s
    start = s.index.max() - pd.DateOffset(months=months - 1)
    return s[s.index >= start]


def rebase_to_trailing_mean(s: pd.Series, months: int = WINDOW_MONTHS) -> pd.Series:
    """Scale so that the mean over the latest `months` months equals 100."""
    return s / trailing_window(s, months).mean() * 100.0


def invert_index(s: pd.Series, months: int = WINDOW_MONTHS) -> pd.Series:
    """Flip direction: mean / value x 100 (mean over the trailing window).

    Used for the BCCR ITCER, where an increase means real depreciation, so that the
    result reads "up = stronger colón" like the bilateral RER.
    """
    return trailing_window(s, months).mean() / s * 100.0


def window_std(rebased: pd.Series, months: int = WINDOW_MONTHS) -> float:
    """Sample standard deviation of a rebased series over the trailing window."""
    return float(trailing_window(rebased, months).std(ddof=1))


OVERVALUED = "Overvalued vs. 10-year average"
UNDERVALUED = "Undervalued vs. 10-year average"
NEAR = "Near 10-year average"


def valuation_label(latest: float, sd: float, center: float = 100.0) -> str:
    """Label the latest rebased value against a ±1 SD band around 100."""
    if latest > center + sd:
        return OVERVALUED
    if latest < center - sd:
        return UNDERVALUED
    return NEAR


def change_points(s: pd.Series) -> pd.Series:
    """Observations where the value differs from the previous one (first obs included)."""
    s = s.dropna()
    return s[s.ne(s.shift())]
