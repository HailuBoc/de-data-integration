"""Load pipeline configuration."""

from pathlib import Path

import yaml


def load_config(config_path: str | Path = "config/dummy.yml") -> dict:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)
