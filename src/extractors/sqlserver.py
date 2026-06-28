"""SQL Server core sales extractor."""

import pandas as pd

from src.extractors.base_extractor import BaseExtractor


class SqlServerExtractor(BaseExtractor):
    """Extract core SQL Server sales from a CSV fixture."""

    def extract(self) -> pd.DataFrame:
        return self._read_csv(dtype={"tx_id": "Int64", "is_refunded": "Int64"})
