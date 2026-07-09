import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from backtest.engine import BacktestError, run_pandas_event_backtest
from core.dsl.dsl_validator import validate_dsl
from database.models import BacktestResult, BacktestTrade, Experiment, StrategyVersion
from backend.app.schemas.backtest import BacktestRunRequest
from backend.app.services.experiment_service import add_experiment_log


def run_backtest_for_request(db: Session, payload: BacktestRunRequest) -> tuple[BacktestResult, list[str]]:
    experiment = db.get(Experiment, payload.experiment_id)
    if experiment is None:
        raise LookupError("Experiment not found")

    strategy_version = db.get(StrategyVersion, payload.strategy_version_id)
    if strategy_version is None or strategy_version.experiment_id != payload.experiment_id:
        raise LookupError("Strategy version not found for experiment")

    validation = validate_dsl(strategy_version.dsl_yaml)
    if not validation.valid:
        add_experiment_log(
            db,
            experiment_id=payload.experiment_id,
            step="backtest.validate",
            message="Backtest rejected because DSL validation failed: " + "; ".join(validation.errors),
            level="error",
            commit=True,
        )
        raise ValueError("; ".join(validation.errors))

    experiment.status = "running"
    add_experiment_log(
        db,
        experiment_id=payload.experiment_id,
        step="backtest.start",
        message=f"Backtest started for symbols: {', '.join(payload.symbols)}",
        level="info",
        commit=False,
    )
    db.commit()

    try:
        run_result = run_pandas_event_backtest(
            dsl_yaml=strategy_version.dsl_yaml,
            symbols=payload.symbols,
            start_date=payload.start_date,
            end_date=payload.end_date,
            initial_cash=payload.initial_cash,
            force_refresh=payload.force_refresh,
        )
    except Exception as exc:
        experiment.status = "failed"
        add_experiment_log(
            db,
            experiment_id=payload.experiment_id,
            step="backtest.failed",
            message=str(exc),
            level="error",
            commit=False,
        )
        db.commit()
        if isinstance(exc, BacktestError):
            raise
        raise BacktestError(str(exc)) from exc

    metrics = run_result.metrics
    warnings = [*validation.warnings, *run_result.warnings]
    result = BacktestResult(
        experiment_id=payload.experiment_id,
        strategy_version_id=payload.strategy_version_id,
        start_date=metrics["start_date"] or payload.start_date,
        end_date=metrics["end_date"] or payload.end_date,
        symbols=json.dumps(payload.symbols, ensure_ascii=False),
        initial_cash=payload.initial_cash,
        final_equity=metrics["final_equity"],
        total_return=metrics["total_return"],
        annual_return=metrics["annual_return"],
        max_drawdown=metrics["max_drawdown"],
        win_rate=metrics["win_rate"],
        trade_count=metrics["trade_count"],
        profit_factor=metrics.get("profit_factor"),
        benchmark_return=metrics["benchmark_return"],
        metrics_json=json.dumps(metrics, ensure_ascii=False),
        result_json=json.dumps({"equity_curve": run_result.equity_curve_as_dicts()}, ensure_ascii=False),
        warnings_json=json.dumps(warnings, ensure_ascii=False),
    )
    db.add(result)
    db.flush()

    for trade in run_result.trades:
        trade_data = trade.to_dict()
        db.add(
            BacktestTrade(
                backtest_result_id=result.id,
                symbol=trade_data["symbol"],
                entry_date=trade_data["entry_date"],
                entry_price=trade_data["entry_price"],
                exit_date=trade_data["exit_date"],
                exit_price=trade_data["exit_price"],
                shares=trade_data["shares"],
                entry_reason=trade_data["entry_reason"],
                exit_reason=trade_data["exit_reason"],
                pnl=trade_data["pnl"],
                return_pct=trade_data["return_pct"],
                holding_days=trade_data["holding_days"],
                commission=trade_data["commission"],
                slippage_cost=trade_data["slippage_cost"],
            )
        )

    experiment.status = "backtested"
    add_experiment_log(
        db,
        experiment_id=payload.experiment_id,
        step="backtest.success",
        message=f"Backtest completed. total_return={metrics['total_return']:.6f}, trade_count={metrics['trade_count']}",
        level="info",
        commit=False,
    )
    db.commit()
    db.refresh(result)
    return result, warnings


def get_backtest_result_detail(db: Session, result_id: str) -> dict | None:
    result = db.get(BacktestResult, result_id)
    if result is None:
        return None
    metrics = json.loads(result.metrics_json)
    payload = json.loads(result.result_json)
    warnings = json.loads(result.warnings_json)
    trades = [
        {
            "trade_id": trade.id,
            "symbol": trade.symbol,
            "entry_date": trade.entry_date,
            "entry_price": trade.entry_price,
            "exit_date": trade.exit_date,
            "exit_price": trade.exit_price,
            "shares": trade.shares,
            "entry_reason": trade.entry_reason,
            "exit_reason": trade.exit_reason,
            "pnl": trade.pnl,
            "return_pct": trade.return_pct,
            "holding_days": trade.holding_days,
            "commission": trade.commission,
            "slippage_cost": trade.slippage_cost,
        }
        for trade in result.trades
    ]
    return {
        "id": result.id,
        "experiment_id": result.experiment_id,
        "strategy_version_id": result.strategy_version_id,
        "metrics": metrics,
        "trades": trades,
        "equity_curve": payload.get("equity_curve", []),
        "warnings": warnings,
    }


def list_experiment_backtests(db: Session, experiment_id: str) -> list[dict]:
    rows = db.scalars(
        select(BacktestResult)
        .where(BacktestResult.experiment_id == experiment_id)
        .order_by(BacktestResult.created_at.desc())
    ).all()
    return [
        {
            "id": row.id,
            "experiment_id": row.experiment_id,
            "strategy_version_id": row.strategy_version_id,
            "start_date": row.start_date,
            "end_date": row.end_date,
            "symbols": json.loads(row.symbols),
            "initial_cash": row.initial_cash,
            "final_equity": row.final_equity,
            "total_return": row.total_return,
            "annual_return": row.annual_return,
            "max_drawdown": row.max_drawdown,
            "win_rate": row.win_rate,
            "trade_count": row.trade_count,
            "benchmark_return": row.benchmark_return,
            "created_at": row.created_at,
        }
        for row in rows
    ]

