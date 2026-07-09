import re
from datetime import date
from typing import Any

import pandas as pd


STANDARD_COLUMNS = [
    "date",
    "symbol",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "amount",
    "adjust",
    "source",
]

COLUMN_ALIASES = {
    "日期": "date",
    "date": "date",
    "交易日期": "date",
    "代码": "symbol",
    "股票代码": "symbol",
    "symbol": "symbol",
    "开盘": "open",
    "open": "open",
    "最高": "high",
    "high": "high",
    "最低": "low",
    "low": "low",
    "收盘": "close",
    "close": "close",
    "成交量": "volume",
    "volume": "volume",
    "成交额": "amount",
    "amount": "amount",
}


def normalize_symbol(symbol: str) -> str:
    value = str(symbol).strip().upper()
    value = value.replace(".", "")
    if re.fullmatch(r"\d{6}", value):
        return value
    prefix_match = re.fullmatch(r"(SH|SZ)(\d{6})", value)
    if prefix_match:
        return prefix_match.group(2)
    suffix_match = re.fullmatch(r"(\d{6})(SH|SZ)", value)
    if suffix_match:
        return suffix_match.group(1)
    raise ValueError(f"Invalid A-share symbol: {symbol}")


def normalize_date_string(value: str | date | pd.Timestamp) -> str:
    timestamp = pd.to_datetime(value)
    if pd.isna(timestamp):
        raise ValueError(f"Invalid date: {value}")
    return timestamp.strftime("%Y-%m-%d")


def to_akshare_date(value: str | date | pd.Timestamp) -> str:
    return normalize_date_string(value).replace("-", "")


def standardize_daily_bars(
    df: pd.DataFrame,
    symbol: str,
    adjust: str = "qfq",
    source: str = "unknown",
) -> pd.DataFrame:
    normalized_symbol = normalize_symbol(symbol)
    if df is None:
        df = pd.DataFrame()
    working = df.copy()
    working = working.rename(columns={column: COLUMN_ALIASES.get(str(column), column) for column in working.columns})

    working["symbol"] = normalized_symbol

    if "amount" not in working.columns:
        working["amount"] = pd.NA
    if "adjust" not in working.columns:
        working["adjust"] = adjust
    if "source" not in working.columns:
        working["source"] = source

    for column in ("open", "high", "low", "close", "volume", "amount"):
        if column in working.columns:
            working[column] = pd.to_numeric(working[column], errors="coerce")

    if "date" in working.columns:
        working["date"] = pd.to_datetime(working["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    for column in STANDARD_COLUMNS:
        if column not in working.columns:
            working[column] = pd.NA

    working["symbol"] = normalized_symbol
    working["adjust"] = adjust
    working["source"] = source
    return working[STANDARD_COLUMNS].copy()


def dataframe_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    clean = df.copy()
    clean = clean.where(pd.notnull(clean), None)
    records = []
    for item in clean.to_dict(orient="records"):
        records.append(
            {
                "date": item.get("date"),
                "symbol": item.get("symbol"),
                "open": item.get("open"),
                "high": item.get("high"),
                "low": item.get("low"),
                "close": item.get("close"),
                "volume": item.get("volume"),
                "amount": item.get("amount"),
                "adjust": item.get("adjust"),
                "source": item.get("source"),
            }
        )
    return records
