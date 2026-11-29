"""The verification script must catch bad data (run against corrupted copies of the snapshots)."""
import importlib.util
import shutil
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from dashboard import config as C

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def verify(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("verify_data", ROOT / "scripts" / "verify_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    data = tmp_path / "data"
    shutil.copytree(C.DATA_DIR, data)
    monkeypatch.setattr(C, "DATA_DIR", data)
    mod.rows.clear()
    return mod, data


def statuses(mod, sid):
    return {r["check"]: r["status"] for r in mod.rows if r["series_id"] == sid}


def test_clean_snapshot_passes(verify):
    mod, _ = verify
    mod.check_series("cpi_cr")
    s = statuses(mod, "cpi_cr")
    assert s["format"] == s["coverage"] == s["range"] == s["metadata"] == "PASS"


def test_duplicate_and_out_of_range_values_fail(verify):
    mod, data = verify
    df = pd.read_csv(data / "tpm.csv")
    df = pd.concat([df, df.tail(1)])
    df.loc[df.index[0], "value"] = 99.0  # impossible policy rate
    df.to_csv(data / "tpm.csv", index=False)
    mod.check_series("tpm")
    s = statuses(mod, "tpm")
    assert s["format"] == "FAIL" and s["range"] == "FAIL"


def test_undocumented_gap_fails_documented_gap_passes(verify):
    mod, data = verify
    df = pd.read_csv(data / "cpi_cr.csv")
    df[df["date"] != "2020-05-01"].to_csv(data / "cpi_cr.csv", index=False)
    mod.check_series("cpi_cr")
    mod.check_series("cpi_us")  # has a documented Oct 2025 gap
    assert statuses(mod, "cpi_cr")["coverage"] == "FAIL"
    assert statuses(mod, "cpi_us")["coverage"] == "PASS"


def test_late_start_fails_coverage(verify):
    mod, data = verify
    df = pd.read_csv(data / "itcer.csv")
    df[df["date"] >= "2016-01-01"].to_csv(data / "itcer.csv", index=False)
    mod.check_series("itcer")
    assert statuses(mod, "itcer")["coverage"] == "FAIL"


def test_old_daily_series_is_stale_not_failed(verify):
    mod, data = verify
    df = pd.read_csv(data / "fx_sell.csv")
    cutoff = (date.today() - timedelta(days=30)).isoformat()
    df[df["date"] <= cutoff].to_csv(data / "fx_sell.csv", index=False)
    mod.check_series("fx_sell")
    s = statuses(mod, "fx_sell")
    assert s["freshness"] == "STALE"
    assert s["metadata"] == "FAIL"  # meta.json no longer matches the CSV
    assert "FAIL" not in (s["format"], s["range"])


def test_full_run_writes_reports_and_transformations_match(verify, monkeypatch, tmp_path):
    # Spot checks can legitimately fail after a publisher revision (that is what they are for), so this
    # test only requires the reports to be written and every transformation check to pass.
    mod, _ = verify
    monkeypatch.setattr(mod, "OUT_DIR", tmp_path / "verification")
    (tmp_path / "verification").mkdir()
    shutil.copy(ROOT / "verification" / "reference_values.yaml", tmp_path / "verification")
    mod.main()
    assert (tmp_path / "verification" / "report.md").exists() and (tmp_path / "verification" / "report.csv").exists()
    transform = [r for r in mod.rows if r["series_id"] == "transform"]
    assert len(transform) > 20 and all(r["status"] == "PASS" for r in transform), transform
