from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.schemas.analysis import (
    AnalysisReportRead,
    AnalysisRunRequest,
    AnalysisRunResponse,
    StrategyScoreRead,
)
from backend.app.services import analysis_service
from database.session import get_db


router = APIRouter(tags=["analysis"])


@router.post("/analysis/run", response_model=AnalysisRunResponse, status_code=201)
def run_analysis(payload: AnalysisRunRequest, db: Session = Depends(get_db)):
    try:
        score, report = analysis_service.run_analysis_for_backtest(db, payload.backtest_result_id)
        return {
            "score_id": score.id,
            "analysis_report_id": report.id,
            "score": analysis_service._score_to_dict(score)["score_detail"],
            "report": analysis_service._report_to_dict(report)["report"],
        }
    except LookupError as exc:
        raise HTTPException(status_code=404, detail={"code": "ANALYSIS_INPUT_NOT_FOUND", "message": str(exc)}) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "ANALYSIS_FAILED", "message": str(exc)}) from exc


@router.get("/analysis/reports/{analysis_report_id}", response_model=AnalysisReportRead)
def get_analysis_report(analysis_report_id: str, db: Session = Depends(get_db)):
    report = analysis_service.get_analysis_report(db, analysis_report_id)
    if report is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "ANALYSIS_REPORT_NOT_FOUND", "message": "Analysis report not found"},
        )
    return report


@router.get("/experiments/{experiment_id}/analysis", response_model=list[AnalysisReportRead])
def list_experiment_analysis(experiment_id: str, db: Session = Depends(get_db)):
    return analysis_service.list_experiment_analysis_reports(db, experiment_id)


@router.get("/experiments/{experiment_id}/scores", response_model=list[StrategyScoreRead])
def list_experiment_scores(experiment_id: str, db: Session = Depends(get_db)):
    return analysis_service.list_experiment_scores(db, experiment_id)

