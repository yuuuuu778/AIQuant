import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from analysis.analyst import generate_analysis_report
from analysis.scoring_engine import score_strategy
from database.models import (
    AnalysisReportModel,
    BacktestResult,
    Experiment,
    StrategyScore,
    StrategyVersion,
)
from backend.app.services.experiment_service import add_experiment_log


def run_analysis_for_backtest(db: Session, backtest_result_id: str) -> tuple[StrategyScore, AnalysisReportModel]:
    backtest_result = db.get(BacktestResult, backtest_result_id)
    if backtest_result is None:
        raise LookupError("Backtest result not found")
    experiment = db.get(Experiment, backtest_result.experiment_id)
    strategy_version = db.get(StrategyVersion, backtest_result.strategy_version_id)
    if experiment is None or strategy_version is None:
        raise LookupError("Backtest result references missing experiment or strategy version")

    experiment.status = "running"
    add_experiment_log(
        db,
        experiment_id=experiment.id,
        step="analysis_started",
        message=f"Analysis started for backtest_result_id={backtest_result_id}",
        level="info",
        commit=False,
    )
    db.commit()

    try:
        metrics = json.loads(backtest_result.metrics_json)
        result_payload = json.loads(backtest_result.result_json)
        warnings = json.loads(backtest_result.warnings_json)
        trades = _trade_dicts(backtest_result)
        equity_curve = result_payload.get("equity_curve", [])
        score = score_strategy(
            metrics=metrics,
            trades=trades,
            equity_curve=equity_curve,
            dsl_yaml=strategy_version.dsl_yaml,
            warnings=warnings,
        )
        report = generate_analysis_report(
            metrics=metrics,
            trades=trades,
            equity_curve=equity_curve,
            score=score,
            dsl_yaml=strategy_version.dsl_yaml,
            warnings=warnings,
        )
        score_dict = score.to_dict()
        sub_scores = score.sub_scores
        score_model = StrategyScore(
            experiment_id=experiment.id,
            strategy_version_id=strategy_version.id,
            backtest_result_id=backtest_result.id,
            total_score=score.total_score,
            return_score=sub_scores["return_score"],
            risk_score=sub_scores["risk_score"],
            stability_score=sub_scores["stability_score"],
            execution_score=sub_scores["execution_score"],
            complexity_score=sub_scores["complexity_score"],
            confidence_score=sub_scores["confidence_score"],
            score_detail_json=json.dumps(score_dict, ensure_ascii=False),
        )
        db.add(score_model)
        db.flush()

        report_dict = report.to_dict()
        report_model = AnalysisReportModel(
            experiment_id=experiment.id,
            strategy_version_id=strategy_version.id,
            backtest_result_id=backtest_result.id,
            score_id=score_model.id,
            summary=report.summary,
            strengths=json.dumps(report.strengths, ensure_ascii=False),
            weaknesses=json.dumps(report.weaknesses, ensure_ascii=False),
            risk_analysis=report.risk_analysis,
            improvement_suggestions=json.dumps(report.improvement_suggestions, ensure_ascii=False),
            conclusion=report.conclusion,
            recommendation=report.recommendation,
            report_json=json.dumps(report_dict, ensure_ascii=False),
        )
        db.add(report_model)
        experiment.status = "analyzed"
        add_experiment_log(
            db,
            experiment_id=experiment.id,
            step="analysis_completed",
            message=f"Analysis completed. total_score={score.total_score:.2f}, recommendation={report.recommendation}",
            level="info",
            commit=False,
        )
        db.commit()
        db.refresh(score_model)
        db.refresh(report_model)
        return score_model, report_model
    except Exception as exc:
        experiment.status = "failed"
        add_experiment_log(
            db,
            experiment_id=experiment.id,
            step="analysis_failed",
            message=str(exc),
            level="error",
            commit=False,
        )
        db.commit()
        raise


def get_analysis_report(db: Session, report_id: str) -> dict | None:
    report = db.get(AnalysisReportModel, report_id)
    if report is None:
        return None
    return _report_to_dict(report)


def list_experiment_analysis_reports(db: Session, experiment_id: str) -> list[dict]:
    rows = db.scalars(
        select(AnalysisReportModel)
        .where(AnalysisReportModel.experiment_id == experiment_id)
        .order_by(AnalysisReportModel.created_at.desc())
    ).all()
    return [_report_to_dict(row) for row in rows]


def list_experiment_scores(db: Session, experiment_id: str) -> list[dict]:
    rows = db.scalars(
        select(StrategyScore)
        .where(StrategyScore.experiment_id == experiment_id)
        .order_by(StrategyScore.created_at.desc())
    ).all()
    return [_score_to_dict(row) for row in rows]


def _trade_dicts(backtest_result: BacktestResult) -> list[dict]:
    return [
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
        for trade in backtest_result.trades
    ]


def _score_to_dict(score: StrategyScore) -> dict:
    return {
        "id": score.id,
        "experiment_id": score.experiment_id,
        "strategy_version_id": score.strategy_version_id,
        "backtest_result_id": score.backtest_result_id,
        "total_score": score.total_score,
        "return_score": score.return_score,
        "risk_score": score.risk_score,
        "stability_score": score.stability_score,
        "execution_score": score.execution_score,
        "complexity_score": score.complexity_score,
        "confidence_score": score.confidence_score,
        "score_detail": json.loads(score.score_detail_json),
        "created_at": score.created_at,
    }


def _report_to_dict(report: AnalysisReportModel) -> dict:
    return {
        "id": report.id,
        "experiment_id": report.experiment_id,
        "strategy_version_id": report.strategy_version_id,
        "backtest_result_id": report.backtest_result_id,
        "score_id": report.score_id,
        "summary": report.summary,
        "strengths": json.loads(report.strengths),
        "weaknesses": json.loads(report.weaknesses),
        "risk_analysis": report.risk_analysis,
        "improvement_suggestions": json.loads(report.improvement_suggestions),
        "conclusion": report.conclusion,
        "recommendation": report.recommendation,
        "report": json.loads(report.report_json),
        "created_at": report.created_at,
    }

