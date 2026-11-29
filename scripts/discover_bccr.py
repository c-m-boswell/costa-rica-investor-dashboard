"""Phase 1 discovery: locate and confirm BCCR series codes via the official SDDE API.

The BCCR's catalogue of indicators is downloaded from the API itself
(`indicadoresEconomicos/descargar`), searched for each series the dashboard needs,
and every candidate code is confirmed by fetching its metadata and data.

Credentials: BCCR_TOKEN (and optionally BCCR_EMAIL) are read from environment
variables, falling back to .streamlit/secrets.toml for local runs. The token is
never printed.

Usage:
    python scripts/discover_bccr.py catalog          # download + summarise catalogue
    python scripts/discover_bccr.py search WORD ...  # search catalogue names
    python scripts/discover_bccr.py check CODE ...   # metadata + first/last obs for codes
    python scripts/discover_bccr.py token-info       # token expiry (claims only, never the token)
"""
from __future__ import annotations

import base64
import json
import os
import sys
import tomllib
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://apim.bccr.fi.cr/SDDE/api/Bccr.GE.SDDE.Publico.Indicadores.API"
OUT = ROOT / "discovery"
RAW = OUT / "raw"


def load_secret(name: str) -> str | None:
    val = os.environ.get(name)
    if val:
        return val.strip()
    path = ROOT / ".streamlit" / "secrets.toml"
    if path.exists():
        with path.open("rb") as fh:
            val = tomllib.load(fh).get(name)
        if val:
            return str(val).strip()
    return None


def session() -> requests.Session:
    token = load_secret("BCCR_TOKEN")
    if not token:
        sys.exit("BCCR_TOKEN not set (env var or .streamlit/secrets.toml).")
    s = requests.Session()
    s.headers.update(
        {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (costa-rica-investor-dashboard)",
        }
    )
    return s


def get(s: requests.Session, path: str, **params) -> requests.Response:
    r = s.get(f"{BASE}/{path}", params=params, timeout=120)
    if r.status_code != 200:
        # Never echo request headers (they contain the token).
        raise RuntimeError(f"HTTP {r.status_code} for {path}: {r.text[:300]}")
    return r


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def cmd_catalog() -> None:
    s = session()
    RAW.mkdir(parents=True, exist_ok=True)
    for kind, path in [("indicadores", "indicadoresEconomicos/descargar"), ("cuadros", "cuadro/descargar")]:
        r = get(s, path, idioma="ES")
        f = RAW / f"catalogo_{kind}.xlsx"
        f.write_bytes(r.content)
        xl = pd.ExcelFile(f)
        print(f"{kind}: saved {f.name} ({len(r.content):,} bytes); sheets={xl.sheet_names}")
        for sh in xl.sheet_names:
            df = xl.parse(sh, header=None, nrows=8)
            print(df.to_string(max_colwidth=40))


def load_catalog() -> pd.DataFrame:
    f = RAW / "catalogo_indicadores.xlsx"
    if not f.exists():
        sys.exit("Run `catalog` first.")
    raw = pd.read_excel(f, header=None)
    # find header row (first row containing a 'cod' column)
    hdr = next(i for i, row in raw.iterrows() if any("cod" in norm(v) for v in row if isinstance(v, str)))
    df = pd.read_excel(f, header=hdr)
    df.columns = [str(c).strip() for c in df.columns]
    return df


def cmd_search(words: list[str]) -> None:
    df = load_catalog()
    text = df.astype(str).agg(" | ".join, axis=1).map(norm)
    mask = pd.Series(True, index=df.index)
    for w in words:
        mask &= text.str.contains(norm(w), regex=False)
    with pd.option_context("display.max_colwidth", 90, "display.width", 250, "display.max_rows", 300):
        print(df[mask].to_string())
    print(f"{mask.sum()} matches")


def cmd_check(codes: list[str]) -> None:
    s = session()
    today = date.today()
    for code in codes:
        try:
            meta = get(s, f"indicadoresEconomicos/{code}/metadata", idioma="ES").json()
            m = (meta.get("datos") or [{}])[0]
            ser = get(
                s,
                f"indicadoresEconomicos/{code}/series",
                fechaInicio="2013/12/01",
                fechaFin=today.strftime("%Y/%m/%d"),
                idioma="ES",
            ).json()
            pts = [p for d in ser.get("datos", []) for p in d.get("series", [])]
            pts = [p for p in pts if p.get("valorDatoPorPeriodo") is not None]
            first, last = (pts[0], pts[-1]) if pts else ({}, {})
            print(
                f"{code}: {m.get('nombre')!r} | {m.get('periodicidad')} | {m.get('unidadDeMedida')} | "
                f"catalog first={m.get('primerDato')} last={m.get('ultimoDatoSerie')} | "
                f"fetched n={len(pts)} first={first.get('fecha')}={first.get('valorDatoPorPeriodo')} "
                f"last={last.get('fecha')}={last.get('valorDatoPorPeriodo')}"
            )
            RAW.mkdir(parents=True, exist_ok=True)
            (RAW / f"series_{code}.json").write_text(json.dumps({"metadata": meta, "series": ser}, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            print(f"{code}: ERROR {exc}")


def cmd_token_info() -> None:
    token = load_secret("BCCR_TOKEN") or ""
    parts = token.split(".")
    if len(parts) != 3:
        print(f"Token is not a JWT (length {len(token)}); no expiry claims to read.")
        return
    pad = parts[1] + "=" * (-len(parts[1]) % 4)
    claims = json.loads(base64.urlsafe_b64decode(pad))
    for k in ("iat", "nbf", "exp"):
        if k in claims:
            try:
                print(k, datetime.fromtimestamp(claims[k], tz=timezone.utc).isoformat())
            except (OSError, OverflowError, ValueError):
                print(k, claims[k], "(raw; outside datetime range)")
    print("claim keys:", sorted(claims))


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["catalog"]
    {"catalog": lambda: cmd_catalog(), "search": lambda: cmd_search(args),
     "check": lambda: cmd_check(args), "token-info": lambda: cmd_token_info()}[cmd]()
