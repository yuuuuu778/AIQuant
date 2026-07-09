from pathlib import Path

import pandas as pd
import pytest

from backtest.engine import BacktestError, run_pandas_event_backtest
from backtest.metrics import calculate_metrics
from backtest.result_schema import EquityPoint, TradeRecord
from data.data_quality import check_daily_bars_quality
from data.data_schema import standardize_daily_bars
from data.data_service import DailyBarsResult


ROOT_DIR = Path(__file__).resolve().parents[1]
EXAMPLE_DSL = ROOT_DIR / "core" / "dsl" / "examples" / "basic_ma_volume_strategy.yaml"
INVALID_DSL = ROOT_DIR / "core" / "dsl" / "examples" / "invalid_future_function_strategy.yaml"


def make_backtest_df(symbol: str = "000001") -> pd.DataFrame:
    dates = pd.bdate_range("2023-01-02", periods=45)
    closes = []
    for index in range(len(dates)):
        if index < 25:
            closes.append(100 - index * 0.5)
        else:
            closes.append(87.5 + (index - 24) * 2.0)
    rows = []
    for index, (date, close) in enumerate(zip(dates, closes)):
        volume = 5000 if index >= 25 else 1000
        rows.append(
            {
                "date": date.strftime("%Y-%m-%d"),
                "symbol": symbol,
                "open": close,
                "high": close * 1.05,
                "low": close * 0.97,
                "close": close,
                "volume": volume,
                "amount": volume * close,
            }
        )
    return standardize_daily_bars(pd.DataFrame(rows), symbol=symbol, adjust="qfq", source="unit")


def make_loader(df: pd.DataFrame):
    def loader(symbol: str, start_date: str, end_date: str, adjust: str, force_refresh: bool):
        data = df[(df["date"] >= start_date) & (df["date"] <= end_date)].copy()
        quality = check_daily_bars_quality(data)
        return DailyBarsResult(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            adjust=adjust,
            source="unit",
            cache_hit=True,
            cache_path=Path("unit.csv"),
            data=data,
            quality=quality,
        )

    return loader


def test_metrics_calculation():
    equity_curve = [
        EquityPoint("2023-01-01", 1000, 0, 1000, 0, 0, 0),
        EquityPoint("2023-01-02", 0, 1100, 1100, 0.1, 0, 1),
    ]
    trades = [
        TradeRecord("t1", "000001", "2023-01-01", 10, "2023-01-02", 11, 100, "entry", "exit", 100, 0.1, 1, 1, 0)
    ]

    metrics = calculate_metrics(equity_curve, trades, initial_cash=1000)

    assert metrics["total_return"] == pytest.approx(0.1)
    assert metrics["trade_count"] == 1
    assert metrics["win_rate"] == 1
    assert metrics["final_equity"] == 1100


def test_backtest_single_symbol_runs():
    df = make_backtest_df()

    result = run_pandas_event_backtest(
        dsl_yaml=EXAMPLE_DSL.read_text(encoding="utf-8"),
        symbols=["000001"],
        start_date="2023-01-02",
        end_date="2023-03-31",
        data_loader=make_loader(df),
    )

    assert result.metrics["final_equity"] > 0
    assert result.metrics["trade_count"] >= 1


def test_backtest_generates_trades():
    df = make_backtest_df()
    result = run_pandas_event_backtest(
        dsl_yaml=EXAMPLE_DSL.read_text(encoding="utf-8"),
        symbols=["000001"],
        start_date="2023-01-02",
        end_date="2023-03-31",
        data_loader=make_loader(df),
    )

    assert result.trades
    assert result.trades[0].symbol == "000001"
    assert result.trades[0].exit_reason in {"take_profit", "stop_loss", "signal_exit", "end_of_backtest"}


def test_backtest_generates_equity_curve():
    df = make_backtest_df()
    result = run_pandas_event_backtest(
        dsl_yaml=EXAMPLE_DSL.read_text(encoding="utf-8"),
        symbols=["000001"],
        start_date="2023-01-02",
        end_date="2023-03-31",
        data_loader=make_loader(df),
    )

    assert result.equity_curve
    assert result.equity_curve[0].date == "2023-01-02"
    assert result.equity_curve[-1].total_equity > 0


def test_backtest_rejects_invalid_dsl_expression():
    df = make_backtest_df()

    with pytest.raises(BacktestError):
        run_pandas_event_backtest(
            dsl_yaml=INVALID_DSL.read_text(encoding="utf-8"),
            symbols=["000001"],
            start_date="2023-01-02",
            end_date="2023-03-31",
            data_loader=make_loader(df),
        )

