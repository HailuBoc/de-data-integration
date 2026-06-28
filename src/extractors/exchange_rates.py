"""Exchange rate reference extractor."""

import pandas as pd

from src.extractors.base_extractor import BaseExtractor


class ExchangeRatesExtractor(BaseExtractor):
    """Extract currency conversion rates from a CSV fixture."""

    def extract(self) -> pd.DataFrame:
        return self._read_csv(dtype={"rate_to_usd": "float64"})
