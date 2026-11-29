"""Credential lookup and redaction.

Order of lookup for a secret NAME:
1. Environment variable NAME (scripts, CI).
2. Streamlit secrets (the deployed app), only when running inside Streamlit.
3. Local `.streamlit/secrets.toml` (git-ignored), so local scripts work without exporting.

Secret values are never logged. Use `redact()` on any text that might be shown.
"""
from __future__ import annotations

import os
import tomllib
from functools import lru_cache

from .config import ROOT

SECRET_NAMES = ("BCCR_TOKEN", "BCCR_EMAIL", "BLS_API_KEY")


def _from_streamlit(name: str) -> str | None:
    try:
        import streamlit as st
        from streamlit.runtime import exists as runtime_exists

        if not runtime_exists():
            return None
        val = st.secrets.get(name)
        return str(val).strip() if val else None
    except Exception:  # noqa: BLE001  (no secrets file, not in Streamlit, etc.)
        return None


@lru_cache(maxsize=1)
def _local_toml() -> dict:
    path = ROOT / ".streamlit" / "secrets.toml"
    if not path.exists():
        return {}
    try:
        with path.open("rb") as fh:
            return tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def get_secret(name: str) -> str | None:
    val = os.environ.get(name)
    if val and val.strip():
        return val.strip()
    val = _from_streamlit(name)
    if val:
        return val
    val = _local_toml().get(name)
    return str(val).strip() if val else None


def redact(text: object) -> str:
    """Replace any known secret value in `text` with ***."""
    out = str(text)
    for name in SECRET_NAMES:
        val = get_secret(name)
        if val and len(val) >= 4:
            out = out.replace(val, "***")
    return out


class MissingCredential(RuntimeError):
    pass
