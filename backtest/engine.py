from collections.abc import Callable
from uuid import uuid4

import pandas as pd
import yaml

from backtest.metrics import calculate_metrics
from backtest.portfolio import Position
from backtest.result_schema import BacktestRunResult, EquityPoint, TradeRecord
from backtest.signal_compiler import SignalCompileError, compile_conditions
from core.dsl.dsl_schema import RiskRule, StrategyDSL
from data.data_schema import normalize_date_string, normalize_symbol
from data.data_service import DailyBarsResult, get_daily_bars


class BacktestError(RuntimeError):
    pass


DataLoader = Callable[[str, str, str, str, bool], DailyBarsResult]


def run_pandas_event_backtest(
    dsl_yaml: str,
    symbols: list[str],
    start_date: str,
    end_date: str,
    initial_cash: float = 1_000_000,
    force_refresh: bool = False,
    data_loader: DataLoader | None = None,
) -> BacktestRunResult:
    if initial_cash <= 0:
        raise BacktestError("initial_cash must be greater than 0")
    if not symbols:
        raise BacktestError("symbols must not be empty")

    dsl = StrategyDSL.model_validate(yaml.safe_load(dsl_yaml))
    normalized_symbols = [normalize_symbol(symbol) for symbol in symbols]
    normalized_start = normalize_date_string(start_date)
    normalized_end = normalize_date_string(end_date)
    loader = data_loader or _default_data_loader

    data_by_symbol: dict[str, pd.DataFrame] = {}
    data_sources: dict[str, str] = {}
    warnings: list[str] = []
    for symbol in normalized_symbols:
        result = loader(symbol, normalized_start, normalized_end, "qfq", force_refresh)
        if not result.quality.valid:
            raise BacktestError(f"data quality failed for {symbol}: {'; '.join(result.quality.errors)}")
        df = result.data.sort_values("date").reset_index(drop=True).copy()
        if df.empty:
            raise BacktestError(f"daily data is empty for {symbol}")
        data_by_symbol[symbol] = _attach_signals(df, dsl)
        data_sources[symbol] = result.source

    if dsl.execution.allow_buy_limit_up:
        warnings.append("allow_buy_limit_up is true; limit-up fill simulation is not implemented in v0.1")
    if dsl.execution.allow_sell_limit_down:
        warnings.append("allow_sell_limit_down is true; limit-down fill simulation is not implemented in v0.1")

    commission_rate = dsl.execution.commission
    slippage = dsl.execution.slippage
    delay = dsl.execution.delay
    position_size = dsl.position.size
    max_positions = dsl.position.max_positions
    stop_loss = _risk_value(dsl.risk.stop_loss)
    take_profit = _risk_value(dsl.risk.take_profit)

    cash = float(initial_cash)
    positions: dict[str, Position] = {}
    trades: list[TradeRecord] = []
    equity_curve: list[EquityPoint] = []
    all_dates = sorted(set().union(*(set(df["date"].tolist()) for df in data_by_symbol.values())))
    peak_equity = float(initial_cash)
    previous_equity = float(initial_cash)

    for current_date in all_dates:
        rows = _rows_for_date(data_by_symbol, current_date)

        for symbol in sorted(list(positions.keys())):
            row = rows.get(symbol)
            if row is None:
                continue
            position = positions[symbol]
            if position.entry_date == current_date:
                continue
            exit_price, exit_reason = _risk_exit_price(row, position.entry_price, stop_loss, take_profit, slippage)
            if exit_price is not None:
                cash += _close_position(
                    symbol=symbol,
                    position=position,
                    exit_date=current_date,
                    exit_price=exit_price,
                    exit_reason=exit_reason,
                    commission_rate=commission_rate,
                    trades=trades,
                )
                del positions[symbol]

        for symbol in sorted(list(positions.keys())):
            row = rows.get(symbol)
            if row is None:
                continue
            position = positions[symbol]
            if position.entry_date == current_date:
                continue
            if bool(row.get("exit_exec", False)):
                exit_price = float(row["open"]) * (1 - slippage)
                cash += _close_position(
                    symbol=symbol,
                    position=position,
                    exit_date=current_date,
                    exit_price=exit_price,
                    exit_reason="signal_exit",
                    commission_rate=commission_rate,
                    trades=trades,
                )
                del positions[symbol]

        for symbol in sorted(normalized_symbols):
            if len(positions) >= max_positions:
                break
            if symbol in positions:
                continue
            row = rows.get(symbol)
            if row is None or not bool(row.get("entry_exec", False)):
                continue
            equity_for_sizing = cash + _market_value(positions, rows)
            target_value = equity_for_sizing * position_size
            buy_price = float(row["open"]) * (1 + slippage)
            shares = int(min(target_value, cash) // buy_price)
            if shares <= 0:
                continue
            gross_cost = shares * buy_price
            commission = gross_cost * commission_rate
            if gross_cost + commission > cash:
                shares = int(cash // (buy_price * (1 + commission_rate)))
                gross_cost = shares * buy_price
                commission = gross_cost * commission_rate
            if shares <= 0:
                continue
            cash -= gross_cost + commission
            positions[symbol] = Position(
                symbol=symbol,
                entry_date=current_date,
                entry_price=buy_price,
                shares=shares,
                entry_reason="entry_signal",
                entry_commission=commission,
                entry_slippage_cost=shares * float(row["open"]) * slippage,
            )

        is_last_date = current_date == all_dates[-1]
        if is_last_date:
            for symbol in sorted(list(positions.keys())):
                row = rows.get(symbol)
                if row is None:
                    continue
                position = positions[symbol]
                exit_price = float(row["close"]) * (1 - slippage)
                cash += _close_position(
                    symbol=symbol,
                    position=position,
                    exit_date=current_date,
                    exit_price=exit_price,
                    exit_reason="end_of_backtest",
                    commission_rate=commission_rate,
                    trades=trades,
                )
                del positions[symbol]

        market_value = _market_value(positions, rows)
        total_equity = cash + market_value
        peak_equity = max(peak_equity, total_equity)
        daily_return = total_equity / previous_equity - 1 if previous_equity else 0.0
        drawdown = total_equity / peak_equity - 1 if peak_equity else 0.0
        equity_curve.append(
            EquityPoint(
                date=current_date,
                cash=round(cash, 6),
                market_value=round(market_value, 6),
                total_equity=round(total_equity, 6),
                daily_return=round(daily_return, 10),
                drawdown=round(drawdown, 10),
                positions_count=len(positions),
            )
        )
        previous_equity = total_equity

    benchmark_df = data_by_symbol[normalized_symbols[0]] if normalized_symbols else None
    metrics = calculate_metrics(equity_curve, trades, initial_cash=initial_cash, benchmark_df=benchmark_df)
    return BacktestRunResult(metrics=metrics, trades=trades, equity_curve=equity_curve, warnings=warnings, data_sources=data_sources)


def _default_data_loader(symbol: str, start_date: str, end_date: str, adjust: str, force_refresh: bool) -> DailyBarsResult:
    return get_daily_bars(symbol=symbol, start_date=start_date, end_date=end_date, adjust=adjust, force_refresh=force_refresh)


def _attach_signals(df: pd.DataFrame, dsl: StrategyDSL) -> pd.DataFrame:
    working = df.copy()
    entry_expressions = [condition.expression for condition in dsl.signal.entry]
    exit_expressions = [condition.expression for condition in dsl.signal.exit if condition.expression != "risk_exit_triggered"]
    try:
        working["entry_signal"] = compile_conditions(working, entry_expressions, logic="AND")
        working["exit_signal"] = compile_conditions(working, exit_expressions, logic="OR") if exit_expressions else False
    except SignalCompileError as exc:
        raise BacktestError(str(exc)) from exc
    delay = max(int(dsl.execution.delay), 0)
    working["entry_exec"] = working["entry_signal"].shift(delay, fill_value=False).astype(bool)
    working["exit_exec"] = working["exit_signal"].shift(delay, fill_value=False).astype(bool)
    return working


def _rows_for_date(data_by_symbol: dict[str, pd.DataFrame], current_date: str) -> dict[str, dict]:
    rows = {}
    for symbol, df in data_by_symbol.items():
        matched = df[df["date"] == current_date]
        if not matched.empty:
            rows[symbol] = matched.iloc[0].to_dict()
    return rows


def _market_value(positions: dict[str, Position], rows: dict[str, dict]) -> float:
    value = 0.0
    for symbol, position in positions.items():
        row = rows.get(symbol)
        price = float(row["close"]) if row is not None else position.entry_price
        value += position.shares * price
    return value


def _risk_exit_price(row: dict, entry_price: float, stop_loss: float, take_profit: float, slippage: float) -> tuple[float | None, str]:
    stop_price = entry_price * (1 - stop_loss)
    take_price = entry_price * (1 + take_profit)
    if float(row["low"]) <= stop_price:
        return stop_price * (1 - slippage), "stop_loss"
    if float(row["high"]) >= take_price:
        return take_price * (1 - slippage), "take_profit"
    return None, ""


def _close_position(
    symbol: str,
    position: Position,
    exit_date: str,
    exit_price: float,
    exit_reason: str,
    commission_rate: float,
    trades: list[TradeRecord],
) -> float:
    gross_proceeds = position.shares * exit_price
    exit_commission = gross_proceeds * commission_rate
    net_proceeds = gross_proceeds - exit_commission
    entry_cost = position.shares * position.entry_price
    pnl = net_proceeds - entry_cost - position.entry_commission
    return_pct = pnl / (entry_cost + position.entry_commission) if entry_cost else 0.0
    slippage_cost = position.entry_slippage_cost
    holding_days = max((pd.to_datetime(exit_date) - pd.to_datetime(position.entry_date)).days, 0)
    trades.append(
        TradeRecord(
            trade_id=str(uuid4()),
            symbol=symbol,
            entry_date=position.entry_date,
            entry_price=round(position.entry_price, 6),
            exit_date=exit_date,
            exit_price=round(exit_price, 6),
            shares=position.shares,
            entry_reason=position.entry_reason,
            exit_reason=exit_reason,
            pnl=round(pnl, 6),
            return_pct=round(return_pct, 10),
            holding_days=holding_days,
            commission=round(position.entry_commission + exit_commission, 6),
            slippage_cost=round(slippage_cost, 6),
        )
    )
    return net_proceeds


def _risk_value(value: float | RiskRule) -> float:
    if isinstance(value, RiskRule):
        return value.value
    return float(value)
