from datetime import datetime
from typing import Any

from pydantic import BaseModel


class DashboardExperimentSummary(BaseModel):
    id: str
    project_id: str
    name: str
    status: str
    created_at: datetime
    updated_at: datetime


class DashboardPipelineRunSummary(BaseModel):
    id: str
    experiment_id: str
    status: str
    strategy_version_id: str | None
    backtest_result_id: str | None
    score_id: str | None
    analysis_report_id: str | None
    started_at: datetime
    finished_at: datetime | None
    created_at: datetime


class DashboardScoreSummary(BaseModel):
    id: str
    experiment_id: str
    strategy_version_id: str
    backtest_result_id: str
    total_score: float
    return_score: float
    risk_score: float
    stability_score: float
    execution_score: float
    complexity_score: float
    confidence_score: float
    created_at: datetime


class DashboardSummary(BaseModel):
    project_count: int
    experiment_count: int
    status_counts: dict[str, int]
    latest_experiments: list[DashboardExperimentSummary]
    latest_pipeline_runs: list[DashboardPipelineRunSummary]
    best_scores: list[DashboardScoreSummary]
    knowledge_count: int
    dna_count: int

