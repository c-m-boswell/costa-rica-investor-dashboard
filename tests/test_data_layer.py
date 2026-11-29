"""Data layer: storage, fallback-to-snapshot, date conventions, credential redaction."""
import pandas as pd
import pytest

from dashboard import config as C
from dashboard.credentials import redact
from dashboard.data import FAILED, OK, SNAPSHOT, load_job, persist
from dashboard.fetchers import FetchError, normalize_dates
from dashboard.storage import build_meta, load_snapshot, save_snapshot, tidy


def frame(dates, values, sid="tpm"):
    return tidy(pd.DataFrame({"date": dates, "value": values}), sid)


# ------------------------------------------------------------------ storage
def test_tidy_sorts_dedupes_and_coerces():
    df = tidy(pd.DataFrame({"date": ["2020-02-01", "2020-01-01", "2020-02-01", "2020-03-01"],
                            "value": ["2", "1", "3", None]}), "x")
    assert list(df.columns) == ["date", "value", "series_id"]
    assert df["date"].dt.strftime("%Y-%m-%d").tolist() == ["2020-01-01", "2020-02-01"]
    assert df["value"].tolist() == [1.0, 3.0]  # last duplicate wins, missing dropped


def test_snapshot_roundtrip(tmp_path):
    df = frame(["2024-01-01", "2024-01-02"], [4.0, 4.25])
    meta = build_meta(C.SERIES["tpm"], df, "2024-01-03T00:00:00+00:00")
    save_snapshot(df, meta, tmp_path)
    df2, meta2 = load_snapshot("tpm", tmp_path)
    pd.testing.assert_frame_equal(df, df2)
    assert meta2["first_obs"] == "2024-01-01" and meta2["last_obs"] == "2024-01-02"
    assert meta2["row_count"] == 2 and meta2["code"] == "3541"
    assert (tmp_path / "tpm.csv").read_text().splitlines()[0] == "date,value,series_id"


# ------------------------------------------------------------------ fallback
def failing_runner(job_id):
    raise FetchError("simulated outage")


def test_failed_fetch_uses_snapshot(tmp_path):
    df = frame(["2026-01-01"], [3.25])
    save_snapshot(df, build_meta(C.SERIES["tpm"], df, "2026-11-01T12:00:00+00:00"), tmp_path)
    res = load_job("bccr_3541", runner=failing_runner, data_dir=tmp_path)["tpm"]
    assert res.status == SNAPSHOT
    assert res.snapshot_date == "2026-11-01"
    assert "simulated outage" in res.message
    assert res.df["value"].tolist() == [3.25]


def test_failed_fetch_without_snapshot_is_failed(tmp_path):
    res = load_job("bccr_3541", runner=failing_runner, data_dir=tmp_path)["tpm"]
    assert res.status == FAILED and res.df.empty and res.snapshot_date is None


def test_fallback_applies_to_every_series_of_a_job(tmp_path):
    res = load_job("ict", runner=failing_runner, data_dir=tmp_path)
    assert set(res) == {"arrivals_total", "arrivals_us"}
    assert all(r.status == FAILED for r in res.values())


def test_successful_fetch_and_persist(tmp_path):
    def runner(job_id):
        return {"tpm": frame(["2026-11-27"], [2.75])}, {}

    res = load_job("bccr_3541", runner=runner, data_dir=tmp_path)
    assert res["tpm"].status == OK and res["tpm"].meta["last_obs"] == "2026-11-27"
    assert persist(res, tmp_path) == ["tpm"]
    assert load_snapshot("tpm", tmp_path)[0]["value"].tolist() == [2.75]


def test_persist_never_overwrites_with_fallback(tmp_path):
    df = frame(["2026-01-01"], [3.25])
    save_snapshot(df, build_meta(C.SERIES["tpm"], df, "2026-11-01T12:00:00+00:00"), tmp_path)
    before = (tmp_path / "tpm.csv").read_bytes()
    res = load_job("bccr_3541", runner=failing_runner, data_dir=tmp_path)
    assert persist(res, tmp_path) == []
    assert (tmp_path / "tpm.csv").read_bytes() == before


def test_live_disabled_reads_snapshot(tmp_path):
    df = frame(["2026-01-01"], [3.25])
    save_snapshot(df, build_meta(C.SERIES["tpm"], df, "2026-11-01T12:00:00+00:00"), tmp_path)
    assert load_job("bccr_3541", live=False, data_dir=tmp_path)["tpm"].status == SNAPSHOT


# ------------------------------------------------------------------ dates
@pytest.mark.parametrize("freq,raw,expected", [
    (C.MONTHLY, "2026-09-30", "2026-09-01"),
    (C.QUARTERLY, "2026-06-30", "2026-06-30"),
    (C.QUARTERLY, "2026-05-15", "2026-06-30"),
    (C.ANNUAL, "2025-12-31", "2025-12-31"),
    (C.DAILY, "2026-11-29", "2026-11-29"),
])
def test_date_conventions(freq, raw, expected):
    out = normalize_dates(pd.DataFrame({"date": [raw], "value": [1.0]}), freq)
    assert out["date"].iloc[0] == pd.Timestamp(expected)


# ------------------------------------------------------------------ secrets
def test_redact_hides_secret_values(monkeypatch):
    monkeypatch.setenv("BCCR_TOKEN", "super-secret-token-value")
    msg = redact("HTTP 401: invalid token super-secret-token-value")
    assert "super-secret" not in msg and "***" in msg


def test_fetch_error_messages_are_redacted(monkeypatch, tmp_path):
    monkeypatch.setenv("BCCR_TOKEN", "super-secret-token-value")

    def leaky(job_id):
        raise FetchError("server echoed super-secret-token-value")

    res = load_job("bccr_3541", runner=leaky, data_dir=tmp_path)["tpm"]
    assert "super-secret" not in res.message
