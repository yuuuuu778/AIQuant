from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ResearchProjectCreate(BaseModel):
    name: str
    description: str | None = None
    domain: str | None = None


class ResearchProjectRead(BaseModel):
    id: str
    name: str
    description: str | None
    domain: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

