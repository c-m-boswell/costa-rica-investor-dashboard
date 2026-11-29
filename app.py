"""Costa Rica Economic Dashboard for a Tourist-Rental Property Investor (Streamlit)."""
from __future__ import annotations

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pandas as pd
import streamlit as st
from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx

from dashboard import charts as G
from dashboard import config as C
from dashboard.cards import (CARD_SERIES, DATE_CONVENTIONS, GUIDING_QUESTION, INVESTOR_LENS, TRANSFORMATION,
                             WHY)
from dashboard.data import FAILED, OK, SNAPSHOT, SeriesResult, load_job
from dashboard.fetchers import run_job
from dashboard.indicators import compute_all
from dashboard.storage import now_utc

st.set_page_config(page_title="Costa Rica Investor Dashboard", page_icon="🌴", layout="wide")

STATUS_LABEL = {OK: "OK", SNAPSHOT: "Using snapshot", FAILED: "Failed"}
# DASHBOARD_OFFLINE=1 serves the committed snapshots only (used by the tests; no network).
LIVE = os.environ.get("DASHBOARD_OFFLINE") != "1"


# ------------------------------------------------------------------ data loading
@st.cache_data(ttl=24 * 3600, show_spinner=False)
def _fetch_job_cached(job_id: str):
    """Live fetch of one job, cached 24 h. Exceptions are not cached, so failures retry next run."""
    frames, extra = run_job(job_id)
    return frames, {**extra, "fetched_at": now_utc()}


def load_data() -> dict[str, SeriesResult]:
    ctx = get_script_run_ctx()

    def work(job_id: str):
        add_script_run_ctx(threading.current_thread(), ctx)
        return load_job(job_id, live=LIVE, runner=_fetch_job_cached)

    results: dict[str, SeriesResult] = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for r in pool.map(work, list(C.jobs())):
            results.update(r)
    return results


# ------------------------------------------------------------------ formatting helpers
def fmt_date(ts, freq: str) -> str:
    if ts is None or pd.isna(ts):
        return "n/a"
    ts = pd.Timestamp(ts)
    return {C.DAILY: ts.strftime("%d %b %Y"), C.MONTHLY: ts.strftime("%b %Y"),
            C.QUARTERLY: f"Q{ts.quarter} {ts.year}", C.ANNUAL: str(ts.year)}.get(freq, ts.date().isoformat())


def fmt_ts(iso: str | None) -> str:
    return pd.Timestamp(iso).strftime("%Y-%m-%d %H:%M UTC") if iso else "n/a"


def signed(x: float, nd: int = 1, suffix: str = "%") -> str:
    return f"{x:+.{nd}f}{suffix}".replace("-", "−")


def code_label(code: str) -> str:
    return f"code {code}" if " " not in code else f"table: {code}"


def footer(series_ids: list[str], results: dict[str, SeriesResult], transformation: str,
           quotation: str | None = None, extra: str | None = None) -> None:
    parts = []
    for sid in series_ids:
        spec, res = C.SERIES[sid], results[sid]
        parts.append(
            f"[{spec.source}: {spec.name} ({code_label(spec.code)})]({spec.source_url}) · {spec.units} · {spec.frequency}"
            f" · latest observation **{fmt_date(res.meta.get('last_obs'), spec.frequency)}**"
        )
    lines = ["**Source, units, frequency:** " + " | ".join(parts), f"**Transformation:** {transformation}"]
    if quotation:
        lines.append(f"**Quotation:** {quotation}")
    if extra:
        lines.append(extra)
    st.caption("  \n".join(lines))


def status_notes(card: str, results: dict[str, SeriesResult]) -> None:
    for sid in CARD_SERIES[card]:
        r = results.get(sid)
        if r is None:
            continue
        if r.status == SNAPSHOT:
            st.warning(f"Live data unavailable for {C.SERIES[sid].name}; showing the committed snapshot from "
                       f"{r.snapshot_date}.", icon="⚠️")
        elif r.status == FAILED:
            st.error(f"{C.SERIES[sid].name}: live fetch failed and no snapshot is available.", icon="⛔")


def why(card: str) -> None:
    st.markdown(f"**Why it matters for a tourist-rental investor:** {WHY[card]}")


def chart(fig) -> None:
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False, "responsive": True})


# ------------------------------------------------------------------ page
results = load_data()
ind = compute_all({sid: r.df for sid, r in results.items()})

st.title("Costa Rica Economic Dashboard for a Tourist-Rental Investor")
st.markdown(f"> **{GUIDING_QUESTION}**")
st.markdown(f"*Investor lens:* {INVESTOR_LENS}")

# Status bar
live_times = [r.meta.get("fetched_at") for r in results.values() if r.status == OK and r.meta.get("fetched_at")]
snap_times = [r.meta.get("fetched_at") for r in results.values() if r.status == SNAPSHOT and r.meta.get("fetched_at")]
counts = {s: sum(r.status == s for r in results.values()) for s in (OK, SNAPSHOT, FAILED)}
refreshed = st.session_state.pop("just_refreshed", False)

bar = st.container(border=True)
c1, c2, c3 = bar.columns([5, 1.3, 1.6], vertical_alignment="center")
when = fmt_ts(max(live_times)) if live_times else f"{fmt_ts(max(snap_times))} (snapshot)" if snap_times else "n/a"
c1.markdown(f"**Data last refreshed:** {when}  \n"
            f"{counts[OK]} series live · {counts[SNAPSHOT]} using snapshot · {counts[FAILED]} failed")
if c2.button("Refresh data", type="primary", help="Clear the 24-hour cache and refetch every series"):
    st.cache_data.clear()
    st.session_state["just_refreshed"] = True
    st.rerun()
c3.link_button("Verification report", C.VERIFICATION_REPORT_URL)

with bar.expander("Series status", expanded=refreshed or counts[OK] < len(results)):
    if refreshed:
        st.success("Cache cleared and every series refetched.")
    st.dataframe(
        pd.DataFrame([{
            "Series": C.SERIES[sid].name, "Status": STATUS_LABEL[r.status],
            "Latest observation": r.meta.get("last_obs"), "Fetched at": fmt_ts(r.meta.get("fetched_at")),
            "Note": r.message,
        } for sid, r in sorted(results.items())]),
        hide_index=True,
    )

tab_dash, tab_meta = st.tabs(["Dashboard", "Data & methodology"])

# ------------------------------------------------------------------ dashboard tab
with tab_dash:
    # KPI row
    k = st.columns(7)
    fx, inf, tpm, act = ind["exchange_rate"], ind["inflation"], ind["policy_rate"], ind["activity"]
    arr, stab = ind["arrivals"], ind["stability"]

    def kpi(col, label, value, note, help_=None):
        with col:
            st.metric(label, value, help=help_)
            st.caption(note)

    if "error" not in fx:
        kpi(k[0], "Colones per US$", f"₡{fx['nominal_latest']:,.2f}", f"Sell rate · {fmt_date(fx['nominal_date'], C.DAILY)}")
        kpi(k[1], "Real exchange rate", signed(fx["rer_deviation_pct"]),
            f"{fx['rer_label']} · {fmt_date(fx['rer_date'], C.MONTHLY)}",
            "Bilateral real exchange rate vs. its 10-year average (100). Positive = stronger colón.")
    if "error" not in inf:
        kpi(k[2], "Inflation (YoY)", f"{inf['latest']:.2f}%", f"INEC CPI · {fmt_date(inf['date'], C.MONTHLY)}")
    if "error" not in tpm:
        kpi(k[3], "Policy rate", f"{tpm['latest']:.2f}%",
            f"Since {fmt_date(tpm['since'], C.DAILY)} · as of {fmt_date(tpm['date'], C.DAILY)}")
    if "error" not in act:
        kpi(k[4], "Domestic economy (YoY)", signed(act["rd_latest"], 2),
            f"IMAE régimen definitivo · {fmt_date(act['date'], C.MONTHLY)}")
    if "error" not in arr:
        kpi(k[5], "Arrivals, 12 months", f"{arr['total_12m_latest'] / 1e6:.2f}M",
            f"{signed(arr['total_12m_yoy'])} YoY · to {fmt_date(arr['date'], C.MONTHLY)}")
    if "error" not in stab:
        kpi(k[6], "Political stability", f"{stab['latest']:.0f} / 100",
            f"WGI score, Costa Rica · {fmt_date(stab['date'], C.ANNUAL)}")

    # Date-range control
    today = date.today()
    start, end = st.slider("Date range shown in the charts", min_value=date(2013, 1, 1), max_value=today,
                           value=(date(2015, 1, 1), today), format="MMM YYYY")
    start, end = pd.Timestamp(start), pd.Timestamp(end)

    def card(col, title: str, card_id: str):
        box = col.container(border=True)
        box.subheader(title)
        return box

    # One row per pair of cards keeps the reading order 1..8 when columns stack on narrow screens.
    rows = [st.columns(2, gap="medium") for _ in range(4)]

    # 1. Exchange rate -------------------------------------------------------
    with card(rows[0][0], "1 · Exchange rate: nominal and real", "exchange_rate"):
        status_notes("exchange_rate", results)
        if "error" in fx:
            st.error(f"Cannot draw this card: {fx['error']}")
        else:
            st.markdown("**A · Nominal rate (colones per US$, daily)**")
            chart(G.lines([("Sell rate", fx["nominal"], G.PRIMARY)], "colones per US$", start, end, height=240))
            st.markdown(f"**B · Real value of the colón vs. its 10-year average (= 100)** — "
                        f"latest **{fx['rer_latest']:.1f}** ({signed(fx['rer_deviation_pct'])}): "
                        f"**{fx['rer_label']}**")
            fig = G.lines([("Bilateral vs. US (CPI-based)", fx["rer_rebased"], G.PRIMARY),
                           ("BCCR multilateral ITCER (inverted)", fx["itcer_inverted_rebased"], G.COMPARE)],
                          "index, 10-yr mean = 100", start, end, height=280)
            G.hband(fig, 100 - fx["band_sd"], 100 + fx["band_sd"], f"±1 SD band (±{fx['band_sd']:.1f})")
            fig.add_hline(y=100, line=dict(color=G.TEXT_2, width=1, dash="dot"))
            chart(fig)
            st.caption(
                f"Up = stronger colón in real terms (Costa Rica dearer for dollar earners and US visitors). "
                f"Bilateral index = (CPI Costa Rica ÷ CPI US) ÷ monthly average colones per US$. The BCCR ITCER "
                f"rises with real depreciation, so it is inverted (mean ÷ value × 100) and then rebased the same "
                f"way. Rebasing window: {fmt_date(fx['window_start'], C.MONTHLY)}–"
                f"{fmt_date(fx['window_end'], C.MONTHLY)} ({fx['window_obs']} months; US CPI for Oct 2025 was "
                f"never published). The 10-year window rolls forward with each refresh."
            )
        why("exchange_rate")
        footer(["fx_sell"], results, TRANSFORMATION["fx_sell"],
               quotation="Colones per US dollar. A higher number means a weaker colón, so your dollar income "
                         "buys more locally.")
        footer(["itcer", "cpi_cr", "cpi_us"], results,
               "Bilateral RER and inverted ITCER, each rebased so the latest 120-month mean = 100; band = ±1 SD of "
               "the bilateral index over the same window.")

    # 2. Inflation -----------------------------------------------------------
    with card(rows[0][1], "2 · Inflation", "inflation"):
        status_notes("inflation", results)
        if "error" in inf:
            st.error(f"Cannot draw this card: {inf['error']}")
        else:
            fig = G.lines([("CPI inflation, YoY", inf["yoy"], G.PRIMARY)], "% change, year over year",
                          start, end, pct=True)
            G.hband(fig, 2.0, 4.0, "BCCR target 3% ± 1 pp")
            chart(fig)
            diff = inf.get("max_abs_diff_vs_official")
            st.caption(f"Latest: **{inf['latest']:.2f}%** in {fmt_date(inf['date'], C.MONTHLY)}. Index base period: "
                       f"**June 2026 = 100** (INEC rebased the CPI in 2026; BCCR carries the full history on the "
                       f"new base). Cross-check: calculated rates match the officially published year-over-year "
                       f"rate to within {'< 0.0001' if diff < 1e-4 else f'{diff:.4f}'} pp since 2015.")
        why("inflation")
        footer(["cpi_cr"], results, TRANSFORMATION["cpi_cr"])

    # 3. Policy rate ---------------------------------------------------------
    with card(rows[1][0], "3 · Monetary policy rate (TPM)", "policy_rate"):
        status_notes("policy_rate", results)
        if "error" in tpm:
            st.error(f"Cannot draw this card: {tpm['error']}")
        else:
            fig = G.lines([("Policy rate", tpm["rate"], G.PRIMARY)], "% per year", start, end, step=True,
                          hover_fmt=".2f")
            G.change_markers(fig, tpm["changes"], start, end)
            chart(fig)
            st.caption(f"Current rate **{tpm['latest']:.2f}%**, in effect since "
                       f"{fmt_date(tpm['since'], C.DAILY)}. Markers show each change.")
        why("policy_rate")
        footer(["tpm"], results, TRANSFORMATION["tpm"])

    # 4. Activity ------------------------------------------------------------
    with card(rows[1][1], "4 · Economic activity: whole economy vs. domestic economy", "activity"):
        status_notes("activity", results)
        if "error" in act:
            st.error(f"Cannot draw this card: {act['error']}")
        else:
            chart(G.lines([("IMAE total", act["total_yoy"], G.PRIMARY),
                           ("Régimen definitivo (excl. free-trade zones)", act["rd_yoy"], G.COMPARE)],
                          "% change, year over year", start, end, pct=True, covid=True))
            st.caption(f"Latest ({fmt_date(act['date'], C.MONTHLY)}): total {signed(act['total_latest'], 2)}, "
                       f"régimen definitivo {signed(act['rd_latest'], 2)}. Trend-cycle series, national-accounts "
                       f"reference year **2022** (2022 = 100). Recent months are revised with every release "
                       f"(e.g. March 2026 was first published at +4.6% and now reads +4.0%).")
        why("activity")
        footer(["imae_total", "imae_rd"], results, TRANSFORMATION["imae_total"])

    # 5. Arrivals ------------------------------------------------------------
    with card(rows[2][0], "5 · International tourist arrivals", "arrivals"):
        status_notes("arrivals", results)
        if "error" in arr:
            st.error(f"Cannot draw this card: {arr['error']}")
        else:
            chart(G.lines([("All arrivals", arr["total_12m"] / 1e6, G.PRIMARY),
                           ("From the United States", arr["us_12m"] / 1e6, G.COMPARE)],
                          "12-month total, millions", start, end, covid=True, hover_fmt=".3f"))
            st.caption(
                f"Latest month **{fmt_date(arr['latest_month'], C.MONTHLY)}: {arr['latest_month_value']:,.0f}** "
                f"arrivals ({signed(arr['latest_month_yoy'])} vs. a year earlier). US share of the last 12 months: "
                f"**{arr['us_share_12m']:.1f}%**. 12-month total {arr['total_12m_latest'] / 1e6:.2f}M "
                f"({signed(arr['total_12m_yoy'])} YoY).")
        why("arrivals")
        meta = results["arrivals_total"].meta
        footer(["arrivals_total", "arrivals_us"], results, TRANSFORMATION["arrivals_total"],
               extra=f"History from ICT yearbooks and monthly reports (see docs/data_sources.md); newest file: "
                     f"[{meta.get('latest_report_year', '')} monthly report]({meta.get('latest_report_url', C.ICT_STATS_PAGE)}).")

    # 6. Travel receipts -----------------------------------------------------
    with card(rows[2][1], "6 · Tourism revenue in US dollars", "travel"):
        status_notes("travel", results)
        tr = ind["travel"]
        if "error" in tr:
            st.error(f"Cannot draw this card: {tr['error']}")
        else:
            chart(G.lines([("Travel credits, last 4 quarters", tr["rolling_4q"], G.PRIMARY)],
                          "US$ millions, rolling 4 quarters", start, end, covid=True, hover_fmt=",.0f", height=230))
            chart(G.bars("YoY change of the 4-quarter total", tr["rolling_4q_yoy"], "% change, year over year",
                         start, end, covid=True))
            st.caption(f"Last four quarters to {fmt_date(tr['date'], C.QUARTERLY)}: **US${tr['latest']:,.0f} million** "
                       f"({signed(tr['latest_yoy'])} YoY). Two panels instead of a dual axis.")
        why("travel")
        footer(["travel_credits"], results, TRANSFORMATION["travel_credits"])

    # 7. Lodging -------------------------------------------------------------
    with card(rows[3][0], "7 · Lodging activity", "lodging"):
        status_notes("lodging", results)
        lo = ind["lodging"]
        if "error" in lo:
            st.error(f"Cannot draw this card: {lo['error']}")
        else:
            chart(G.lines([("YoY change", lo["yoy"], G.PRIMARY), ("3-month average", lo["yoy_ma3"], G.COMPARE)],
                          "% change, year over year", start, end, pct=True, covid=True))
            st.caption(
                f"Latest ({fmt_date(lo['date'], C.MONTHLY)}): {signed(lo['latest'], 2)} YoY; 3-month average "
                f"{signed(lo['latest_ma3'], 2)}. **Includes restaurants:** this is the IMAE activity "
                f"*Actividades de alojamiento y servicios de comida* (trend-cycle). BCCR does not publish a hotel "
                f"activity index (IMAH), and its hotel nights-sold survey was suspended after March 2025. Covers "
                f"foreign and domestic guests; the closest official measure of lodging demand.")
        why("lodging")
        footer(["lodging"], results, TRANSFORMATION["lodging"])

    # 8. Political stability -------------------------------------------------
    with card(rows[3][1], "8 · Political stability", "stability"):
        status_notes("stability", results)
        if "error" in stab:
            st.error(f"Cannot draw this card: {stab['error']}")
        else:
            names = {"wgi_pv_cri": ("Costa Rica", G.PRIMARY), "wgi_pv_pan": ("Panama", G.COMPARE),
                     "wgi_pv_mex": ("Mexico", G.THIRD)}
            chart(G.lines([(names[k][0], s, names[k][1]) for k, s in stab["lines"].items()],
                          "score, 0–100 (higher = more stable)", pd.Timestamp("2013-01-01"), end, markers=True,
                          hover_fmt=".1f", y_range=[0, 100]))
            st.caption(f"Costa Rica: **{stab['latest']:.1f}** ({fmt_date(stab['date'], C.ANNUAL)}). World Bank "
                       f"Worldwide Governance Indicators, 0–100 score (2025 methodology). Annual, published each "
                       f"autumn with a lag, and based on perceptions. Shown for all years regardless of the date "
                       f"range.")
        why("stability")
        footer(["wgi_pv_cri"], results, TRANSFORMATION["wgi_pv_cri"],
               extra="Panama and Mexico: the same indicator (GOV_WGI_PV.SC) from the same source.")

# ------------------------------------------------------------------ methodology tab
with tab_meta:
    st.subheader("Every series")
    rows = []
    for sid, spec in C.SERIES.items():
        r = results[sid]
        rows.append({
            "Series": spec.name, "ID": sid, "Source": spec.source, "Code": spec.code, "Units": spec.units,
            "Frequency": spec.frequency, "Transformation": TRANSFORMATION.get(sid, ""),
            "First obs.": r.meta.get("first_obs"), "Last obs.": r.meta.get("last_obs"), "Rows": len(r.df),
            "Fetched at": fmt_ts(r.meta.get("fetched_at")), "Status": STATUS_LABEL[r.status],
            "Source page": spec.source_url,
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True,
                 column_config={"Source page": st.column_config.LinkColumn("Source page", display_text="open")})

    st.subheader("Download each series (CSV)")
    cols = st.columns(4)
    for i, (sid, r) in enumerate(results.items()):
        out = r.df.copy()
        out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
        cols[i % 4].download_button(f"⬇ {sid}.csv", out.to_csv(index=False).encode("utf-8"), file_name=f"{sid}.csv",
                                    mime="text/csv", key=f"dl_{sid}", disabled=r.df.empty)

    st.subheader("Date conventions")
    st.markdown(DATE_CONVENTIONS)

    st.subheader("Methodology notes")
    st.markdown(f"""
- **Display window:** January 2015 to the latest observation (adjustable). Data are fetched from January 2013 so
  that 12-month and 4-quarter rolling totals, and their year-over-year changes, are complete from January 2015.
- **Real exchange rate:** `RER = (CPI_CR / CPI_US) / E`, where `E` is the calendar-month average of the daily BCCR
  reference sell rate (colones per US$). Higher = stronger colón. Both it and the inverted BCCR ITCER
  (code 24329; an increase means real depreciation per BCCR, so it is inverted as mean ÷ value × 100) are rebased so
  the mean of the latest 120 months = 100. The shaded band is ±1 standard deviation of the bilateral index over the
  same 120 months. The label uses the latest bilateral value: above +1 SD "Overvalued", below −1 SD "Undervalued",
  otherwise "Near 10-year average". The window rolls forward with every refresh.
- **Known gap:** US CPI-U for October 2025 was never published by BLS ("Data unavailable due to the 2025 lapse in
  appropriations"), so the bilateral index has no value for that month.
- **CPI base:** INEC rebased the CPI to June 2026 = 100. BCCR series 98404 carries the full history on that base;
  year-over-year rates are identical to the old December 2020 base.
- **IMAE:** trend-cycle series, reference year 2022. Trend-cycle estimates for recent months are revised with each
  release.
- **Lodging:** BCCR has no current hotel activity index (IMAH); the dashboard uses the IMAE activity
  "Actividades de alojamiento y servicios de comida" (includes restaurants).
- **Arrivals:** ICT has no API. History (Jan 2013 onward) comes from ICT yearbooks and monthly reports, parsed with
  checks that months add up to the published totals; the newest monthly report is fetched and parsed on refresh.
- **Fallback:** if a live fetch fails, the last committed snapshot is shown with a warning naming its date.
- Full source list and catalog URLs: [docs/data_sources.md]({C.REPO_URL}/blob/main/docs/data_sources.md).
  Verification: [verification/report.md]({C.VERIFICATION_REPORT_URL}).
""")
