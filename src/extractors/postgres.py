"""PostgreSQL acquired sales extractor."""

import pandas as pd

from src.extractors.base_extractor import BaseExtractor


class PostgresExtractor(BaseExtractor):
    """Extract acquired PostgreSQL sales from a CSV fixture."""

    def extract(self) -> pd.DataFrame:
        return self._read_csv(dtype={"id": "Int64", "customer_id": "Int64"})
