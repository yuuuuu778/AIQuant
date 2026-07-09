from pathlib import Path

import pandas as pd
import pytest

from data.adapters.local_csv_adapter import LocalCSVAdapter
from data.data_quality import check_daily_bars_quality
from data.data_schema import STANDARD_COLUMNS, normalize_symbol, standardize_daily_bars
from data.data_service import build_cache_path, get_daily_bars


FIXTURE = Path(__file__).parent / "fixtures" / "sample_daily_000001.csv"


def test_normalize_symbol_supports_common_formats():
    assert normalize_symbol("000001") == "000001"
    assert normalize_symbol("000001.SZ") == "000001"
    assert normalize_symbol("SZ000001") == "000001"
    assert normalize_symbol("sz000001") == "000001"
    assert normalize_symbol("600519.SH") == "600519"
    assert normalize_symbol("SH600519") == "600519"
    assert normalize_symbol("sh600519") == "600519"


def test_normalize_symbol_rejects_invalid_code():
    with pytest.raises(ValueError, match="Invalid A-share symbol"):
        normalize_symbol("ABC001")


def test_local_csv_adapter_reads_fixture():
    adapter = LocalCSVAdapter(FIXTURE)

    df = adapter.fetch_daily_bars("000001.SZ", "2023-01-01", "2023-01-31")

    assert len(df) == 5
    assert list(df.columns) == STANDARD_COLUMNS
    assert df["symbol"].unique().tolist() == ["000001"]
    assert df["source"].unique().tolist() == ["local_csv"]


def test_standardized_daily_bars_has_required_columns():
    raw = pd.DataFrame(
        [
            {
                "日期": "2023-01-03",
                "开盘": 10,
                "最高": 11,
                "最低": 9,
                "收盘": 10.5,
                "成交量": 1000,
                "成交额": 10500,
            }
        ]
    )

    df = standardize_daily_bars(raw, symbol="SZ000001", adjust="qfq", source="unit")

    assert list(df.columns) == STANDARD_COLUMNS
    assert df.iloc[0]["symbol"] == "000001"
    assert df.iloc[0]["open"] == 10.0
    assert df.iloc[0]["adjust"] == "qfq"
    assert df.iloc[0]["source"] == "unit"


def test_data_quality_accepts_normal_data():
    adapter = LocalCSVAdapter(FIXTURE)
    df = adapter.fetch_daily_bars("000001", "2023-01-01", "2023-01-31")

    result = check_daily_bars_quality(df)

    assert result.valid is True
    assert result.errors == []
    assert result.row_count == 5
    assert result.start_date == "2023-01-03"
    assert result.end_date == "2023-01-09"


def test_data_quality_rejects_empty_data():
    df = pd.DataFrame(columns=STANDARD_COLUMNS)

    result = check_daily_bars_quality(df)

    assert result.valid is False
    assert "empty" in result.errors[0]


def test_data_quality_rejects_high_less_than_low():
    adapter = LocalCSVAdapter(FIXTURE)
    df = adapter.fetch_daily_bars("000001", "2023-01-01", "2023-01-31")
    df.loc[0, "high"] = 8

    result = check_daily_bars_quality(df)

    assert result.valid is False
    assert any("high" in item and "low" in item for item in result.errors)


def test_get_daily_bars_hits_existing_cache(tmp_path):
    cache_dir = tmp_path / "daily"
    cache_dir.mkdir()
    cache_path = build_cache_path(cache_dir, "000001", "2023-01-01", "2023-01-31", "qfq")
    cache_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")

    result = get_daily_bars(
        symbol="000001.SZ",
        start_date="2023-01-01",
        end_date="2023-01-31",
        cache_dir=cache_dir,
    )

    assert result.cache_hit is True
    assert result.source == "cache"
    assert result.quality.valid is True
    assert len(result.data) == 5

