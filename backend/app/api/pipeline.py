from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.schemas.pipeline import PipelineResult, PipelineRunRequest, PipelineSummary
from backend.app.services import pipeline_service
from database.session import get_db


router = APIRouter(prefix="/experiments", tags=["pipeline"])


@router.post("/{experiment_id}/run-pipeline", response_model=PipelineResult)
def run_experiment_pipeline(
    experiment_id: str,
    payload: PipelineRunRequest,
    db: Session = Depends(get_db),
):
    try:
        return pipeline_service.run_pipeline(
            db=db,
            experiment_id=experiment_id,
            strategy_version_id=payload.strategy_version_id,
            symbols=payload.symbols,
            start_date=payload.start_date,
            end_date=payload.end_date,
            initial_cash=payload.initial_cash,
            force_refresh=payload.force_refresh,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "EXPERIMENT_NOT_FOUND", "message": str(exc)},
        ) from exc


@router.get("/{experiment_id}/pipeline-summary", response_model=PipelineSummary)
def get_experiment_pipeline_summary(experiment_id: str, db: Session = Depends(get_db)):
    summary = pipeline_service.get_pipeline_summary(db, experiment_id)
    if summary is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "EXPERIMENT_NOT_FOUND", "message": "Experiment not found"},
        )
    return summary

