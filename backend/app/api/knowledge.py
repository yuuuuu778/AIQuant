from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.schemas.knowledge import (
    ExperimentKnowledgeResponse,
    KnowledgeExtractRequest,
    KnowledgeExtractResponse,
    KnowledgeNodeRead,
    StrategyDNARead,
)
from database.session import get_db
from knowledge import knowledge_engine


router = APIRouter(tags=["knowledge"])


@router.post("/knowledge/extract", response_model=KnowledgeExtractResponse, status_code=201)
def extract_knowledge(payload: KnowledgeExtractRequest, db: Session = Depends(get_db)):
    try:
        return knowledge_engine.generate_knowledge_for_experiment(db, payload.experiment_id).to_dict()
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "EXPERIMENT_NOT_FOUND", "message": str(exc)},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "KNOWLEDGE_EXTRACTION_FAILED", "message": str(exc)},
        ) from exc


@router.get("/knowledge/nodes", response_model=list[KnowledgeNodeRead])
def list_knowledge_nodes(
    type: str | None = Query(default=None),
    experiment_id: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    min_confidence: float | None = Query(default=None, ge=0, le=1),
    db: Session = Depends(get_db),
):
    return knowledge_engine.list_knowledge_nodes(
        db,
        type=type,
        experiment_id=experiment_id,
        tag=tag,
        min_confidence=min_confidence,
    )


@router.get("/knowledge/dna", response_model=list[StrategyDNARead])
def list_strategy_dna(
    experiment_id: str | None = Query(default=None),
    factor: str | None = Query(default=None),
    factor_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return knowledge_engine.list_strategy_dna(
        db,
        experiment_id=experiment_id,
        factor=factor,
        factor_type=factor_type,
    )


@router.get("/experiments/{experiment_id}/knowledge", response_model=ExperimentKnowledgeResponse)
def get_experiment_knowledge(experiment_id: str, db: Session = Depends(get_db)):
    result = knowledge_engine.get_experiment_knowledge(db, experiment_id)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "EXPERIMENT_NOT_FOUND", "message": "Experiment not found"},
        )
    return result

