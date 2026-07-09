from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class BacktestRunRequest(BaseModel):
    experiment_id: str
    strategy_version_id: str
    symbols: list[str]
    start_date: str
    end_date: str
    initial_cash: float = Field(default=1_000_000, gt=0)
    force_refresh: bool = False


class BacktestRunResponse(BaseModel):
    backtest_result_id: str
    metrics: dict[str, Any]
    trade_count: int
    equity_curve_points: int
    warnings: list[str]


class BacktestResultSummary(BaseModel):
    id: str
    experiment_id: str
    strategy_version_id: str
    start_date: str
    end_date: str
    symbols: list[str]
    initial_cash: float
    final_equity: float
    total_return: float
    annual_return: float
    max_drawdown: float
    win_rate: float
    trade_count: int
    benchmark_return: float
    created_at: datetime


class BacktestResultDetail(BaseModel):
    id: str
    experiment_id: str
    strategy_version_id: str
    metrics: dict[str, Any]
    trades: list[dict[str, Any]]
    equity_curve: list[dict[str, Any]]
    warnings: list[str]

