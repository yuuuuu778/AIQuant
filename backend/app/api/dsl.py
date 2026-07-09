from fastapi import APIRouter, HTTPException

from backend.app.schemas.dsl import (
    DSLDraftRequest,
    DSLDraftResponse,
    DSLValidateRequest,
    DSLValidateResponse,
)
from core.dsl.dsl_draft_generator import generate_dsl_draft
from core.dsl.dsl_validator import validate_dsl


router = APIRouter(prefix="/dsl", tags=["dsl"])


@router.post("/validate", response_model=DSLValidateResponse)
def validate_dsl_endpoint(payload: DSLValidateRequest):
    return validate_dsl(payload.dsl_yaml).to_dict()


@router.post("/draft", response_model=DSLDraftResponse)
def draft_dsl_endpoint(payload: DSLDraftRequest):
    try:
        return generate_dsl_draft(payload.natural_language_text).to_dict()
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_DRAFT_INPUT", "message": str(exc)},
        ) from exc

