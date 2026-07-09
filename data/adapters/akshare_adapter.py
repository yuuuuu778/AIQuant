import pandas as pd

from data.adapters.base import BaseDataAdapter, DataFetchError
from data.data_schema import normalize_symbol, standardize_daily_bars, to_akshare_date


class AkshareDataAdapter(BaseDataAdapter):
    def fetch_daily_bars(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        normalized_symbol = normalize_symbol(symbol)
        try:
            import akshare as ak
        except ImportError as exc:
            raise DataFetchError("AKShare is not installed. Install it with `pip install akshare` to fetch live data.") from exc

        try:
            raw = ak.stock_zh_a_hist(
                symbol=normalized_symbol,
                period="daily",
                start_date=to_akshare_date(start_date),
                end_date=to_akshare_date(end_date),
                adjust=adjust,
            )
        except Exception as exc:
            raise DataFetchError(f"AKShare daily data fetch failed for {normalized_symbol}: {exc}") from exc

        return standardize_daily_bars(raw, symbol=normalized_symbol, adjust=adjust, source="akshare")

