"""Isolated cookie loader: prefers environment variable over local file."""

import os
from pathlib import Path


def load_cookie(env_key: str = "LQ_COOKIE", cookie_file: str = "cookie.txt") -> str:
    """Load session cookie from env first, falling back to a local file."""
    cookie = os.getenv(env_key, "").strip()
    if cookie:
        return cookie

    path = Path(cookie_file)
    if path.exists():
        return path.read_text(encoding="utf-8").strip()

    return ""
