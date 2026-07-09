from typing import Any

import yaml

from analysis.report_schema import AnalysisReport, Recommendation, ScoreResult
from core.dsl.dsl_schema import StrategyDSL


def generate_analysis_report(
    metrics: dict[str, Any],
    trades: list[dict[str, Any]],
    equity_curve: list[dict[str, Any]],
    score: ScoreResult,
    dsl_yaml: str,
    warnings: list[str] | None = None,
) -> AnalysisReport:
    warnings = warnings or []
    dsl = StrategyDSL.model_validate(yaml.safe_load(dsl_yaml))
    total_return = float(metrics.get("total_return") or 0)
    annual_return = float(metrics.get("annual_return") or 0)
    max_drawdown = abs(float(metrics.get("max_drawdown") or 0))
    win_rate = float(metrics.get("win_rate") or 0)
    trade_count = int(metrics.get("trade_count") or 0)
    benchmark_return = float(metrics.get("benchmark_return") or 0)
    profit_factor = metrics.get("profit_factor")

    beat_benchmark = total_return > benchmark_return
    summary = (
        f"该策略在本次回测中总收益为 {total_return:.2%}，年化收益为 {annual_return:.2%}，"
        f"最大回撤约 {max_drawdown:.2%}，胜率 {win_rate:.2%}，交易次数 {trade_count} 次，"
        f"综合评分 {score.total_score:.2f} 分。"
        f"{'策略跑赢了简化基准。' if beat_benchmark else '策略未跑赢简化基准。'}"
    )

    strengths = _build_strengths(metrics, score, beat_benchmark)
    weaknesses = _build_weaknesses(metrics, trades, beat_benchmark)
    risk_analysis = (
        f"风险方面，最大回撤约为 {max_drawdown:.2%}。"
        f"当前交易样本为 {trade_count} 次，样本数量会影响结论可信度；"
        "规则型回测仍存在过拟合风险，且未完整模拟涨跌停、真实成交排队和流动性冲击。"
        f"本次策略因子包括：{', '.join(dsl.factors) if dsl.factors else '未标注'}。"
    )
    improvement_suggestions = _build_suggestions(metrics, score)
    recommendation = choose_recommendation(score.total_score, max_drawdown, trade_count)
    conclusion = _build_conclusion(recommendation)

    return AnalysisReport(
        summary=summary,
        strengths=strengths,
        weaknesses=weaknesses,
        risk_analysis=risk_analysis,
        improvement_suggestions=improvement_suggestions,
        conclusion=conclusion,
        recommendation=recommendation,
    )


def choose_recommendation(total_score: float, max_drawdown_abs: float, trade_count: int) -> Recommendation:
    if total_score >= 85 and max_drawdown_abs <= 0.15 and trade_count >= 20:
        return "paper_trade_candidate"
    if total_score >= 70:
        return "continue_research"
    if total_score >= 50:
        return "optimize"
    return "archive"


def _build_strengths(metrics: dict[str, Any], score: ScoreResult, beat_benchmark: bool) -> list[str]:
    strengths: list[str] = []
    if float(metrics.get("annual_return") or 0) > 0.15:
        strengths.append("年化收益表现较好。")
    if abs(float(metrics.get("max_drawdown") or 0)) <= 0.10:
        strengths.append("回撤控制较好。")
    if float(metrics.get("win_rate") or 0) > 0.55:
        strengths.append("胜率较高。")
    profit_factor = metrics.get("profit_factor")
    if profit_factor is not None and float(profit_factor) > 1.5:
        strengths.append("盈利因子较高。")
    if beat_benchmark:
        strengths.append("本次回测跑赢简化基准。")
    trade_count = int(metrics.get("trade_count") or 0)
    if 5 <= trade_count <= 80:
        strengths.append("交易频率处于较易观察的区间。")
    if not strengths:
        strengths.append("当前结果没有明显优势，需要更多对照实验验证。")
    return strengths


def _build_weaknesses(metrics: dict[str, Any], trades: list[dict[str, Any]], beat_benchmark: bool) -> list[str]:
    weaknesses: list[str] = []
    trade_count = int(metrics.get("trade_count") or 0)
    max_drawdown = abs(float(metrics.get("max_drawdown") or 0))
    win_rate = float(metrics.get("win_rate") or 0)
    profit_factor = metrics.get("profit_factor")
    if trade_count < 5:
        weaknesses.append("交易次数过少，样本不足。")
    if max_drawdown > 0.20:
        weaknesses.append("最大回撤偏大。")
    if win_rate < 0.40:
        weaknesses.append("胜率偏低。")
    if not beat_benchmark:
        weaknesses.append("本次回测未跑赢简化基准。")
    if profit_factor is not None and float(profit_factor) < 1:
        weaknesses.append("盈利因子不足。")
    if _profit_concentrated(trades):
        weaknesses.append("收益可能主要来自少数交易。")
    if not weaknesses:
        weaknesses.append("暂未发现特别突出的弱点，但仍需扩大样本验证。")
    return weaknesses


def _build_suggestions(metrics: dict[str, Any], score: ScoreResult) -> list[str]:
    suggestions: list[str] = []
    trade_count = int(metrics.get("trade_count") or 0)
    max_drawdown = abs(float(metrics.get("max_drawdown") or 0))
    benchmark_return = float(metrics.get("benchmark_return") or 0)
    total_return = float(metrics.get("total_return") or 0)
    win_rate = float(metrics.get("win_rate") or 0)
    profit_factor = metrics.get("profit_factor")
    if trade_count < 5:
        suggestions.append("建议扩大股票池或延长回测区间，以提高样本数量。")
    if max_drawdown > 0.20:
        suggestions.append("建议优化止损机制或增加趋势过滤，降低回撤风险。")
    if total_return < benchmark_return:
        suggestions.append("建议加入市场状态过滤或优化买入条件，改善相对基准表现。")
    if win_rate < 0.45 and profit_factor is not None and float(profit_factor) > 1.5:
        suggestions.append("策略可能依赖少数大盈利交易，建议检查收益分布和极端交易贡献。")
    if score.total_score >= 70:
        suggestions.append("建议进入更长周期和多股票池验证。")
    if not suggestions:
        suggestions.append("建议保留当前策略设定，并增加不同市场阶段的对照测试。")
    return suggestions


def _build_conclusion(recommendation: Recommendation) -> str:
    mapping = {
        "paper_trade_candidate": "该策略具备进入模拟盘观察候选的条件。",
        "continue_research": "该策略值得继续研究，但需要更多样本和更长周期验证。",
        "optimize": "该策略暂不适合进入模拟观察，建议先优化后再复测。",
        "archive": "该策略当前表现较弱，建议归档或仅作为失败样本保留。",
    }
    return mapping[recommendation] + " 本报告仅为研究辅助，不构成投资建议。"


def _profit_concentrated(trades: list[dict[str, Any]]) -> bool:
    pnls = [float(trade.get("pnl") or 0) for trade in trades if float(trade.get("pnl") or 0) > 0]
    if len(pnls) < 3:
        return False
    return max(pnls) / sum(pnls) > 0.6 if sum(pnls) else False
