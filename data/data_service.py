import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from data.adapters.akshare_adapter import AkshareDataAdapter
from data.adapters.base import BaseDataAdapter, DataFetchError
from data.adapters.local_csv_adapter import LocalCSVAdapter
from data.data_quality import DataQualityResult, check_daily_bars_quality
from data.data_schema import normalize_date_string, normalize_symbol, standardize_daily_bars


@dataclass(frozen=True)
class DailyBarsResult:
    symbol: str
    start_date: str
    end_date: str
    adjust: str
    source: str
    cache_hit: bool
    cache_path: Path
    data: pd.DataFrame
    quality: DataQualityResult


def get_daily_bars(
    symbol: str,
    start_date: str,
    end_date: str,
    adjust: str = "qfq",
    force_refresh: bool = False,
    adapter: BaseDataAdapter | None = None,
    cache_dir: str | Path | None = None,
    local_fallback_path: str | Path | None = None,
) -> DailyBarsResult:
    normalized_symbol = normalize_symbol(symbol)
    normalized_start = normalize_date_string(start_date)
    normalized_end = normalize_date_string(end_date)
    normalized_adjust = adjust.lower()
    daily_cache_dir = Path(cache_dir) if cache_dir else get_daily_cache_dir()
    daily_cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = build_cache_path(daily_cache_dir, normalized_symbol, normalized_start, normalized_end, normalized_adjust)

    if cache_path.exists() and not force_refresh:
        df = _read_cache(cache_path, normalized_symbol, normalized_adjust)
        quality = check_daily_bars_quality(df)
        return DailyBarsResult(
            symbol=normalized_symbol,
            start_date=normalized_start,
            end_date=normalized_end,
            adjust=normalized_adjust,
            source="cache",
            cache_hit=True,
            cache_path=cache_path,
            data=df,
            quality=quality,
        )

    fetch_adapter = adapter or AkshareDataAdapter()
    try:
        df = fetch_adapter.fetch_daily_bars(normalized_symbol, normalized_start, normalized_end, normalized_adjust)
        source = _source_from_adapter(fetch_adapter)
    except Exception as exc:
        fallback_path = Path(local_fallback_path) if local_fallback_path else find_local_fallback_path(normalized_symbol)
        if fallback_path and fallback_path.exists():
            local_adapter = LocalCSVAdapter(fallback_path)
            df = local_adapter.fetch_daily_bars(normalized_symbol, normalized_start, normalized_end, normalized_adjust)
            source = "local_csv"
        else:
            message = str(exc) or exc.__class__.__name__
            if isinstance(exc, DataFetchError):
                raise
            raise DataFetchError(f"Daily data fetch failed for {normalized_symbol}: {message}") from exc

    df = standardize_daily_bars(df, normalized_symbol, normalized_adjust, source)
    quality = check_daily_bars_quality(df)
    if quality.valid:
        df.to_csv(cache_path, index=False, encoding="utf-8")

    return DailyBarsResult(
        symbol=normalized_symbol,
        start_date=normalized_start,
        end_date=normalized_end,
        adjust=normalized_adjust,
        source=source,
        cache_hit=False,
        cache_path=cache_path,
        data=df,
        quality=quality,
    )


def get_daily_cache_dir() -> Path:
    env_value = os.getenv("AIQUANT_DATA_CACHE_DIR")
    if env_value:
        return Path(env_value)
    return Path(__file__).resolve().parent / "cache" / "daily"


def build_cache_path(cache_dir: Path, symbol: str, start_date: str, end_date: str, adjust: str) -> Path:
    return cache_dir / f"{symbol}_{start_date}_{end_date}_{adjust}.csv"


def cache_status(cache_dir: str | Path | None = None) -> dict[str, Any]:
    daily_cache_dir = Path(cache_dir) if cache_dir else get_daily_cache_dir()
    daily_cache_dir.mkdir(parents=True, exist_ok=True)
    files = [path for path in daily_cache_dir.glob("*.csv") if path.is_file()]
    return {
        "cache_dir": str(daily_cache_dir),
        "file_count": len(files),
        "total_size_bytes": sum(path.stat().st_size for path in files),
    }


def find_local_fallback_path(symbol: str) -> Path | None:
    local_dir = os.getenv("AIQUANT_LOCAL_DATA_DIR")
    candidates = []
    if local_dir:
        candidates.append(Path(local_dir) / f"sample_daily_{symbol}.csv")
        candidates.append(Path(local_dir) / f"{symbol}.csv")
    project_root = Path(__file__).resolve().parents[1]
    candidates.append(project_root / "tests" / "fixtures" / f"sample_daily_{symbol}.csv")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _read_cache(cache_path: Path, symbol: str, adjust: str) -> pd.DataFrame:
    raw = pd.read_csv(cache_path)
    return standardize_daily_bars(raw, symbol=symbol, adjust=adjust, source="cache")


def _source_from_adapter(adapter: BaseDataAdapter) -> str:
    name = adapter.__class__.__name__.lower()
    if "akshare" in name:
        return "akshare"
    if "localcsv" in name:
        return "local_csv"
    return name

