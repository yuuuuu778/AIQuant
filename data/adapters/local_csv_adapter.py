from pathlib import Path

import pandas as pd

from data.adapters.base import BaseDataAdapter, DataFetchError
from data.data_schema import normalize_date_string, normalize_symbol, standardize_daily_bars


class LocalCSVAdapter(BaseDataAdapter):
    def __init__(self, csv_path: str | Path):
        self.csv_path = Path(csv_path)

    def fetch_daily_bars(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        normalized_symbol = normalize_symbol(symbol)
        if not self.csv_path.exists():
            raise DataFetchError(f"Local CSV file not found: {self.csv_path}")

        try:
            raw = pd.read_csv(self.csv_path)
        except Exception as exc:
            raise DataFetchError(f"Failed to read local CSV file {self.csv_path}: {exc}") from exc

        df = standardize_daily_bars(raw, symbol=normalized_symbol, adjust=adjust, source="local_csv")
        start = normalize_date_string(start_date)
        end = normalize_date_string(end_date)
        df = df[(df["date"] >= start) & (df["date"] <= end)].copy()
        return df

