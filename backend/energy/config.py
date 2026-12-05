"""Project paths and environment configuration."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data" / "sample"                      # small open example file, committed
SANDBOX_COMPANY = ROOT / "data" / "sandbox_foretag" / "underlag"  # a made-up company, see scripts/
CURRENT_PROJECT = ROOT / "data" / "customers" / "current"  # uploaded data and answers, git-ignored
FRONTEND = ROOT / "frontend" / "dist"


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader. Existing environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        if value:
            os.environ.setdefault(key.strip(), value)


load_dotenv()
