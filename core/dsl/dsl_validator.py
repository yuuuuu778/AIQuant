from dataclasses import dataclass, field
from typing import Any

import yaml
from pydantic import ValidationError

from core.dsl.dsl_schema import RiskRule, StrategyDSL


FUTURE_KEYWORDS = (
    "future",
    "tomorrow",
    "tomorrow_close",
    "next_close",
    "next_high",
    "next_low",
    "未来",
    "明日收盘价",
    "次日收盘价",
    "未来收益",
)

REQUIRED_A_SHARE_FILTERS = (
    "exclude_st",
    "exclude_suspended",
    "exclude_new_stock_60d",
)


@dataclass(frozen=True)
class DSLValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    normalized_dsl: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "normalized_dsl": self.normalized_dsl,
        }


def load_dsl_yaml(dsl_yaml: str) -> dict[str, Any]:
    try:
        data = yaml.safe_load(dsl_yaml)
    except yaml.YAMLError as exc:
        raise ValueError(f"DSL YAML parse failed: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("DSL root must be a mapping/object")
    return data


def validate_dsl(dsl_yaml: str) -> DSLValidationResult:
    errors: list[str] = []
    warnings: list[str] = []
    normalized_dsl: dict[str, Any] = {}

    try:
        data = load_dsl_yaml(dsl_yaml)
    except ValueError as exc:
        return DSLValidationResult(valid=False, errors=[str(exc)], warnings=[], normalized_dsl={})

    try:
        dsl = StrategyDSL.model_validate(data)
        normalized_dsl = dsl.model_dump(mode="json", exclude_none=True)
    except ValidationError as exc:
        return DSLValidationResult(
            valid=False,
            errors=_format_pydantic_errors(exc),
            warnings=[],
            normalized_dsl={},
        )

    if not dsl.strategy.name.strip():
        errors.append("strategy.name is required")

    if dsl.market.type != "A_SHARE":
        errors.append("market.type must be A_SHARE")

    if dsl.timeframe.bar != "1d":
        errors.append("timeframe.bar only supports 1d in v0.1")

    if not dsl.signal.entry:
        errors.append("signal.entry must not be empty")

    if not 0 < dsl.position.size <= 1:
        errors.append("position.size must be greater than 0 and less than or equal to 1")

    if dsl.position.max_positions <= 0:
        errors.append("position.max_positions must be greater than 0")

    stop_loss = _risk_value(dsl.risk.stop_loss)
    take_profit = _risk_value(dsl.risk.take_profit)
    if not 0 < stop_loss < 1:
        errors.append("risk.stop_loss.value must be greater than 0 and less than 1")
    if not 0 < take_profit < 1:
        errors.append("risk.take_profit.value must be greater than 0 and less than 1")

    if dsl.execution.commission < 0:
        errors.append("execution.commission must not be negative")
    if dsl.execution.slippage < 0:
        errors.append("execution.slippage must not be negative")
    if dsl.execution.delay < 0:
        errors.append("execution.delay must be greater than or equal to 0")

    for path, keyword in _find_future_keywords_in_expressions(normalized_dsl):
        errors.append(f"future-looking keyword '{keyword}' is not allowed at {path}")

    if not dsl.signal.exit:
        warnings.append("signal.exit is empty; strategy lacks explicit exit conditions")

    if dsl.execution.allow_buy_limit_up:
        warnings.append("allow_buy_limit_up is true; limit-up buys may not be executable in A-share trading")

    if dsl.execution.allow_sell_limit_down:
        warnings.append("allow_sell_limit_down is true; limit-down sells may not be executable in A-share trading")

    market_filters = set(dsl.market.filters)
    for required_filter in REQUIRED_A_SHARE_FILTERS:
        if required_filter not in market_filters:
            warnings.append(f"market.filters is missing {required_filter}")

    if stop_loss > take_profit:
        warnings.append("risk.stop_loss.value is greater than risk.take_profit.value")

    if dsl.position.size * dsl.position.max_positions > 1.2:
        warnings.append("position.size * position.max_positions is greater than 1.2; total allocation may be too high")

    if dsl.signal.entry and dsl.signal.exit and _condition_expressions(dsl.signal.entry) == _condition_expressions(dsl.signal.exit):
        warnings.append("signal.entry and signal.exit conditions are identical")

    if len(dsl.signal.entry) < 2:
        warnings.append("signal.entry has fewer than 2 conditions; strategy may be under-specified")

    return DSLValidationResult(
        valid=not errors,
        errors=errors,
        warnings=warnings,
        normalized_dsl=normalized_dsl,
    )


def _risk_value(value: float | RiskRule) -> float:
    if isinstance(value, RiskRule):
        return value.value
    return float(value)


def _condition_expressions(conditions: list[Any]) -> list[str]:
    expressions = []
    for condition in conditions:
        expression = getattr(condition, "expression", "")
        expressions.append(str(expression).strip())
    return expressions


def _format_pydantic_errors(exc: ValidationError) -> list[str]:
    errors = []
    for item in exc.errors():
        loc = ".".join(str(part) for part in item.get("loc", ()))
        message = item.get("msg", "invalid value")
        errors.append(f"{loc}: {message}" if loc else message)
    return errors


def _find_future_keywords_in_expressions(normalized_dsl: dict[str, Any]) -> list[tuple[str, str]]:
    signal = normalized_dsl.get("signal", {})
    found: list[tuple[str, str]] = []
    for signal_side in ("entry", "exit"):
        for index, condition in enumerate(signal.get(signal_side, [])):
            expression = str(condition.get("expression", ""))
            lowered = expression.lower()
            for keyword in FUTURE_KEYWORDS:
                if keyword.lower() in lowered:
                    found.append((f"$.signal.{signal_side}[{index}].expression", keyword))
    return found

