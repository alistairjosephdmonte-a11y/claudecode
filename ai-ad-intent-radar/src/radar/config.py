from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = Path(os.environ.get("RADAR_CONFIG_DIR", ROOT / "config"))
DATA_DIR = Path(os.environ.get("RADAR_DATA_DIR", ROOT / "data"))
REPORTS_DIR = Path(os.environ.get("RADAR_REPORTS_DIR", ROOT / "reports"))
LOGS_DIR = Path(os.environ.get("RADAR_LOGS_DIR", ROOT / "logs"))
DB_PATH = Path(os.environ.get("RADAR_DB_PATH", DATA_DIR / "radar.db"))


@lru_cache(maxsize=None)
def load(name: str) -> dict:
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def save(name: str, data: dict) -> None:
    with open(CONFIG_DIR / f"{name}.yaml", "w", encoding="utf-8") as fh:
        yaml.safe_dump(data, fh, sort_keys=False, allow_unicode=True)
    load.cache_clear()
