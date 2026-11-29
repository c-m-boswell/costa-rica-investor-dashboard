"""Build data/ict_arrivals_backfill.csv from official ICT files (Jan 2013 to latest month).

Sources (see dashboard.config.ICT_BACKFILL_FILES and docs/data_sources.md):
  2013-2016  Anuario 2017, Cuadro 13 (total) and Cuadro 19 (US), month x year tables
  2017-2024  Anuario <year>, Cuadro 1 (all ports, by country and month)
  2025       December 2025 monthly report, Cuadro 1
  2026-      newest monthly report linked on the ICT statistics page, Cuadro 1

Checks (the script stops on any failure):
  * every row split is unique and months sum to the printed row/column total;
  * annual totals match ICT's annual workbook (total 2013-2025; US 2017-2025);
  * overlapping sources agree (2017 from Cuadros 13/19 vs Anuario 2017 Cuadro 1).

Usage: python scripts/build_ict_backfill.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import openpyxl  # noqa: E402
import pandas as pd  # noqa: E402

from dashboard import config as C  # noqa: E402
from dashboard.fetchers import _request, find_latest_ict_report, ict_table_to_frames, pdf_text  # noqa: E402
from dashboard.ict_parse import parse_country_month_table, parse_multi_year_table  # noqa: E402

CACHE = C.CACHE_DIR / "ict"


def download(key: str, url: str, suffix: str) -> Path:
    """Download each file into its own cache folder (re-used if present)."""
    folder = CACHE / key
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{key}{suffix}"
    if not path.exists():
        path.write_bytes(_request("GET", url).content)
    return path


def text_of(key: str, url: str) -> str:
    txt = download(key, url, ".pdf").with_suffix(".txt")
    if not txt.exists():
        txt.write_text(pdf_text(download(key, url, ".pdf").read_bytes()), encoding="utf-8")
    return txt.read_text(encoding="utf-8")


def annual_from_xlsx(path: Path) -> tuple[dict[int, int], dict[int, int]]:
    wb = openpyxl.load_workbook(path, data_only=True)
    totals = {}
    for row in wb["TV_1951-2025"].iter_rows(values_only=True):
        if isinstance(row[1], int) and isinstance(row[2], (int, float)) and 1950 < row[1] < 2100:
            totals[row[1]] = int(row[2])
    us, years = {}, None
    for row in wb["Todas_vías"].iter_rows(values_only=True):
        vals = list(row)
        if years is None and sum(isinstance(v, int) and 2000 < v < 2100 for v in vals) >= 5:
            years = [(i, v) for i, v in enumerate(vals) if isinstance(v, int) and 2000 < v < 2100]
            years = years[: len({y for _, y in years})]  # first block = levels, not variations
        if years and any(isinstance(v, str) and v.strip() == "Estados Unidos" for v in vals):
            us = {y: int(vals[i]) for i, y in years}
            break
    return totals, us


def main() -> None:
    frames: list[pd.DataFrame] = []
    used: list[str] = []

    for f in C.ICT_BACKFILL_FILES:
        text = text_of(f.key, f.url)
        if f.kind == "multi_year":
            tot = parse_multi_year_table(text, "TODAS LAS VIAS, POR MES. 2007-2017")
            us = parse_multi_year_table(text, "DE ESTADOS UNIDOS A COSTA RICA, POR MES. 2007-2017")
            for y in f.years:
                dates = [f"{y}-{m:02d}-01" for m in range(1, 13)]
                frames.append(pd.DataFrame({"date": dates, "value": tot[y], "series_id": "arrivals_total",
                                            "source": f.url}))
                frames.append(pd.DataFrame({"date": dates, "value": us[y], "series_id": "arrivals_us",
                                            "source": f.url}))
            overlap_2017 = (tot[2017], us[2017])
        else:
            table = parse_country_month_table(text)
            assert table.year == f.years[0], f"{f.key}: table year {table.year}"
            assert len(table.total) == 12, f"{f.key}: only {len(table.total)} months"
            frames.append(ict_table_to_frames(table, f.url))
            if f.key == "anuario_2017":
                assert (table.total, table.us) == overlap_2017, "2017 mismatch between Cuadro 1 and Cuadros 13/19"
                print("check: 2017 monthly values agree between Anuario 2017 Cuadro 1 and Cuadros 13/19")
        used.append(f"{f.label}: {f.url}")

    # Newest monthly report (current year to date).
    year, url = find_latest_ict_report(_request("GET", C.ICT_STATS_PAGE).text)
    latest = parse_country_month_table(text_of(f"recientes_{year}", url))
    assert latest.year == year
    frames.append(ict_table_to_frames(latest, url))
    used.append(f"Llegadas internacionales {year} monthly report (Jan-{latest.total.__len__():02d}), Cuadro 1: {url}")

    df = pd.concat(frames, ignore_index=True)
    df = df.drop_duplicates(["series_id", "date"], keep="last").sort_values(["series_id", "date"])
    df["value"] = df["value"].astype(int)

    # Cross-check annual totals with ICT's annual workbook.
    xlsx = download(C.ICT_ANNUAL_XLSX.key, C.ICT_ANNUAL_XLSX.url, ".xlsx")
    annual_total, annual_us = annual_from_xlsx(xlsx)
    sums = df.assign(year=pd.to_datetime(df.date).dt.year).groupby(["series_id", "year"]).value.agg(["sum", "count"])
    for (sid, y), row in sums.iterrows():
        if row["count"] != 12:
            continue
        ref = (annual_total if sid == "arrivals_total" else annual_us).get(y)
        if ref is not None:
            assert row["sum"] == ref, f"{sid} {y}: months sum {row['sum']} != ICT annual {ref}"
    checked_t = sorted(y for (s, y), r in sums.iterrows() if s == "arrivals_total" and r["count"] == 12
                       and y in annual_total)
    checked_u = sorted(y for (s, y), r in sums.iterrows() if s == "arrivals_us" and r["count"] == 12 and y in annual_us)
    print(f"check: annual totals match ICT workbook for total {checked_t[0]}-{checked_t[-1]} "
          f"and US {checked_u[0]}-{checked_u[-1]}")

    C.ICT_BACKFILL_CSV.parent.mkdir(parents=True, exist_ok=True)
    df[["date", "value", "series_id", "source"]].to_csv(C.ICT_BACKFILL_CSV, index=False, lineterminator="\n")
    print(f"wrote {C.ICT_BACKFILL_CSV.relative_to(ROOT)}: {len(df)} rows, "
          f"{df.date.min()} to {df.date.max()}")
    print("files used:\n  " + "\n  ".join(used))


if __name__ == "__main__":
    main()
