import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _condition_name_from_expression(expression: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_]+", "_", expression.lower()).strip("_")
    return clean[:48] or "condition"


class StrategySection(BaseModel):
    name: str
    description: str = ""

    model_config = ConfigDict(extra="forbid")


class MarketSection(BaseModel):
    type: str = "A_SHARE"
    universe: str = "USER_SELECTED"
    filters: list[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="forbid")

    @field_validator("filters", mode="before")
    @classmethod
    def normalize_filters(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            return value
        return [str(item).strip().lower() for item in value if str(item).strip()]


class TimeframeSection(BaseModel):
    bar: str = "1d"

    model_config = ConfigDict(extra="forbid")


class SignalCondition(BaseModel):
    name: str
    expression: str
    description: str = ""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def normalize_condition(cls, data: Any) -> Any:
        if isinstance(data, str):
            return {
                "name": _condition_name_from_expression(data),
                "expression": data,
                "description": "",
            }
        if isinstance(data, dict):
            if "expression" not in data and "condition" in data:
                data = {**data, "expression": data["condition"]}
            if "name" not in data and "expression" in data:
                data = {**data, "name": _condition_name_from_expression(str(data["expression"]))}
            return data
        return data


class SignalSection(BaseModel):
    entry: list[SignalCondition] = Field(default_factory=list)
    exit: list[SignalCondition] = Field(default_factory=list)

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def normalize_signal_section(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        for key in ("entry", "exit"):
            value = normalized.get(key)
            if isinstance(value, dict) and "conditions" in value:
                normalized[key] = value.get("conditions") or []
            elif value is None:
                normalized[key] = []
        return normalized


class PositionSection(BaseModel):
    size: float = 0.2
    max_positions: int = 5
    rebalance: str | None = None

    model_config = ConfigDict(extra="forbid")


class RiskRule(BaseModel):
    type: Literal["percent"] = "percent"
    value: float

    model_config = ConfigDict(extra="forbid")


class RiskSection(BaseModel):
    stop_loss: float | RiskRule
    take_profit: float | RiskRule
    max_drawdown: RiskRule | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def normalize_risk_section(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        for key in ("stop_loss", "take_profit", "max_drawdown"):
            value = normalized.get(key)
            if isinstance(value, (int, float)):
                normalized[key] = {"type": "percent", "value": float(value)}
        return normalized


class ExecutionSection(BaseModel):
    t_plus_1: bool = True
    delay: int = 1
    commission: float = 0.0003
    slippage: float = 0.001
    allow_buy_limit_up: bool = False
    allow_sell_limit_down: bool = False

    model_config = ConfigDict(extra="forbid")


class MetadataSection(BaseModel):
    source_model: str | None = None
    source_type: str | None = None
    created_by: str | None = None
    notes: str | None = None

    model_config = ConfigDict(extra="forbid")


class StrategyDSL(BaseModel):
    strategy: StrategySection
    market: MarketSection = Field(default_factory=MarketSection)
    timeframe: TimeframeSection = Field(default_factory=TimeframeSection)
    signal: SignalSection
    position: PositionSection = Field(default_factory=PositionSection)
    risk: RiskSection
    execution: ExecutionSection = Field(default_factory=ExecutionSection)
    factors: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    metadata: MetadataSection = Field(default_factory=MetadataSection)

    model_config = ConfigDict(extra="forbid")
