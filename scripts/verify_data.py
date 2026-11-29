"""Verify the committed data snapshots and the dashboard's transformations.

Writes verification/report.md and verification/report.csv.

For every series in data/:
  format     dates parse (YYYY-MM-DD), values numeric, series_id correct, no duplicate dates,
             sorted, dates follow the dashboard convention for the frequency
  coverage   first observation on or before 2015-01-01; no gaps other than documented ones
  range      values inside a plausible range
  freshness  latest observation within the normal publication lag ("STALE" is a warning)
  metadata   the .meta.json agrees with the CSV (first/last observation, row count)

Transformations: year-over-year changes, rolling totals, moving average, the real exchange
rate, rebasing, the ITCER inversion, the ±1 SD band and the valuation label are recalculated
here with an independent plain-Python implementation and compared with what the app
displays (dashboard.indicators.compute_all). Calculated year-over-year rates are also
compared with BCCR's officially published rates.

Spot checks: verification/reference_values.yaml (official publications).

Exit code 1 if any check FAILs (STALE and REVISED do not fail the run).
"""
from __future__ import annotations

import calendar
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from dashboard import config as C  # noqa: E402
from dashboard.indicators import compute_all  # noqa: E402

OUT_DIR = ROOT / "verification"
PASS, FAIL, STALE, INFO, REVISED = "PASS", "FAIL", "STALE", "INFO", "REVISED"
TOL = 1e-9  # independent recalculation must match the app to floating-point precision

RANGES = {  # plausible ranges (inclusive)
    "fx_sell": (400, 750), "fx_buy": (400, 750),
    "itcer": (50, 150),
    "cpi_cr": (60, 120), "cpi_cr_yoy_official": (-5, 15),
    "cpi_us": (200, 450),
    "tpm": (0, 15),
    "imae_total": (50, 200), "imae_rd": (50, 200),
    "imae_total_yoy_official": (-25, 25), "imae_rd_yoy_official": (-25, 25),
    "lodging": (20, 200), "lodging_yoy_official": (-100, 400),
    "arrivals_total": (0, 600_000), "arrivals_us": (0, 300_000),
    "travel_credits": (0, 3_000),
    "wgi_pv_cri": (0, 100), "wgi_pv_pan": (0, 100), "wgi_pv_mex": (0, 100),
}
DERIVED_RANGES = {  # ranges for displayed transformations
    "inflation yoy": (-5, 15),
    "IMAE total yoy": (-25, 25), "IMAE régimen definitivo yoy": (-25, 25),
}
COVERAGE_START = date(2015, 1, 1)

rows: list[dict] = []


def add(series: str, check: str, status: str, detail: str = "") -> None:
    rows.append({"series_id": series, "check": check, "status": status, "detail": detail})


# ------------------------------------------------------------------ helpers (plain Python)
def parse_day(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def period_end(d: date, freq: str) -> date:
    if freq == C.DAILY:
        return d
    if freq == C.MONTHLY:
        return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])
    if freq == C.QUARTERLY:
        m = ((d.month - 1) // 3 + 1) * 3
        return date(d.year, m, calendar.monthrange(d.year, m)[1])
    return date(d.year, 12, 31)


def due_date(last: date, freq: str) -> date:
    end = period_end(last, freq)
    return {C.DAILY: end + timedelta(days=7), C.MONTHLY: end + timedelta(days=100),
            C.QUARTERLY: end + timedelta(days=200), C.ANNUAL: add_months(end, 30)}[freq]


def expected_grid(first: date, last: date, freq: str) -> list[date]:
    out, d = [], first
    while d <= last:
        out.append(d)
        if freq == C.DAILY:
            d += timedelta(days=1)
        elif freq == C.MONTHLY:
            d = add_months(d, 1)
        elif freq == C.QUARTERLY:
            d = period_end(add_months(date(d.year, d.month, 1), 3), C.QUARTERLY)
        else:
            d = date(d.year + 1, 12, 31)
    return out


def yoy(series: dict[date, float]) -> dict[date, float]:
    out = {}
    for d, v in series.items():
        prior = series.get(date(d.year - 1, d.month, d.day))
        if prior:
            out[d] = (v / prior - 1) * 100
    return out


def rolling(series: dict[date, float], n: int, step_months: int) -> dict[date, float]:
    out = {}
    for d in sorted(series):
        window = [series.get(period_end(add_months(date(d.year, d.month, 1), -k * step_months), C.QUARTERLY)
                             if step_months == 3 else add_months(d, -k * step_months)) for k in range(n)]
        if all(w is not None for w in window):
            out[d] = sum(window)
    return out


def trailing(series: dict[date, float], months: int = 120) -> dict[date, float]:
    last = max(series)
    start = add_months(date(last.year, last.month, 1), -(months - 1))
    return {d: v for d, v in series.items() if d >= start}


def max_abs_diff(a: dict[date, float], b: pd.Series) -> tuple[float, int]:
    b = {ts.date(): float(v) for ts, v in b.dropna().items()}
    common = set(a) & set(b)
    if not common or set(a) != set(b):
        return math.inf, len(set(a) ^ set(b))
    return max(abs(a[d] - b[d]) for d in common), 0


# ------------------------------------------------------------------ per-series checks
def check_series(sid: str) -> dict[date, float] | None:
    spec = C.SERIES[sid]
    path = C.DATA_DIR / f"{sid}.csv"
    if not path.exists():
        add(sid, "format", FAIL, "snapshot file missing")
        return None
    with path.open(encoding="utf-8") as fh:
        raw = list(csv.DictReader(fh))
    try:
        dates = [parse_day(r["date"]) for r in raw]
        values = [float(r["value"]) for r in raw]
    except (ValueError, KeyError) as exc:
        add(sid, "format", FAIL, f"unparseable row: {exc}")
        return None
    problems = []
    if any(r["series_id"] != sid for r in raw):
        problems.append("wrong series_id")
    if any(math.isnan(v) or math.isinf(v) for v in values):
        problems.append("non-finite values")
    if len(set(dates)) != len(dates):
        problems.append(f"{len(dates) - len(set(dates))} duplicate dates")
    if dates != sorted(dates):
        problems.append("not sorted")
    conv = {C.MONTHLY: lambda d: d.day == 1, C.QUARTERLY: lambda d: d == period_end(d, C.QUARTERLY),
            C.ANNUAL: lambda d: (d.month, d.day) == (12, 31), C.DAILY: lambda d: True}[spec.frequency]
    if not all(conv(d) for d in dates):
        problems.append("dates break the frequency convention")
    add(sid, "format", FAIL if problems else PASS,
        "; ".join(problems) or f"{len(dates)} rows; dates/values parse; unique; sorted; {spec.frequency} convention")
    series = dict(zip(dates, values))
    if not series:
        add(sid, "coverage", FAIL, "no observations")
        return None
    first, last = min(series), max(series)

    meta_path = C.DATA_DIR / f"{sid}.meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    documented = {parse_day(g["date"]): g.get("reason", "") for g in meta.get("known_gaps", [])}
    missing = [d for d in expected_grid(first, last, spec.frequency) if d not in series]
    unexpected = [d for d in missing if d not in documented]
    cov_ok = first <= COVERAGE_START and not unexpected
    detail = f"first {first}, last {last}"
    if first > COVERAGE_START:
        detail += f"; starts after {COVERAGE_START}"
    if unexpected:
        detail += f"; {len(unexpected)} unexpected gaps (e.g. {', '.join(map(str, unexpected[:3]))})"
    if documented:
        detail += "; documented gaps: " + "; ".join(f"{d} ({r})" for d, r in documented.items())
    add(sid, "coverage", PASS if cov_ok else FAIL, detail)

    lo, hi = RANGES[sid]
    vmin, vmax = min(values), max(values)
    add(sid, "range", PASS if lo <= vmin and vmax <= hi else FAIL,
        f"min {vmin:,.4g}, max {vmax:,.4g}; allowed [{lo:,}, {hi:,}]")

    today = datetime.now(timezone.utc).date()
    due = due_date(last, spec.frequency)
    add(sid, "freshness", PASS if today <= due else STALE,
        f"latest {last}; within publication lag until {due}" if today <= due
        else f"latest {last}; expected a newer observation by {due}")

    mproblems = []
    if not meta:
        mproblems.append("metadata file missing")
    else:
        for key, want in [("first_obs", str(first)), ("last_obs", str(last)), ("row_count", len(series)),
                          ("code", spec.code), ("units", spec.units), ("frequency", spec.frequency)]:
            if meta.get(key) != want:
                mproblems.append(f"{key}={meta.get(key)!r} (expected {want!r})")
        for key in ("source", "source_url", "fetched_at"):
            if not meta.get(key):
                mproblems.append(f"{key} missing")
    add(sid, "metadata", FAIL if mproblems else PASS,
        "; ".join(mproblems) or f"fetched_at {meta.get('fetched_at')}; source {meta.get('source')}")
    return series


# ------------------------------------------------------------------ transformation checks
def compare(name: str, mine: dict[date, float], app: pd.Series, tol: float = TOL) -> None:
    diff, n_mismatch = max_abs_diff(mine, app)
    ok = n_mismatch == 0 and diff <= tol
    add("transform", name, PASS if ok else FAIL,
        f"{len(mine)} values; max |difference| vs app = {diff:.2e}" if n_mismatch == 0
        else f"date sets differ ({n_mismatch} dates)")


def check_transformations(S: dict[str, dict[date, float]], app: dict) -> None:
    # Year-over-year changes
    for name, sid, key, card in [("inflation yoy", "cpi_cr", "yoy", "inflation"),
                                 ("IMAE total yoy", "imae_total", "total_yoy", "activity"),
                                 ("IMAE régimen definitivo yoy", "imae_rd", "rd_yoy", "activity"),
                                 ("lodging yoy", "lodging", "yoy", "lodging")]:
        mine = yoy(S[sid])
        compare(name, mine, app[card][key])
        if name in DERIVED_RANGES:
            lo, hi = DERIVED_RANGES[name]
            shown = [v for d, v in mine.items() if d >= COVERAGE_START]
            add("transform", f"{name} range", PASS if lo <= min(shown) and max(shown) <= hi else FAIL,
                f"min {min(shown):.2f}, max {max(shown):.2f}; allowed [{lo}, {hi}]")
    # Cross-check against BCCR's published year-over-year rates (±0.05 pp)
    for sid, off in [("cpi_cr", "cpi_cr_yoy_official"), ("imae_total", "imae_total_yoy_official"),
                     ("imae_rd", "imae_rd_yoy_official"), ("lodging", "lodging_yoy_official")]:
        mine = {d: v for d, v in yoy(S[sid]).items() if d >= COVERAGE_START}
        diffs = [abs(v - S[off][d]) for d, v in mine.items() if d in S[off]]
        worst = max(diffs) if diffs else math.inf
        add("transform", f"{sid} yoy vs official {C.SERIES[off].code}", PASS if worst <= 0.05 else FAIL,
            f"{len(diffs)} months since 2015; max |difference| {worst:.2e} pp (tolerance 0.05)")
    # 3-month moving average of lodging yoy
    ly = yoy(S["lodging"])
    ma3 = {}
    for d in ly:
        window = [ly.get(add_months(d, -k)) for k in range(3)]
        if None not in window:
            ma3[d] = sum(window) / 3
    compare("lodging yoy 3-month average", ma3, app["lodging"]["yoy_ma3"])
    # Rolling totals and their yoy
    for name, sid, key in [("arrivals 12-month total", "arrivals_total", "total_12m"),
                           ("US arrivals 12-month total", "arrivals_us", "us_12m")]:
        compare(name, rolling(S[sid], 12, 1), app["arrivals"][key])
    tot12 = rolling(S["arrivals_total"], 12, 1)
    us12 = rolling(S["arrivals_us"], 12, 1)
    last = max(tot12)
    share = us12[last] / tot12[last] * 100
    add("transform", "US share of last 12 months", PASS if abs(share - app["arrivals"]["us_share_12m"]) <= TOL
        else FAIL, f"{share:.4f}% (app {app['arrivals']['us_share_12m']:.4f}%)")
    r4 = rolling(S["travel_credits"], 4, 3)
    compare("travel credits rolling 4-quarter total", r4, app["travel"]["rolling_4q"])
    compare("travel credits rolling 4-quarter yoy", yoy(r4), app["travel"]["rolling_4q_yoy"])
    # Real exchange rate
    by_month = defaultdict(list)
    for d, v in S["fx_sell"].items():
        by_month[date(d.year, d.month, 1)].append(v)
    e = {d: sum(v) / len(v) for d, v in by_month.items()}
    rer = {d: (S["cpi_cr"][d] / S["cpi_us"][d]) / e[d] for d in e if d in S["cpi_cr"] and d in S["cpi_us"]}
    compare("bilateral RER = (CPI_CR/CPI_US)/E", rer, app["exchange_rate"]["rer"], tol=1e-15)
    win = trailing(rer)
    mean = sum(win.values()) / len(win)
    rer_rb = {d: v / mean * 100 for d, v in rer.items()}
    compare("bilateral RER rebased (120-month mean = 100)", rer_rb, app["exchange_rate"]["rer_rebased"])
    rb_win = list(trailing(rer_rb).values())
    add("transform", "rebased window mean = 100",
        PASS if abs(statistics.fmean(rb_win) - 100) <= 1e-9 else FAIL,
        f"mean {statistics.fmean(rb_win):.10f} over {len(rb_win)} months "
        f"({min(trailing(rer_rb))} to {max(trailing(rer_rb))})")
    sd = statistics.stdev(rb_win)
    add("transform", "±1 SD band", PASS if abs(sd - app["exchange_rate"]["band_sd"]) <= TOL else FAIL,
        f"SD {sd:.6f} (app {app['exchange_rate']['band_sd']:.6f})")
    latest = rer_rb[max(rer_rb)]
    label = ("Overvalued vs. 10-year average" if latest > 100 + sd else
             "Undervalued vs. 10-year average" if latest < 100 - sd else "Near 10-year average")
    add("transform", "valuation label", PASS if label == app["exchange_rate"]["rer_label"] else FAIL,
        f"latest {latest:.2f} vs band [{100 - sd:.2f}, {100 + sd:.2f}] -> {label!r} "
        f"(app {app['exchange_rate']['rer_label']!r})")
    # ITCER inversion and rebasing
    it = S["itcer"]
    it_mean = statistics.fmean(trailing(it).values())
    inv = {d: it_mean / v * 100 for d, v in it.items()}
    inv_mean = statistics.fmean(trailing(inv).values())
    compare("ITCER inverted and rebased", {d: v / inv_mean * 100 for d, v in inv.items()},
            app["exchange_rate"]["itcer_inverted_rebased"])


# ------------------------------------------------------------------ spot checks
def spot_checks(S: dict[str, dict[date, float]], app: dict) -> list[dict]:
    spec = yaml.safe_load((OUT_DIR / "reference_values.yaml").read_text(encoding="utf-8"))
    yoy_shown = {"cpi_cr": app["inflation"]["yoy"], "imae_total": app["activity"]["total_yoy"],
                 "imae_rd": app["activity"]["rd_yoy"], "lodging": app["lodging"]["yoy"]}
    out = []
    for ref in spec["references"]:
        sid, measure = ref["series"], ref["measure"]
        try:
            if measure == "level":
                got = S[sid][ref["date"]]
                when = str(ref["date"])
            elif measure == "yoy":
                got = float(yoy_shown[sid][pd.Timestamp(ref["date"])])
                when = str(ref["date"])
            else:  # sum
                pts = {d: v for d, v in S[sid].items() if ref["start"] <= d <= ref["end"]}
                expected_n = len(expected_grid(ref["start"], ref["end"], C.SERIES[sid].frequency))
                if len(pts) != expected_n:
                    raise KeyError(f"only {len(pts)} of {expected_n} periods available")
                got = sum(pts.values())
                when = f"{ref['start']} to {ref['end']}"
        except KeyError as exc:
            got, when, status, diff = None, str(ref.get("date", ref.get("start"))), FAIL, f"missing: {exc}"
        else:
            if ref["kind"] == "level":
                dec = ref.get("decimals", 0)
                ok = round(got, dec) == round(float(ref["value"]), dec)
                diff = f"dashboard {got:,.{max(dec, 2)}f} -> rounded {round(got, dec):,.{dec}f}"
            else:
                ok = abs(got - float(ref["value"])) <= 0.05 + 1e-9
                diff = f"dashboard {got:.3f}; |difference| {abs(got - float(ref['value'])):.3f} pp (tol 0.05)"
            status = PASS if ok else (REVISED if ref.get("vintage") else FAIL)
        add(sid, f"spot check {measure} {when}", status, f"reference {ref['value']} ({ref['source_type']}); {diff}")
        out.append({**ref, "when": when, "dashboard": got, "status": status, "detail": diff})
    return out


# ------------------------------------------------------------------ report
def write_reports(spots: list[dict], series_ids: list[str]) -> str:
    OUT_DIR.mkdir(exist_ok=True)
    with (OUT_DIR / "report.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["series_id", "check", "status", "detail"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    by = defaultdict(dict)
    for r in rows:
        by[r["series_id"]][r["check"]] = r
    counts = defaultdict(int)
    for r in rows:
        counts[r["status"]] += 1
    overall = FAIL if counts[FAIL] else PASS
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    log_path = C.DATA_DIR / "refresh_log.json"
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {}

    md = [
        "# Verification report",
        "",
        f"Generated {now} by `scripts/verify_data.py` from the snapshots in `data/`.",
        "",
        f"**Overall: {overall}** - {counts[PASS]} passed, {counts[FAIL]} failed, {counts[STALE]} stale, "
        f"{counts[REVISED]} revised (first-release values later revised by the publisher).",
        "",
    ]
    if log:
        st = defaultdict(int)
        for s in log.get("series", []):
            st[s["status"]] += 1
        md += [f"Last data refresh (`data/refresh_log.json`): started {log.get('run_started')}, "
               f"{st.get('ok', 0)} series fetched live, {st.get('snapshot', 0)} kept their previous snapshot, "
               f"{st.get('failed', 0)} failed.", ""]
    md += ["## Series checks", "",
           "| Series | Code | Freq. | First | Last | Rows | Format | Coverage | Range | Freshness | Metadata |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for sid in series_ids:
        spec, c = C.SERIES[sid], by[sid]
        meta_p = C.DATA_DIR / f"{sid}.meta.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
        md.append(f"| `{sid}` | {spec.code} | {spec.frequency} | {meta.get('first_obs')} | {meta.get('last_obs')} | "
                  f"{meta.get('row_count')} | " + " | ".join(c.get(k, {}).get("status", "-") for k in
                                                              ("format", "coverage", "range", "freshness", "metadata"))
                  + " |")
    notes = [r for r in rows if r["series_id"] in series_ids and (r["status"] != PASS or "documented gaps" in r["detail"])]
    if notes:
        md += ["", "Details for non-passing checks and documented gaps:", ""]
        md += [f"- `{r['series_id']}` {r['check']}: **{r['status']}** - {r['detail']}" for r in notes]
    md += ["", "## Transformation checks (independent recalculation vs. what the app displays)", "",
           "| Check | Status | Detail |", "|---|---|---|"]
    md += [f"| {r['check']} | {r['status']} | {r['detail']} |" for r in rows if r["series_id"] == "transform"]
    md += ["", "## Spot checks against official publications", "",
           "Levels must match after rounding to the published precision; rates must be within ±0.05 pp. "
           "References and URLs: `verification/reference_values.yaml`.", "",
           "| Indicator | Series | Period | Reference | Dashboard | Status | Source |", "|---|---|---|---|---|---|---|"]
    for s in spots:
        got = "-" if s["dashboard"] is None else (f"{s['dashboard']:,.3f}" if s["kind"] == "rate"
                                                  else f"{s['dashboard']:,.{max(s.get('decimals', 0), 0)}f}")
        ref_txt = (f"{float(s['value']):,.{s.get('decimals', 0)}f}" if s["kind"] == "level" else f"{s['value']}")
        md.append(f"| {s['indicator']} | `{s['series']}` | {s['when']} | {ref_txt} {s['units']} | {got} | "
                  f"{s['status']} | [{s['source_type']}]({s['url']}) |")
    revised = [s for s in spots if s["status"] == REVISED]
    if revised:
        md += ["", "Revised first-release values (not failures):", ""]
        md += [f"- {s['indicator']} `{s['series']}` {s['when']}: published {s['value']}, current vintage "
               f"{s['dashboard']:.2f}. {s.get('note', '')}" for s in revised]
    text = "\n".join(md) + "\n"
    (OUT_DIR / "report.md").write_text(text, encoding="utf-8", newline="\n")
    return overall


def main() -> int:
    series_ids = list(C.SERIES)
    S = {}
    for sid in series_ids:
        s = check_series(sid)
        if s is not None:
            S[sid] = s
    frames = {sid: pd.read_csv(C.DATA_DIR / f"{sid}.csv") for sid in S}
    app = compute_all(frames)
    broken = [k for k, v in app.items() if "error" in v]
    if broken:
        add("transform", "cards computable", FAIL, f"cards with errors: {broken}")
    else:
        add("transform", "cards computable", PASS, "all 8 cards compute from the snapshots")
        check_transformations(S, app)
    spots = spot_checks(S, app)
    overall = write_reports(spots, series_ids)
    n_fail = sum(r["status"] == FAIL for r in rows)
    print(f"verification: {overall} ({len(rows)} checks, {n_fail} failed) -> verification/report.md")
    for r in rows:
        if r["status"] in (FAIL, STALE, REVISED):
            print(f"  {r['status']:8} {r['series_id']}: {r['check']} - {r['detail']}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
