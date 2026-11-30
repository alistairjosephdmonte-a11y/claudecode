from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = Path(os.environ.get("RADAR_DATA_DIR", ROOT / "data"))
REPORTS_DIR = Path(os.environ.get("RADAR_REPORTS_DIR", ROOT / "reports"))
LOGS_DIR = Path(os.environ.get("RADAR_LOGS_DIR", ROOT / "logs"))


def load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@lru_cache(maxsize=None)
def load(name: str) -> dict:
    with open(CONFIG_DIR / f"{name}.yaml") as fh:
        return yaml.safe_load(fh) or {}


def learned_keywords() -> list[str]:
    path = DATA_DIR / "learned_keywords.json"
    if path.exists():
        return json.loads(path.read_text()).get("terms", [])
    return []


def db_path() -> Path:
    return Path(os.environ.get("RADAR_DB", DATA_DIR / "radar.db"))
