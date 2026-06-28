"""Abstract extractor contract for source-system data pulls."""

from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd


class BaseExtractor(ABC):
    """Read source data from a CSV fixture or live database connection."""

    def __init__(self, source_path: str | Path) -> None:
        self.source_path = Path(source_path)

    @abstractmethod
    def extract(self) -> pd.DataFrame:
        """Return raw source rows as a DataFrame."""

    def _read_csv(self, **kwargs) -> pd.DataFrame:
        if not self.source_path.exists():
            raise FileNotFoundError(f"Source file not found: {self.source_path}")
        return pd.read_csv(self.source_path, **kwargs)
