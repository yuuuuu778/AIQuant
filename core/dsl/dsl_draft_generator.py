import re
from dataclasses import dataclass, field
from typing import Any

import yaml

from core.dsl.dsl_validator import validate_dsl


@dataclass(frozen=True)
class DSLDraftResult:
    draft_dsl_yaml: str
    missing_fields: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "draft_dsl_yaml": self.draft_dsl_yaml,
            "missing_fields": self.missing_fields,
            "warnings": self.warnings,
        }


def generate_dsl_draft(natural_language_text: str) -> DSLDraftResult:
    text = natural_language_text.strip()
    if not text:
        raise ValueError("natural_language_text must not be empty")

    entry_conditions: list[dict[str, str]] = []
    factors: list[str] = []
    tags: list[str] = ["draft", "A_SHARE"]
    warnings: list[str] = []
    missing_fields: list[str] = []

    ma_condition = _extract_ma_cross(text)
    if ma_condition:
        entry_conditions.append(ma_condition)
        factors.append("moving_average")
        tags.append("ma_cross")

    volume_condition = _extract_volume_breakout(text)
    if volume_condition:
        entry_conditions.append(volume_condition)
        factors.append("volume_breakout")
        tags.append("volume")

    if _mentions_macd(text):
        entry_conditions.append(
            {
                "name": "macd_cross_up",
                "expression": "macd_cross_up(close)",
                "description": "MACD金叉作为买入条件。",
            }
        )
        factors.append("macd")
        tags.append("MACD")

    rsi_condition = _extract_rsi_condition(text)
    if rsi_condition:
        entry_conditions.append(rsi_condition)
        factors.append("rsi")
        tags.append("RSI")

    if _mentions_atr(text):
        factors.append("atr")
        tags.append("ATR")
        warnings.append("ATR动态止损已识别，但 v0.1 暂未完全支持，仅记录为 factor。")

    if not entry_conditions:
        missing_fields.append("signal.entry")
        warnings.append("未识别出明确买入条件，请手动补充 signal.entry。")
        entry_conditions.append(
            {
                "name": "manual_entry_condition",
                "expression": "manual_entry_condition",
                "description": "系统未能识别明确买入条件，请手动编辑。",
            }
        )

    stop_loss = _extract_percent_after_keywords(text, ("止损", "亏损超过", "亏损"))
    take_profit = _extract_percent_after_keywords(text, ("止盈", "盈利超过", "盈利", "获利"))
    max_positions = _extract_max_positions(text) or 5
    position_size = _extract_position_size(text) or 0.2

    if stop_loss is None:
        stop_loss = 0.05
        missing_fields.append("risk.stop_loss")
        warnings.append("未识别止损比例，默认使用 5%。")

    if take_profit is None:
        take_profit = 0.15
        missing_fields.append("risk.take_profit")
        warnings.append("未识别止盈比例，默认使用 15%。")

    strategy_name = _build_strategy_name(factors)
    dsl = {
        "strategy": {
            "name": strategy_name,
            "description": text,
        },
        "market": {
            "type": "A_SHARE",
            "universe": "user_defined",
            "filters": [
                "exclude_st",
                "exclude_suspended",
                "exclude_new_stock_60d",
                "exclude_delisted",
            ],
        },
        "timeframe": {"bar": "1d"},
        "signal": {
            "entry": entry_conditions,
            "exit": [
                {
                    "name": "take_profit_or_stop_loss",
                    "expression": "risk_exit_triggered",
                    "description": "由止盈止损触发退出。",
                }
            ],
        },
        "position": {
            "size": position_size,
            "max_positions": max_positions,
        },
        "risk": {
            "stop_loss": {"type": "percent", "value": stop_loss},
            "take_profit": {"type": "percent", "value": take_profit},
        },
        "execution": {
            "t_plus_1": True,
            "delay": 1,
            "commission": 0.0003,
            "slippage": 0.001,
            "allow_buy_limit_up": False,
            "allow_sell_limit_down": False,
        },
        "factors": _dedupe(factors),
        "tags": _dedupe(tags),
        "metadata": {
            "source_type": "manual_rule_draft",
            "created_by": "dsl_draft_generator",
            "notes": "规则型草案生成器输出，未调用真实 AI API。",
        },
    }

    draft_dsl_yaml = yaml.safe_dump(dsl, allow_unicode=True, sort_keys=False)
    validation = validate_dsl(draft_dsl_yaml)
    warnings.extend(validation.warnings)
    if validation.errors:
        warnings.append("生成的 DSL 草案仍有校验错误，请手动修正：" + "; ".join(validation.errors))

    return DSLDraftResult(
        draft_dsl_yaml=draft_dsl_yaml,
        missing_fields=_dedupe(missing_fields),
        warnings=_dedupe(warnings),
    )


def _extract_ma_cross(text: str) -> dict[str, str] | None:
    periods = _extract_ma_periods(text)
    if len(periods) < 2:
        return None
    if not any(keyword in text for keyword in ("上穿", "金叉", "突破")) and "cross" not in text.lower():
        return None
    short, long = sorted(periods[:2])
    return {
        "name": f"ma{short}_cross_ma{long}",
        "expression": f"cross_up(ma(close, {short}), ma(close, {long}))",
        "description": f"{short}日均线上穿{long}日均线。",
    }


def _extract_ma_periods(text: str) -> list[int]:
    matches: list[int] = []
    for pattern in (r"MA\s*(\d+)", r"(\d+)\s*日(?:均线|线)"):
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            value = int(match.group(1))
            if value not in matches:
                matches.append(value)
    return matches


def _extract_volume_breakout(text: str) -> dict[str, str] | None:
    if "成交量" not in text and "量能" not in text:
        return None
    pattern = r"(?:成交量|量能).*?(?:大于|超过|放大|高于).*?(\d+)\s*日(?:均量|平均量|均线|均值)?.*?([0-9]+(?:\.[0-9]+)?)\s*倍"
    match = re.search(pattern, text)
    if match:
        period = int(match.group(1))
        multiple = float(match.group(2))
    else:
        period = 20
        multiple = 1.5
    return {
        "name": "volume_breakout",
        "expression": f"volume > ma(volume, {period}) * {multiple:g}",
        "description": f"成交量大于{period}日均量{multiple:g}倍。",
    }


def _extract_percent_after_keywords(text: str, keywords: tuple[str, ...]) -> float | None:
    for keyword in keywords:
        pattern = rf"{keyword}\s*(?:超过|达到|为|到)?\s*([0-9]+(?:\.[0-9]+)?)\s*%"
        match = re.search(pattern, text)
        if match:
            return round(float(match.group(1)) / 100, 6)
    return None


def _extract_max_positions(text: str) -> int | None:
    patterns = (
        r"最多(?:持有|持仓)?\s*(\d+)\s*只(?:股票)?",
        r"最多\s*(\d+)\s*只(?:股票)?",
        r"max_positions\s*[:=]\s*(\d+)",
    )
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return int(match.group(1))
    return None


def _extract_position_size(text: str) -> float | None:
    patterns = (
        r"(?:每只|单票|单只股票?)\s*([0-9]+(?:\.[0-9]+)?)\s*%\s*(?:仓位)?",
        r"仓位\s*([0-9]+(?:\.[0-9]+)?)\s*%",
        r"position\.size\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)",
    )
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            value = float(match.group(1))
            return round(value / 100, 6) if value > 1 else value
    return None


def _mentions_macd(text: str) -> bool:
    return "macd" in text.lower() and any(keyword in text for keyword in ("金叉", "上穿", "cross"))


def _extract_rsi_condition(text: str) -> dict[str, str] | None:
    match = re.search(r"RSI\s*(?:小于|低于|<)\s*(\d+(?:\.\d+)?)", text, flags=re.IGNORECASE)
    if not match:
        return None
    threshold = float(match.group(1))
    threshold_text = f"{threshold:g}"
    return {
        "name": f"rsi_below_{threshold_text.replace('.', '_')}",
        "expression": f"rsi(close, 14) < {threshold_text}",
        "description": f"RSI小于{threshold_text}。",
    }


def _mentions_atr(text: str) -> bool:
    return "atr" in text.lower() and "止损" in text


def _build_strategy_name(factors: list[str]) -> str:
    if "moving_average" in factors and "volume_breakout" in factors:
        return "MA Volume Draft Strategy"
    if "macd" in factors:
        return "MACD Draft Strategy"
    if "rsi" in factors:
        return "RSI Reversal Draft Strategy"
    return "Rule Draft Strategy"


def _dedupe(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        if value and value not in result:
            result.append(value)
    return result

