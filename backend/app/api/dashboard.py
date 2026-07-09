from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.schemas.dashboard import DashboardSummary
from database.models import Experiment, KnowledgeNode, PipelineRun, ResearchProject, StrategyDNA, StrategyScore
from database.session import get_db


router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def get_dashboard_summary(db: Session = Depends(get_db)):
    project_count = db.scalar(select(func.count()).select_from(ResearchProject)) or 0
    experiment_count = db.scalar(select(func.count()).select_from(Experiment)) or 0
    status_rows = db.execute(select(Experiment.status, func.count()).group_by(Experiment.status)).all()
    status_counts = {status: count for status, count in status_rows}
    for status in ("draft", "ready", "running", "backtested", "analyzed", "failed", "archived"):
        status_counts.setdefault(status, 0)

    latest_experiments = db.scalars(
        select(Experiment).order_by(Experiment.updated_at.desc()).limit(8)
    ).all()
    latest_pipeline_runs = db.scalars(
        select(PipelineRun).order_by(PipelineRun.created_at.desc()).limit(8)
    ).all()
    best_scores = db.scalars(
        select(StrategyScore).order_by(StrategyScore.total_score.desc(), StrategyScore.created_at.desc()).limit(8)
    ).all()
    knowledge_count = db.scalar(select(func.count()).select_from(KnowledgeNode)) or 0
    dna_count = db.scalar(select(func.count()).select_from(StrategyDNA)) or 0

    return {
        "project_count": project_count,
        "experiment_count": experiment_count,
        "status_counts": status_counts,
        "latest_experiments": [
            {
                "id": experiment.id,
                "project_id": experiment.project_id,
                "name": experiment.name,
                "status": experiment.status,
                "created_at": experiment.created_at,
                "updated_at": experiment.updated_at,
            }
            for experiment in latest_experiments
        ],
        "latest_pipeline_runs": [
            {
                "id": run.id,
                "experiment_id": run.experiment_id,
                "status": run.status,
                "strategy_version_id": run.strategy_version_id,
                "backtest_result_id": run.backtest_result_id,
                "score_id": run.score_id,
                "analysis_report_id": run.analysis_report_id,
                "started_at": run.started_at,
                "finished_at": run.finished_at,
                "created_at": run.created_at,
            }
            for run in latest_pipeline_runs
        ],
        "best_scores": [
            {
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
                "created_at": score.created_at,
            }
            for score in best_scores
        ],
        "knowledge_count": knowledge_count,
        "dna_count": dna_count,
    }

