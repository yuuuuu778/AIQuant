from dataclasses import dataclass, field
from typing import Any, Literal


Recommendation = Literal["continue_research", "optimize", "archive", "paper_trade_candidate"]


@dataclass(frozen=True)
class ScoreResult:
    total_score: float
    sub_scores: dict[str, float]
    weights: dict[str, float]
    explanations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_score": self.total_score,
            "sub_scores": self.sub_scores,
            "weights": self.weights,
            "explanations": self.explanations,
            "warnings": self.warnings,
        }


@dataclass(frozen=True)
class AnalysisReport:
    summary: str
    strengths: list[str]
    weaknesses: list[str]
    risk_analysis: str
    improvement_suggestions: list[str]
    conclusion: str
    recommendation: Recommendation

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "strengths": self.strengths,
            "weaknesses": self.weaknesses,
            "risk_analysis": self.risk_analysis,
            "improvement_suggestions": self.improvement_suggestions,
            "conclusion": self.conclusion,
            "recommendation": self.recommendation,
        }

