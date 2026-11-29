"""Snapshot storage: tidy CSV (date, value, series_id) plus a metadata JSON per series."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .config import DATA_DIR, SERIES, SeriesSpec

COLUMNS = ["date", "value", "series_id"]


def csv_path(series_id: str, data_dir: Path = DATA_DIR) -> Path:
    return data_dir / f"{series_id}.csv"


def meta_path(series_id: str, data_dir: Path = DATA_DIR) -> Path:
    return data_dir / f"{series_id}.meta.json"


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def tidy(df: pd.DataFrame, series_id: str) -> pd.DataFrame:
    """Normalise to columns date (datetime64), value (float), series_id; sorted, de-duplicated."""
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df["date"]).dt.normalize(),
            "value": pd.to_numeric(df["value"], errors="coerce"),
        }
    )
    out = out.dropna(subset=["value"]).drop_duplicates("date", keep="last").sort_values("date")
    out["series_id"] = series_id
    return out.reset_index(drop=True)[COLUMNS]


def build_meta(spec: SeriesSpec, df: pd.DataFrame, fetched_at: str, **extra) -> dict:
    return {
        "series_id": spec.id,
        "name": spec.name,
        "source": spec.source,
        "source_url": spec.source_url,
        "catalog_url": spec.catalog_url,
        "code": spec.code,
        "units": spec.units,
        "frequency": spec.frequency,
        "fetched_at": fetched_at,
        "first_obs": df["date"].min().date().isoformat() if len(df) else None,
        "last_obs": df["date"].max().date().isoformat() if len(df) else None,
        "row_count": int(len(df)),
        "notes": spec.notes,
        **extra,
    }


def save_snapshot(df: pd.DataFrame, meta: dict, data_dir: Path = DATA_DIR) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    sid = meta["series_id"]
    out = df.copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out.to_csv(csv_path(sid, data_dir), index=False, lineterminator="\n")
    meta_path(sid, data_dir).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
                                        newline="\n")


def load_snapshot(series_id: str, data_dir: Path = DATA_DIR) -> tuple[pd.DataFrame, dict]:
    """Load a committed snapshot. Raises FileNotFoundError if absent."""
    df = pd.read_csv(csv_path(series_id, data_dir), dtype={"series_id": str})
    df = tidy(df, series_id)
    mp = meta_path(series_id, data_dir)
    meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {"series_id": series_id}
    return df, meta


def spec(series_id: str) -> SeriesSpec:
    return SERIES[series_id]
