from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ExperimentCreate(BaseModel):
    project_id: str
    name: str
    hypothesis: str | None = None
    source_type: str | None = "manual"
    raw_prompt: str | None = None
    raw_response: str | None = None


class ExperimentRead(BaseModel):
    id: str
    project_id: str
    name: str
    hypothesis: str | None
    source_type: str | None
    raw_prompt: str | None
    raw_response: str | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StrategyVersionCreate(BaseModel):
    dsl_yaml: str


class StrategyVersionRead(BaseModel):
    id: str
    experiment_id: str
    version: int
    dsl_yaml: str
    dsl_hash: str
    validation_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ExperimentLogRead(BaseModel):
    id: str
    experiment_id: str
    step: str
    message: str
    level: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

