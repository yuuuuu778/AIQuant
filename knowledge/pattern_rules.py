import json
from typing import Any

from knowledge.knowledge_schema import DNAItem, KnowledgeNodeDraft


def build_knowledge_node_drafts(
    metrics: dict[str, Any],
    score_detail: dict[str, Any],
    report: dict[str, Any],
    dna_items: list[DNAItem],
    tags: list[str] | None = None,
) -> list[KnowledgeNodeDraft]:
    tags = tags or []
    drafts: list[KnowledgeNodeDraft] = []
    total_score = float(score_detail.get("total_score") or 0)
    sub_scores = score_detail.get("sub_scores") or {}
    risk_score = float(sub_scores.get("risk_score") or 0)
    confidence_score = float(sub_scores.get("confidence_score") or 0)
    recommendation = str(report.get("recommendation") or "")
    trade_count = int(metrics.get("trade_count") or 0)
    max_drawdown = abs(float(metrics.get("max_drawdown") or 0))
    factors = [item.factor for item in dna_items]

    if total_score >= 80 and recommendation in {"continue_research", "paper_trade_candidate"}:
        drafts.append(
            KnowledgeNodeDraft(
                type="success_pattern",
                title="高评分策略模式",
                content="该实验表现较好，建议继续研究其策略结构。",
                confidence=min(total_score / 100, 0.95),
                tags=tags,
                evidence={
                    "total_score": total_score,
                    "annual_return": metrics.get("annual_return"),
                    "max_drawdown": metrics.get("max_drawdown"),
                    "trade_count": trade_count,
                    "recommendation": recommendation,
                    "factors": factors,
                },
            )
        )

    if total_score < 50 or recommendation == "archive":
        drafts.append(
            KnowledgeNodeDraft(
                type="failure_pattern",
                title="低评分策略模式",
                content="该实验表现较弱，建议归档或大幅修改。",
                confidence=0.7,
                tags=tags,
                evidence={
                    "total_score": total_score,
                    "weaknesses": report.get("weaknesses") or [],
                    "risk_analysis": report.get("risk_analysis"),
                    "recommendation": recommendation,
                },
            )
        )

    if max_drawdown > 0.2 or risk_score < 60:
        drafts.append(
            KnowledgeNodeDraft(
                type="risk_warning",
                title="回撤风险较高",
                content="该策略存在较明显回撤风险，需要优化风控。",
                confidence=0.75,
                tags=tags,
                evidence={
                    "max_drawdown": metrics.get("max_drawdown"),
                    "risk_score": risk_score,
                    "total_score": total_score,
                },
            )
        )

    if trade_count < 5 or confidence_score < 50:
        drafts.append(
            KnowledgeNodeDraft(
                type="risk_warning",
                title="样本数量不足",
                content="该策略交易次数较少，当前评分可信度有限。",
                confidence=0.8,
                tags=tags,
                evidence={
                    "trade_count": trade_count,
                    "confidence_score": confidence_score,
                    "total_score": total_score,
                },
            )
        )

    for suggestion in report.get("improvement_suggestions") or []:
        drafts.append(
            KnowledgeNodeDraft(
                type="improvement_suggestion",
                title="策略改进建议",
                content=str(suggestion),
                confidence=0.65,
                tags=tags,
                evidence={
                    "total_score": total_score,
                    "recommendation": recommendation,
                    "suggestion": str(suggestion),
                },
            )
        )

    for item in dna_items:
        drafts.append(
            KnowledgeNodeDraft(
                type="factor_observation",
                title=f"策略因子观察：{item.factor}",
                content=f"该实验包含 {item.factor} 因子，可用于后续策略DNA统计。",
                confidence=min(max(item.weight, 0.1), 0.9),
                tags=[*tags, item.factor],
                evidence={
                    "factor": item.factor,
                    "factor_type": item.factor_type,
                    "weight": item.weight,
                    "dna_evidence": _json_safe(item.evidence),
                },
            )
        )

    return drafts


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))

