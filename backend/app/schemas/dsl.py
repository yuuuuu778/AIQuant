from typing import Any

from pydantic import BaseModel


class DSLValidateRequest(BaseModel):
    dsl_yaml: str


class DSLValidateResponse(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]
    normalized_dsl: dict[str, Any]


class DSLDraftRequest(BaseModel):
    natural_language_text: str


class DSLDraftResponse(BaseModel):
    draft_dsl_yaml: str
    missing_fields: list[str]
    warnings: list[str]


class ExperimentDraftDSLRequest(BaseModel):
    natural_language_text: str | None = None


class ExperimentDraftDSLResponse(BaseModel):
    strategy_version_id: str
    draft_dsl_yaml: str
    validation_result: DSLValidateResponse
    missing_fields: list[str]
    warnings: list[str]

