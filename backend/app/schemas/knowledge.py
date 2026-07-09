from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class KnowledgeExtractRequest(BaseModel):
    experiment_id: str


class StrategyDNARead(BaseModel):
    id: str
    experiment_id: str
    strategy_version_id: str
    backtest_result_id: str
    score_id: str
    factor: str
    factor_type: str
    weight: float
    evidence: dict[str, Any]
    created_at: datetime


class KnowledgeNodeRead(BaseModel):
    id: str
    type: str
    title: str
    content: str
    confidence: float
    source_experiment_id: str
    source_strategy_version_id: str
    source_backtest_result_id: str
    source_analysis_report_id: str
    source_score_id: str
    tags: list[str]
    evidence: dict[str, Any]
    content_hash: str
    created_at: datetime


class KnowledgeExtractResponse(BaseModel):
    experiment_id: str
    dna_count: int
    knowledge_count: int
    knowledge_nodes: list[KnowledgeNodeRead]
    dna_items: list[StrategyDNARead]
    warnings: list[str] = Field(default_factory=list)


class ExperimentKnowledgeResponse(BaseModel):
    experiment_id: str
    knowledge_nodes: list[KnowledgeNodeRead]
    strategy_dna: list[StrategyDNARead]

