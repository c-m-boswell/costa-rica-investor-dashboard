"""Fetch every series live and update the snapshots in data/.

A failed fetch never deletes or overwrites an existing snapshot. The run is summarised
in data/refresh_log.json (status per series: ok / snapshot / failed).

Credentials come from environment variables (or the local, git-ignored
.streamlit/secrets.toml). Tokens are never printed.

Usage:
    python scripts/refresh_data.py            # all jobs
    python scripts/refresh_data.py --job ict  # a single job
    python scripts/refresh_data.py --strict   # exit 1 if any series is not "ok"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dashboard import config as C  # noqa: E402
from dashboard.data import OK, load_all, persist  # noqa: E402
from dashboard.storage import now_utc  # noqa: E402

LOG = C.DATA_DIR / "refresh_log.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", action="append", help="job id(s) to run; default all")
    ap.add_argument("--strict", action="store_true", help="exit non-zero unless every series is ok")
    args = ap.parse_args()

    started = now_utc()
    results = load_all(jobs=args.job)
    written = persist(results)

    rows = []
    for sid, r in sorted(results.items()):
        rows.append({
            "series_id": sid,
            "status": r.status,
            "last_obs": r.meta.get("last_obs"),
            "rows": int(len(r.df)),
            "fetched_at": r.meta.get("fetched_at"),
            "message": r.message,
        })
        print(f"{r.status:9} {sid:26} last_obs={r.meta.get('last_obs')} rows={len(r.df)} {r.message}")

    log = {"run_started": started, "run_finished": now_utc(), "series": rows}
    if args.job and LOG.exists():  # partial run: merge into the previous log
        prev = {x["series_id"]: x for x in json.loads(LOG.read_text(encoding="utf-8"))["series"]}
        prev.update({x["series_id"]: x for x in rows})
        log["series"] = sorted(prev.values(), key=lambda x: x["series_id"])
    LOG.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8", newline="\n")

    n_ok = sum(r.status == OK for r in results.values())
    print(f"\n{n_ok}/{len(results)} series fetched live; {len(written)} snapshots written.")
    return 1 if args.strict and n_ok != len(results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
