"""Load series live with automatic fallback to the last committed snapshot.

Status values per series:
  "ok"        live fetch succeeded
  "snapshot"  live fetch failed; the committed snapshot in data/ is used
  "failed"    live fetch failed and no snapshot exists
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pandas as pd

from . import config as C
from .credentials import redact
from .fetchers import run_job
from .storage import build_meta, load_snapshot, now_utc, save_snapshot

OK, SNAPSHOT, FAILED = "ok", "snapshot", "failed"

JobRunner = Callable[[str], tuple[dict[str, pd.DataFrame], dict]]


@dataclass
class SeriesResult:
    series_id: str
    df: pd.DataFrame
    meta: dict
    status: str
    message: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def snapshot_date(self) -> str | None:
        """Date of the snapshot in use (from its fetched_at), for the fallback warning."""
        if self.status != SNAPSHOT:
            return None
        return (self.meta.get("fetched_at") or "")[:10] or None


def _fallback(series_ids: list[str], error: str, data_dir: Path) -> dict[str, SeriesResult]:
    out = {}
    for sid in series_ids:
        try:
            df, meta = load_snapshot(sid, data_dir)
            out[sid] = SeriesResult(sid, df, meta, SNAPSHOT, f"Live fetch failed ({error}); using snapshot.")
        except FileNotFoundError:
            out[sid] = SeriesResult(sid, pd.DataFrame(columns=["date", "value", "series_id"]),
                                    {"series_id": sid}, FAILED, f"Live fetch failed ({error}) and no snapshot exists.")
    return out


def load_job(job_id: str, *, live: bool = True, runner: JobRunner = run_job,
             data_dir: Path = C.DATA_DIR) -> dict[str, SeriesResult]:
    """Fetch a job live (if `live`), falling back to snapshots on any error."""
    series_ids = C.jobs()[job_id]
    if not live:
        return _fallback(series_ids, "live fetch disabled", data_dir)
    try:
        frames, extra = runner(job_id)
        extra = dict(extra)
        # A caching runner (the app) passes the time of the real fetch; default to now.
        fetched_at = extra.pop("fetched_at", None) or now_utc()
        return {
            sid: SeriesResult(sid, frames[sid], build_meta(C.SERIES[sid], frames[sid], fetched_at, **extra), OK,
                              extra=extra)
            for sid in series_ids
        }
    except Exception as exc:  # noqa: BLE001 - any failure triggers the fallback
        return _fallback(series_ids, redact(f"{type(exc).__name__}: {exc}"), data_dir)


def load_all(*, live: bool = True, runner: JobRunner = run_job, data_dir: Path = C.DATA_DIR,
             jobs: list[str] | None = None) -> dict[str, SeriesResult]:
    out: dict[str, SeriesResult] = {}
    for job_id in jobs or C.jobs():
        out.update(load_job(job_id, live=live, runner=runner, data_dir=data_dir))
    return out


def persist(results: dict[str, SeriesResult], data_dir: Path = C.DATA_DIR) -> list[str]:
    """Write live results to snapshots. Snapshot/failed results leave existing files untouched."""
    written = []
    for sid, res in results.items():
        if res.status == OK:
            save_snapshot(res.df, res.meta, data_dir)
            written.append(sid)
    return written
