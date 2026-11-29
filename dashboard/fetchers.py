"""Live fetchers for every source. Each returns raw (date, value) frames; `run_job` tidies them.

No function here logs or returns credential values; error messages pass through `redact`.
"""
from __future__ import annotations

import io
import re
import time
from datetime import date
from urllib.parse import urljoin

import pandas as pd
import requests

from . import config as C
from .credentials import MissingCredential, get_secret, redact
from .ict_parse import parse_country_month_table
from .storage import tidy

USER_AGENT = "Mozilla/5.0 (compatible; costa-rica-investor-dashboard/1.0)"
TIMEOUT = 60


class FetchError(RuntimeError):
    pass


def _request(method: str, url: str, *, retries: int = 3, **kw) -> requests.Response:
    headers = {"User-Agent": USER_AGENT, **kw.pop("headers", {})}
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = requests.request(method, url, headers=headers, timeout=TIMEOUT, **kw)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(2 * (attempt + 1))
                continue
            if r.status_code != 200:
                raise FetchError(f"HTTP {r.status_code} from {url.split('?')[0]}: {redact(r.text[:200])}")
            return r
        except requests.RequestException as exc:
            last = exc
            if attempt < retries - 1:
                time.sleep(2 * (attempt + 1))
    raise FetchError(redact(f"request to {url.split('?')[0]} failed: {last}"))


# ---------------------------------------------------------------- dates
def normalize_dates(df: pd.DataFrame, frequency: str) -> pd.DataFrame:
    """Apply the dashboard's date convention (see docs/data_sources.md)."""
    d = pd.to_datetime(df["date"])
    if frequency == C.MONTHLY:
        d = d.dt.to_period("M").dt.to_timestamp()  # first day of month
    elif frequency == C.QUARTERLY:
        d = d.dt.to_period("Q").dt.end_time.dt.normalize()  # last day of quarter
    elif frequency == C.ANNUAL:
        d = d.dt.to_period("Y").dt.end_time.dt.normalize()  # 31 December
    return df.assign(date=d)


# ---------------------------------------------------------------- BCCR
def parse_bccr_series(payload: dict) -> pd.DataFrame:
    if not payload.get("estado", True):
        raise FetchError(f"BCCR returned estado=false: {payload.get('mensaje')}")
    rows = [
        (p.get("fecha"), p.get("valorDatoPorPeriodo"))
        for d in payload.get("datos") or []
        for p in d.get("series") or []
    ]
    df = pd.DataFrame(rows, columns=["date", "value"]).dropna()
    if df.empty:
        raise FetchError("BCCR returned no observations")
    return df


def fetch_bccr(code: str, start: str = C.FETCH_START, end: str | None = None) -> pd.DataFrame:
    token = get_secret("BCCR_TOKEN")
    if not token:
        raise MissingCredential("BCCR_TOKEN is not configured")
    end = end or date.today().isoformat()
    r = _request(
        "GET",
        f"{C.BCCR_API}/indicadoresEconomicos/{code}/series",
        params={"fechaInicio": start.replace("-", "/"), "fechaFin": end.replace("-", "/"), "idioma": "ES"},
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    return parse_bccr_series(r.json())


# ---------------------------------------------------------------- BLS
def parse_bls(payload: dict) -> tuple[pd.DataFrame, list[dict]]:
    """Return (observations, gaps). Non-numeric values (e.g. '-') are recorded as gaps with
    BLS's footnote, e.g. October 2025: 'Data unavailable due to the 2025 lapse in appropriations'."""
    if payload.get("status") != "REQUEST_SUCCEEDED":
        raise FetchError(f"BLS: {payload.get('status')} {payload.get('message')}")
    rows, gaps = [], []
    for s in payload["Results"]["series"]:
        for p in s["data"]:
            if not re.fullmatch(r"M(0[1-9]|1[0-2])", p["period"]):  # skip M13 annual average
                continue
            d = f"{p['year']}-{p['period'][1:]}-01"
            try:
                rows.append((d, float(p["value"])))
            except ValueError:
                notes = "; ".join(f.get("text", "") for f in p.get("footnotes") or [] if f.get("text"))
                gaps.append({"date": d, "reason": notes or f"non-numeric value {p['value']!r}"})
    return pd.DataFrame(rows, columns=["date", "value"]), gaps


def fetch_bls(series_id: str = C.BLS_SERIES, start_year: int | None = None) -> tuple[pd.DataFrame, list[dict]]:
    start_year = start_year or int(C.FETCH_START[:4])
    end_year = date.today().year
    key = get_secret("BLS_API_KEY")
    url, span = (C.BLS_V2, 20) if key else (C.BLS_V1, 10)
    frames, gaps = [], []
    for y0 in range(start_year, end_year + 1, span):
        body = {"seriesid": [series_id], "startyear": str(y0), "endyear": str(min(y0 + span - 1, end_year))}
        if key:
            body["registrationkey"] = key
        df, g = parse_bls(_request("POST", url, json=body).json())
        frames.append(df)
        gaps.extend(g)
    df = pd.concat(frames, ignore_index=True)
    if df.empty:
        raise FetchError("BLS returned no observations")
    return df, sorted(gaps, key=lambda x: x["date"])


# ---------------------------------------------------------------- World Bank
def parse_wgi(payload: list) -> dict[str, pd.DataFrame]:
    if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
        raise FetchError(f"World Bank: unexpected response {str(payload)[:200]}")
    out: dict[str, list] = {}
    for row in payload[1]:
        if row.get("value") is None:
            continue
        out.setdefault(row["countryiso3code"], []).append((f"{row['date']}-12-31", float(row["value"])))
    return {iso: pd.DataFrame(v, columns=["date", "value"]) for iso, v in out.items()}


def fetch_wgi() -> dict[str, pd.DataFrame]:
    url = C.WB_API.format(codes=";".join(C.WGI_COUNTRIES), indicator=C.WGI_INDICATOR)
    r = _request("GET", url, params={"format": "json", "date": f"{C.FETCH_START[:4]}:{date.today().year}",
                                     "per_page": 1000})
    return parse_wgi(r.json())


# ---------------------------------------------------------------- ICT
def pdf_text(content: bytes) -> str:
    import pdfplumber

    if not content.startswith(b"%PDF"):
        raise FetchError("ICT file is not a PDF")
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return "\n".join((p.extract_text() or "") for p in pdf.pages)


def find_latest_ict_report(html: str, base_url: str = C.ICT_STATS_PAGE) -> tuple[int, str]:
    """Return (year, url) of the newest monthly arrivals report in the 'recientes' section."""
    from bs4 import BeautifulSoup

    best: tuple[int, str] | None = None
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        href, text = a["href"], " ".join(a.get_text().split())
        if "recientes" not in requests.utils.unquote(href).lower():
            continue
        m = re.search(r"pdf\s*(20\d{2})", text, re.I)
        if m and (best is None or int(m.group(1)) > best[0]):
            best = (int(m.group(1)), urljoin(base_url, href))
    if best is None:
        raise FetchError("no monthly arrivals report link found on the ICT statistics page")
    return best


def ict_table_to_frames(table, source: str) -> pd.DataFrame:
    dates = [f"{table.year}-{m:02d}-01" for m in range(1, len(table.total) + 1)]
    return pd.concat(
        [
            pd.DataFrame({"date": dates, "value": table.total, "series_id": "arrivals_total", "source": source}),
            pd.DataFrame({"date": dates, "value": table.us, "series_id": "arrivals_us", "source": source}),
        ],
        ignore_index=True,
    )


def load_ict_backfill() -> pd.DataFrame:
    df = pd.read_csv(C.ICT_BACKFILL_CSV, dtype={"series_id": str, "source": str})
    df["date"] = pd.to_datetime(df["date"])
    return df


def fetch_ict() -> tuple[pd.DataFrame, dict]:
    """Backfill CSV + newest monthly report. Newer report values override the backfill."""
    page = _request("GET", C.ICT_STATS_PAGE).text
    year, url = find_latest_ict_report(page)
    table = parse_country_month_table(pdf_text(_request("GET", url).content))
    if table.year != year:
        raise FetchError(f"ICT report linked as {year} contains table for {table.year}")
    latest = ict_table_to_frames(table, source=url)
    latest["date"] = pd.to_datetime(latest["date"])
    merged = (
        pd.concat([load_ict_backfill(), latest], ignore_index=True)
        .drop_duplicates(["series_id", "date"], keep="last")
        .sort_values(["series_id", "date"])
    )
    info = {"latest_report_url": url, "latest_report_year": year, "latest_report_months": len(table.total)}
    return merged, info


# ---------------------------------------------------------------- jobs
def run_job(job_id: str) -> tuple[dict[str, pd.DataFrame], dict]:
    """Fetch one job live. Returns ({series_id: tidy frame}, extra metadata)."""
    series_ids = C.jobs()[job_id]
    start = pd.Timestamp(C.FETCH_START)
    extra: dict = {}
    if job_id.startswith("bccr_"):
        spec = C.SERIES[series_ids[0]]
        raw = {spec.id: fetch_bccr(spec.code)}
    elif job_id == "bls":
        df, gaps = fetch_bls()
        raw = {"cpi_us": df}
        extra = {"known_gaps": gaps} if gaps else {}
    elif job_id == "wgi":
        by_iso = fetch_wgi()
        missing = set(C.WGI_COUNTRIES) - set(by_iso)
        if missing:
            raise FetchError(f"World Bank returned no data for {sorted(missing)}")
        raw = {sid: by_iso[iso] for iso, sid in C.WGI_COUNTRIES.items()}
    elif job_id == "ict":
        merged, extra = fetch_ict()
        raw = {sid: merged.loc[merged.series_id == sid, ["date", "value"]] for sid in series_ids}
    else:
        raise KeyError(job_id)
    out = {}
    for sid, df in raw.items():
        t = tidy(normalize_dates(df, C.SERIES[sid].frequency), sid)
        t = t[t["date"] >= start].reset_index(drop=True)
        if t.empty:
            raise FetchError(f"{sid}: no observations on or after {C.FETCH_START}")
        out[sid] = t
    return out, extra
