from typing import Any

from pydantic import BaseModel, Field


class PipelineRunRequest(BaseModel):
    strategy_version_id: str | None = None
    symbols: list[str]
    start_date: str
    end_date: str
    initial_cash: float = Field(default=1_000_000, gt=0)
    force_refresh: bool = False


class PipelineResult(BaseModel):
    pipeline_run_id: str | None = None
    experiment_id: str
    strategy_version_id: str | None = None
    backtest_result_id: str | None = None
    score_id: str | None = None
    analysis_report_id: str | None = None
    final_status: str
    dsl_validation: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
    score: dict[str, Any] = Field(default_factory=dict)
    report: dict[str, Any] = Field(default_factory=dict)
    knowledge_count: int = 0
    dna_count: int = 0
    knowledge_warnings: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    logs: list[dict[str, Any]] = Field(default_factory=list)


class PipelineSummary(BaseModel):
    experiment: dict[str, Any]
    latest_strategy_version: dict[str, Any] | None = None
    latest_backtest_result: dict[str, Any] | None = None
    latest_score: dict[str, Any] | None = None
    latest_analysis_report: dict[str, Any] | None = None
    logs: list[dict[str, Any]]
