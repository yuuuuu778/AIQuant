from typing import Any

import yaml

from core.dsl.dsl_schema import RiskRule, StrategyDSL
from knowledge.knowledge_schema import DNAExtractionResult, DNAItem


def extract_strategy_dna(
    dsl_yaml: str,
    strategy_score: Any | None = None,
    analysis_report: Any | None = None,
    backtest_result: Any | None = None,
) -> DNAExtractionResult:
    dsl = StrategyDSL.model_validate(yaml.safe_load(dsl_yaml))
    evidence_base = _base_evidence(strategy_score, analysis_report, backtest_result)
    items: list[DNAItem] = []

    for factor in dsl.factors:
        items.append(
            DNAItem(
                factor=str(factor),
                factor_type=_factor_type_from_factor(str(factor)),
                weight=0.6,
                evidence={**evidence_base, "source": "dsl.factors"},
            )
        )

    for tag in dsl.tags:
        items.append(
            DNAItem(
                factor=str(tag),
                factor_type="tag",
                weight=0.6,
                evidence={**evidence_base, "source": "dsl.tags"},
            )
        )

    for condition in dsl.signal.entry:
        for item in _entry_expression_items(condition.expression, evidence_base):
            items.append(item)

    for condition in dsl.signal.exit:
        for item in _exit_expression_items(condition.expression, evidence_base):
            items.append(item)

    items.append(
        DNAItem(
            factor="stop_loss",
            factor_type="risk_control",
            weight=0.8,
            evidence={**evidence_base, "source": "dsl.risk.stop_loss", "value": _risk_value(dsl.risk.stop_loss)},
        )
    )
    items.append(
        DNAItem(
            factor="take_profit",
            factor_type="risk_control",
            weight=0.8,
            evidence={**evidence_base, "source": "dsl.risk.take_profit", "value": _risk_value(dsl.risk.take_profit)},
        )
    )

    if dsl.execution.t_plus_1:
        items.append(
            DNAItem(
                factor="t_plus_1",
                factor_type="execution",
                weight=0.5,
                evidence={**evidence_base, "source": "dsl.execution.t_plus_1"},
            )
        )
    if dsl.execution.allow_buy_limit_up:
        items.append(
            DNAItem(
                factor="allow_buy_limit_up_execution_risk",
                factor_type="execution",
                weight=0.5,
                evidence={**evidence_base, "source": "dsl.execution.allow_buy_limit_up", "risk_type": "execution_risk"},
            )
        )
    if dsl.execution.allow_sell_limit_down:
        items.append(
            DNAItem(
                factor="allow_sell_limit_down_execution_risk",
                factor_type="execution",
                weight=0.5,
                evidence={**evidence_base, "source": "dsl.execution.allow_sell_limit_down", "risk_type": "execution_risk"},
            )
        )

    return DNAExtractionResult(dna_items=_dedupe_items(items))


def _entry_expression_items(expression: str, evidence_base: dict[str, Any]) -> list[DNAItem]:
    expr = expression.lower().replace(" ", "")
    items: list[DNAItem] = []
    if "cross_up(ma(" in expr:
        items.append(
            DNAItem(
                factor="ma_cross",
                factor_type="indicator",
                weight=0.9,
                evidence={**evidence_base, "source": "signal.entry", "expression": expression},
            )
        )
    if "volume>ma(volume" in expr:
        items.append(
            DNAItem(
                factor="volume_breakout",
                factor_type="volume",
                weight=0.9,
                evidence={**evidence_base, "source": "signal.entry", "expression": expression},
            )
        )
    if "macd_cross_up(close)" in expr:
        items.append(
            DNAItem(
                factor="macd_cross",
                factor_type="indicator",
                weight=0.9,
                evidence={**evidence_base, "source": "signal.entry", "expression": expression},
            )
        )
    if "rsi(close,14)<30" in expr or "rsi(close,14)<=30" in expr or "rsi(close,14)>70" in expr or "rsi(close,14)>=70" in expr:
        items.append(
            DNAItem(
                factor="rsi_reversal",
                factor_type="indicator",
                weight=0.9,
                evidence={**evidence_base, "source": "signal.entry", "expression": expression},
            )
        )
    return items


def _exit_expression_items(expression: str, evidence_base: dict[str, Any]) -> list[DNAItem]:
    expr = expression.lower().replace(" ", "")
    items: list[DNAItem] = []
    if "cross_down(" in expr:
        items.append(
            DNAItem(
                factor="ma_exit",
                factor_type="indicator",
                weight=0.7,
                evidence={**evidence_base, "source": "signal.exit", "expression": expression},
            )
        )
    if expr == "risk_exit_triggered":
        items.append(
            DNAItem(
                factor="risk_exit",
                factor_type="risk_control",
                weight=0.7,
                evidence={**evidence_base, "source": "signal.exit", "expression": expression},
            )
        )
    return items


def _base_evidence(strategy_score: Any | None, analysis_report: Any | None, backtest_result: Any | None) -> dict[str, Any]:
    evidence: dict[str, Any] = {}
    if strategy_score is not None:
        evidence["total_score"] = getattr(strategy_score, "total_score", None)
        evidence["risk_score"] = getattr(strategy_score, "risk_score", None)
        evidence["confidence_score"] = getattr(strategy_score, "confidence_score", None)
    if analysis_report is not None:
        evidence["recommendation"] = getattr(analysis_report, "recommendation", None)
    if backtest_result is not None:
        evidence["trade_count"] = getattr(backtest_result, "trade_count", None)
        evidence["max_drawdown"] = getattr(backtest_result, "max_drawdown", None)
        evidence["annual_return"] = getattr(backtest_result, "annual_return", None)
    return {key: value for key, value in evidence.items() if value is not None}


def _factor_type_from_factor(factor: str) -> str:
    value = factor.lower()
    if "volume" in value:
        return "volume"
    if "stop" in value or "risk" in value:
        return "risk_control"
    if "position" in value:
        return "position"
    if "t_plus" in value or "execution" in value:
        return "execution"
    if "breakout" in value and "volume" not in value:
        return "price_action"
    return "indicator"


def _risk_value(value: float | RiskRule) -> float:
    if isinstance(value, RiskRule):
        return float(value.value)
    return float(value)


def _dedupe_items(items: list[DNAItem]) -> list[DNAItem]:
    seen: set[tuple[str, str]] = set()
    result: list[DNAItem] = []
    for item in items:
        key = (item.factor, item.factor_type)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result

