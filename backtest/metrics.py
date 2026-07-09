from typing import Any

import pandas as pd

from backtest.result_schema import EquityPoint, TradeRecord


def calculate_metrics(
    equity_curve: list[EquityPoint],
    trades: list[TradeRecord],
    initial_cash: float,
    benchmark_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    if not equity_curve:
        return {
            "total_return": 0.0,
            "annual_return": 0.0,
            "max_drawdown": 0.0,
            "win_rate": 0.0,
            "trade_count": 0,
            "profit_factor": None,
            "avg_win": 0.0,
            "avg_loss": 0.0,
            "final_equity": initial_cash,
            "benchmark_return": 0.0,
            "start_date": "",
            "end_date": "",
            "sharpe_ratio": None,
            "volatility": None,
        }

    final_equity = float(equity_curve[-1].total_equity)
    total_return = final_equity / initial_cash - 1
    start_date = equity_curve[0].date
    end_date = equity_curve[-1].date
    periods = max(len(equity_curve), 1)
    annual_return = (final_equity / initial_cash) ** (252 / periods) - 1 if final_equity > 0 else -1.0
    max_drawdown = min(point.drawdown for point in equity_curve)

    closed_trades = trades
    trade_count = len(closed_trades)
    wins = [trade.pnl for trade in closed_trades if trade.pnl > 0]
    losses = [trade.pnl for trade in closed_trades if trade.pnl < 0]
    win_rate = len(wins) / trade_count if trade_count else 0.0
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else None
    avg_win = gross_profit / len(wins) if wins else 0.0
    avg_loss = sum(losses) / len(losses) if losses else 0.0

    daily_returns = pd.Series([point.daily_return for point in equity_curve], dtype="float64").fillna(0)
    volatility = daily_returns.std(ddof=0) * (252**0.5) if len(daily_returns) > 1 else 0.0
    sharpe_ratio = (daily_returns.mean() / daily_returns.std(ddof=0) * (252**0.5)) if daily_returns.std(ddof=0) else None

    benchmark_return = 0.0
    if benchmark_df is not None and not benchmark_df.empty:
        close = pd.to_numeric(benchmark_df["close"], errors="coerce").dropna()
        if len(close) >= 2 and close.iloc[0] != 0:
            benchmark_return = float(close.iloc[-1] / close.iloc[0] - 1)

    return {
        "total_return": float(total_return),
        "annual_return": float(annual_return),
        "max_drawdown": float(max_drawdown),
        "win_rate": float(win_rate),
        "trade_count": trade_count,
        "profit_factor": float(profit_factor) if profit_factor is not None else None,
        "avg_win": float(avg_win),
        "avg_loss": float(avg_loss),
        "final_equity": float(final_equity),
        "benchmark_return": float(benchmark_return),
        "start_date": start_date,
        "end_date": end_date,
        "sharpe_ratio": float(sharpe_ratio) if sharpe_ratio is not None else None,
        "volatility": float(volatility),
    }

