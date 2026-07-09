from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class TradeRecord:
    trade_id: str
    symbol: str
    entry_date: str
    entry_price: float
    exit_date: str
    exit_price: float
    shares: int
    entry_reason: str
    exit_reason: str
    pnl: float
    return_pct: float
    holding_days: int
    commission: float
    slippage_cost: float

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class EquityPoint:
    date: str
    cash: float
    market_value: float
    total_equity: float
    daily_return: float
    drawdown: float
    positions_count: int

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class BacktestRunResult:
    metrics: dict[str, Any]
    trades: list[TradeRecord]
    equity_curve: list[EquityPoint]
    warnings: list[str] = field(default_factory=list)
    data_sources: dict[str, str] = field(default_factory=dict)

    def trades_as_dicts(self) -> list[dict[str, Any]]:
        return [trade.to_dict() for trade in self.trades]

    def equity_curve_as_dicts(self) -> list[dict[str, Any]]:
        return [point.to_dict() for point in self.equity_curve]


def safe_float(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)

