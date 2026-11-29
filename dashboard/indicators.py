"""Compose transformations into what each dashboard card and KPI displays.

`compute_all(frames)` takes {series_id: tidy DataFrame} and returns {card_id: dict}.
A card whose inputs are missing gets {"error": "..."} instead of raising, so one failed
source never takes down the whole dashboard.
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

from . import transforms as T

Frames = dict[str, pd.DataFrame]


def _need(S: dict[str, pd.Series], *ids: str) -> None:
    missing = [i for i in ids if i not in S or S[i].dropna().empty]
    if missing:
        raise KeyError(f"missing data for {', '.join(missing)}")


def _max_abs_diff(a: pd.Series, b: pd.Series, start: str) -> float:
    d = pd.concat([a, b], axis=1, sort=True).dropna()
    d = d[d.index >= start]
    return float((d.iloc[:, 0] - d.iloc[:, 1]).abs().max()) if len(d) else float("nan")


def exchange_rate(S) -> dict:
    _need(S, "fx_sell", "cpi_cr", "cpi_us", "itcer")
    fx = S["fx_sell"].dropna()
    fx_m = T.monthly_average(fx)
    rer = T.bilateral_rer(fx_m, S["cpi_cr"], S["cpi_us"])
    rer_rb = T.rebase_to_trailing_mean(rer)
    sd = T.window_std(rer_rb)
    itcer_inv = T.rebase_to_trailing_mean(T.invert_index(S["itcer"]))
    window = T.trailing_window(rer_rb)
    latest = float(rer_rb.iloc[-1])
    return {
        "nominal": fx,
        "nominal_latest": float(fx.iloc[-1]),
        "nominal_date": fx.index[-1],
        "fx_monthly": fx_m,
        "rer": rer,
        "rer_rebased": rer_rb,
        "itcer_inverted_rebased": itcer_inv,
        "band_sd": sd,
        "rer_latest": latest,
        "rer_deviation_pct": latest - 100.0,
        "rer_label": T.valuation_label(latest, sd),
        "rer_date": rer_rb.index[-1],
        "window_start": window.index.min(),
        "window_end": window.index.max(),
        "window_obs": int(len(window)),
        "itcer_date": itcer_inv.index[-1],
    }


def inflation(S) -> dict:
    _need(S, "cpi_cr")
    yoy = T.yoy_pct(S["cpi_cr"]).dropna()
    out = {"yoy": yoy, "latest": float(yoy.iloc[-1]), "date": yoy.index[-1], "target_low": 2.0, "target_high": 4.0}
    if "cpi_cr_yoy_official" in S:
        out["max_abs_diff_vs_official"] = _max_abs_diff(yoy, S["cpi_cr_yoy_official"], "2015-01-01")
    return out


def policy_rate(S) -> dict:
    _need(S, "tpm")
    s = S["tpm"].dropna()
    changes = T.change_points(s)
    return {"rate": s, "changes": changes.iloc[1:], "latest": float(s.iloc[-1]), "date": s.index[-1],
            "since": changes.index[-1]}


def activity(S) -> dict:
    _need(S, "imae_total", "imae_rd")
    total, rd = T.yoy_pct(S["imae_total"]).dropna(), T.yoy_pct(S["imae_rd"]).dropna()
    out = {"total_yoy": total, "rd_yoy": rd, "total_latest": float(total.iloc[-1]),
           "rd_latest": float(rd.iloc[-1]), "date": rd.index[-1]}
    for key, off in [("total", "imae_total_yoy_official"), ("rd", "imae_rd_yoy_official")]:
        if off in S:
            out[f"{key}_max_abs_diff_vs_official"] = _max_abs_diff(out[f"{key}_yoy"], S[off], "2015-01-01")
    return out


def arrivals(S) -> dict:
    _need(S, "arrivals_total", "arrivals_us")
    tot, us = S["arrivals_total"].dropna(), S["arrivals_us"].dropna()
    tot12, us12 = T.rolling_sum(tot, 12), T.rolling_sum(us, 12)
    month_yoy = T.yoy_pct(tot).dropna()
    r12_yoy = T.yoy_pct(tot12).dropna()
    return {
        "total_12m": tot12,
        "us_12m": us12,
        "latest_month": tot.index[-1],
        "latest_month_value": float(tot.iloc[-1]),
        "latest_month_yoy": float(month_yoy.iloc[-1]),
        "total_12m_latest": float(tot12.iloc[-1]),
        "total_12m_yoy": float(r12_yoy.iloc[-1]),
        "us_share_12m": float(us12.iloc[-1] / tot12.iloc[-1] * 100.0),
        "date": tot12.index[-1],
    }


def travel(S) -> dict:
    _need(S, "travel_credits")
    q = S["travel_credits"].dropna()
    r4 = T.rolling_sum(q, 4, freq="QE")
    r4_yoy = T.yoy_pct(r4).dropna()
    return {"quarterly": q, "rolling_4q": r4, "rolling_4q_yoy": r4_yoy, "latest": float(r4.iloc[-1]),
            "latest_yoy": float(r4_yoy.iloc[-1]), "date": r4.index[-1]}


def lodging(S) -> dict:
    _need(S, "lodging")
    yoy = T.yoy_pct(S["lodging"]).dropna()
    ma3 = T.moving_average(yoy, 3)
    out = {"yoy": yoy, "yoy_ma3": ma3, "latest": float(yoy.iloc[-1]), "latest_ma3": float(ma3.iloc[-1]),
           "date": yoy.index[-1]}
    if "lodging_yoy_official" in S:
        out["max_abs_diff_vs_official"] = _max_abs_diff(yoy, S["lodging_yoy_official"], "2015-01-01")
    return out


def stability(S) -> dict:
    _need(S, "wgi_pv_cri")
    lines = {k: S[k].dropna() for k in ("wgi_pv_cri", "wgi_pv_pan", "wgi_pv_mex") if k in S}
    cr = lines["wgi_pv_cri"]
    return {"lines": lines, "latest": float(cr.iloc[-1]), "date": cr.index[-1]}


CARDS: dict[str, Callable[[dict], dict]] = {
    "exchange_rate": exchange_rate,
    "inflation": inflation,
    "policy_rate": policy_rate,
    "activity": activity,
    "arrivals": arrivals,
    "travel": travel,
    "lodging": lodging,
    "stability": stability,
}


def compute_all(frames: Frames) -> dict[str, dict]:
    S = {sid: T.as_series(df) for sid, df in frames.items() if df is not None and len(df)}
    out = {}
    for card, fn in CARDS.items():
        try:
            out[card] = fn(S)
        except (KeyError, IndexError) as exc:
            out[card] = {"error": str(exc).strip("'\"")}
    return out
