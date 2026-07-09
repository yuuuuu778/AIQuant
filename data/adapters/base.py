from abc import ABC, abstractmethod

import pandas as pd


class DataFetchError(RuntimeError):
    pass


class BaseDataAdapter(ABC):
    @abstractmethod
    def fetch_daily_bars(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        pass

