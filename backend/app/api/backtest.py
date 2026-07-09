from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backtest.engine import BacktestError
from backend.app.schemas.backtest import (
    BacktestResultDetail,
    BacktestResultSummary,
    BacktestRunRequest,
    BacktestRunResponse,
)
from backend.app.services import backtest_service
from database.session import get_db


router = APIRouter(tags=["backtest"])


@router.post("/backtest/run", response_model=BacktestRunResponse, status_code=201)
def run_backtest(payload: BacktestRunRequest, db: Session = Depends(get_db)):
    try:
        result, warnings = backtest_service.run_backtest_for_request(db, payload)
        metrics = result.metrics_json
        import json

        parsed_metrics = json.loads(metrics)
        return {
            "backtest_result_id": result.id,
            "metrics": parsed_metrics,
            "trade_count": result.trade_count,
            "equity_curve_points": len(json.loads(result.result_json).get("equity_curve", [])),
            "warnings": warnings,
        }
    except LookupError as exc:
        raise HTTPException(status_code=404, detail={"code": "BACKTEST_NOT_FOUND_INPUT", "message": str(exc)}) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_BACKTEST_DSL", "message": "DSL validation failed", "details": str(exc).split("; ")},
        ) from exc
    except BacktestError as exc:
        raise HTTPException(status_code=400, detail={"code": "BACKTEST_FAILED", "message": str(exc)}) from exc


@router.get("/backtest/results/{backtest_result_id}", response_model=BacktestResultDetail)
def get_backtest_result(backtest_result_id: str, db: Session = Depends(get_db)):
    detail = backtest_service.get_backtest_result_detail(db, backtest_result_id)
    if detail is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "BACKTEST_RESULT_NOT_FOUND", "message": "Backtest result not found"},
        )
    return detail


@router.get("/experiments/{experiment_id}/backtests", response_model=list[BacktestResultSummary])
def list_experiment_backtests(experiment_id: str, db: Session = Depends(get_db)):
    return backtest_service.list_experiment_backtests(db, experiment_id)

