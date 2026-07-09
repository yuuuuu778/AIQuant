from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AnalysisRunRequest(BaseModel):
    backtest_result_id: str


class AnalysisRunResponse(BaseModel):
    score_id: str
    analysis_report_id: str
    score: dict[str, Any]
    report: dict[str, Any]


class StrategyScoreRead(BaseModel):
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
    score_detail: dict[str, Any]
    created_at: datetime


class AnalysisReportRead(BaseModel):
    id: str
    experiment_id: str
    strategy_version_id: str
    backtest_result_id: str
    score_id: str
    summary: str
    strengths: list[str]
    weaknesses: list[str]
    risk_analysis: str
    improvement_suggestions: list[str]
    conclusion: str
    recommendation: str
    report: dict[str, Any]
    created_at: datetime

