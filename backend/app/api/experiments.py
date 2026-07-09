from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.schemas.experiment import (
    ExperimentCreate,
    ExperimentLogRead,
    ExperimentRead,
    StrategyVersionCreate,
    StrategyVersionRead,
)
from backend.app.schemas.dsl import ExperimentDraftDSLRequest, ExperimentDraftDSLResponse
from backend.app.services import experiment_service
from database.session import get_db


router = APIRouter(prefix="/experiments", tags=["experiments"])


@router.post("", response_model=ExperimentRead, status_code=201)
def create_experiment(payload: ExperimentCreate, db: Session = Depends(get_db)):
    try:
        return experiment_service.create_experiment(db, payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "PROJECT_NOT_FOUND", "message": str(exc)},
        ) from exc


@router.get("", response_model=list[ExperimentRead])
def list_experiments(db: Session = Depends(get_db)):
    return experiment_service.list_experiments(db)


@router.get("/{experiment_id}", response_model=ExperimentRead)
def get_experiment(experiment_id: str, db: Session = Depends(get_db)):
    experiment = experiment_service.get_experiment(db, experiment_id)
    if experiment is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "EXPERIMENT_NOT_FOUND", "message": "Experiment not found"},
        )
    return experiment


@router.post("/{experiment_id}/dsl", response_model=StrategyVersionRead, status_code=201)
def submit_experiment_dsl(
    experiment_id: str,
    payload: StrategyVersionCreate,
    db: Session = Depends(get_db),
):
    try:
        return experiment_service.add_strategy_version(db, experiment_id, payload.dsl_yaml)
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "EXPERIMENT_NOT_FOUND", "message": str(exc)},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_DSL", "message": "DSL validation failed", "details": str(exc).split("; ")},
        ) from exc


@router.post("/{experiment_id}/draft-dsl", response_model=ExperimentDraftDSLResponse, status_code=201)
def draft_experiment_dsl(
    experiment_id: str,
    payload: ExperimentDraftDSLRequest,
    db: Session = Depends(get_db),
):
    try:
        return experiment_service.create_draft_strategy_version(
            db,
            experiment_id=experiment_id,
            natural_language_text=payload.natural_language_text,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "EXPERIMENT_NOT_FOUND", "message": str(exc)},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_DRAFT_INPUT", "message": str(exc)},
        ) from exc


@router.get("/{experiment_id}/dsl", response_model=StrategyVersionRead)
def get_experiment_dsl(experiment_id: str, db: Session = Depends(get_db)):
    if experiment_service.get_experiment(db, experiment_id) is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "EXPERIMENT_NOT_FOUND", "message": "Experiment not found"},
        )
    strategy_version = experiment_service.get_latest_strategy_version(db, experiment_id)
    if strategy_version is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "DSL_NOT_FOUND", "message": "No DSL has been saved for this experiment"},
        )
    return strategy_version


@router.get("/{experiment_id}/logs", response_model=list[ExperimentLogRead])
def get_experiment_logs(experiment_id: str, db: Session = Depends(get_db)):
    if experiment_service.get_experiment(db, experiment_id) is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "EXPERIMENT_NOT_FOUND", "message": "Experiment not found"},
        )
    return experiment_service.list_experiment_logs(db, experiment_id)
