from datetime import datetime
from typing import Any

import yaml

from analysis.report_schema import ScoreResult
from core.dsl.dsl_schema import StrategyDSL


SCORE_WEIGHTS = {
    "return_score": 0.30,
    "risk_score": 0.25,
    "stability_score": 0.20,
    "execution_score": 0.15,
    "complexity_score": 0.05,
    "confidence_score": 0.05,
}


def score_strategy(
    metrics: dict[str, Any],
    trades: list[dict[str, Any]],
    equity_curve: list[dict[str, Any]],
    dsl_yaml: str,
    warnings: list[str] | None = None,
) -> ScoreResult:
    warnings = warnings or []
    dsl = StrategyDSL.model_validate(yaml.safe_load(dsl_yaml))
    explanations: list[str] = []
    score_warnings: list[str] = list(warnings)

    return_score = _score_return(metrics, explanations)
    risk_score = _score_risk(metrics, explanations)
    stability_score = _score_stability(metrics, explanations)
    execution_score = _score_execution(metrics, score_warnings, explanations)
    complexity_score = _score_complexity(dsl, explanations)
    confidence_score = _score_confidence(metrics, equity_curve, score_warnings, explanations)

    sub_scores = {
        "return_score": return_score,
        "risk_score": risk_score,
        "stability_score": stability_score,
        "execution_score": execution_score,
        "complexity_score": complexity_score,
        "confidence_score": confidence_score,
    }
    total_score = sum(sub_scores[key] * SCORE_WEIGHTS[key] for key in SCORE_WEIGHTS)
    return ScoreResult(
        total_score=round(_clamp(total_score), 2),
        sub_scores={key: round(_clamp(value), 2) for key, value in sub_scores.items()},
        weights=SCORE_WEIGHTS.copy(),
        explanations=explanations,
        warnings=score_warnings,
    )


def _score_return(metrics: dict[str, Any], explanations: list[str]) -> float:
    annual_return = float(metrics.get("annual_return") or 0)
    benchmark_return = float(metrics.get("benchmark_return") or 0)
    if annual_return <= 0:
        score = 15 + max(annual_return, -0.5) * 20
    elif annual_return <= 0.05:
        score = 30 + annual_return / 0.05 * 20
    elif annual_return <= 0.15:
        score = 50 + (annual_return - 0.05) / 0.10 * 20
    elif annual_return <= 0.30:
        score = 70 + (annual_return - 0.15) / 0.15 * 15
    else:
        score = 85 + min((annual_return - 0.30) / 0.30 * 15, 15)

    if annual_return > benchmark_return:
        score += 8
        explanations.append("收益能力：年化收益跑赢简化基准。")
    elif annual_return + 0.03 < benchmark_return:
        score -= 12
        explanations.append("收益能力：年化收益明显跑输简化基准。")
    else:
        explanations.append("收益能力：年化收益与简化基准接近。")
    return _clamp(score)


def _score_risk(metrics: dict[str, Any], explanations: list[str]) -> float:
    drawdown = abs(float(metrics.get("max_drawdown") or 0))
    if drawdown <= 0.05:
        score = 95
    elif drawdown <= 0.10:
        score = 90 - (drawdown - 0.05) / 0.05 * 10
    elif drawdown <= 0.20:
        score = 80 - (drawdown - 0.10) / 0.10 * 20
    elif drawdown <= 0.35:
        score = 60 - (drawdown - 0.20) / 0.15 * 20
    else:
        score = max(10, 40 - (drawdown - 0.35) / 0.25 * 30)
    explanations.append(f"风险控制：最大回撤约为 {drawdown:.2%}。")
    return _clamp(score)


def _score_stability(metrics: dict[str, Any], explanations: list[str]) -> float:
    trade_count = int(metrics.get("trade_count") or 0)
    win_rate = float(metrics.get("win_rate") or 0)
    profit_factor = metrics.get("profit_factor")
    score = 55
    if trade_count < 5:
        score -= 18
    elif trade_count >= 20:
        score += 8
    if win_rate > 0.55:
        score += 12
    elif win_rate < 0.40:
        score -= 12
    if profit_factor is not None:
        pf = float(profit_factor)
        if pf > 1.5:
            score += 12
        elif pf < 1:
            score -= 15
    explanations.append(f"稳定性：交易次数 {trade_count}，胜率 {win_rate:.2%}。")
    return _clamp(score)


def _score_execution(metrics: dict[str, Any], warnings: list[str], explanations: list[str]) -> float:
    trade_count = int(metrics.get("trade_count") or 0)
    if trade_count == 0:
        score = 20
    elif trade_count <= 3:
        score = 50
    elif trade_count <= 80:
        score = 85
    else:
        score = 65
        warnings.append("交易次数较高，后续需要关注换手和交易成本。")
    if any("limit-up" in warning or "limit-down" in warning for warning in warnings):
        score -= 10
    explanations.append(f"可执行性：当前交易次数为 {trade_count}。")
    return _clamp(score)


def _score_complexity(dsl: StrategyDSL, explanations: list[str]) -> float:
    condition_count = len(dsl.signal.entry) + len(dsl.signal.exit)
    factor_count = len(dsl.factors)
    if 3 <= condition_count + factor_count <= 7:
        score = 88
    elif condition_count + factor_count < 3:
        score = 65
    else:
        score = max(45, 85 - (condition_count + factor_count - 7) * 8)
    explanations.append(f"复杂度：条件和因子数量合计 {condition_count + factor_count}。")
    return _clamp(score)


def _score_confidence(
    metrics: dict[str, Any],
    equity_curve: list[dict[str, Any]],
    warnings: list[str],
    explanations: list[str],
) -> float:
    trade_count = int(metrics.get("trade_count") or 0)
    days = _backtest_days(metrics, equity_curve)
    score = 45
    score += min(trade_count * 2, 30)
    score += min(days / 252 * 20, 20)
    if trade_count < 5:
        score -= 20
        warnings.append("交易次数少于 5，评分可信度有限。")
    if days < 60:
        score -= 15
        warnings.append("回测区间少于 60 个自然日，样本区间偏短。")
    if warnings:
        score -= min(len(warnings) * 3, 12)
    explanations.append(f"可信度：交易次数 {trade_count}，回测天数约 {days} 天。")
    return _clamp(score)


def _backtest_days(metrics: dict[str, Any], equity_curve: list[dict[str, Any]]) -> int:
    start = metrics.get("start_date")
    end = metrics.get("end_date")
    if start and end:
        try:
            return max((datetime.fromisoformat(end) - datetime.fromisoformat(start)).days + 1, 0)
        except ValueError:
            pass
    return len(equity_curve)


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, float(value)))

