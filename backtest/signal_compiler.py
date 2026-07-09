import re

import pandas as pd


class SignalCompileError(ValueError):
    pass


def evaluate_operand(df: pd.DataFrame, operand: str) -> pd.Series:
    expression = operand.strip()
    column_match = re.fullmatch(r"(open|high|low|close|volume)", expression, flags=re.IGNORECASE)
    if column_match:
        column = column_match.group(1).lower()
        return pd.to_numeric(df[column], errors="coerce")

    ma_match = re.fullmatch(r"ma\((open|high|low|close|volume),\s*(\d+)\)", expression, flags=re.IGNORECASE)
    if ma_match:
        column = ma_match.group(1).lower()
        window = int(ma_match.group(2))
        return pd.to_numeric(df[column], errors="coerce").rolling(window).mean()

    rsi_match = re.fullmatch(r"rsi\(close,\s*(\d+)\)", expression, flags=re.IGNORECASE)
    if rsi_match:
        period = int(rsi_match.group(1))
        return calculate_rsi(pd.to_numeric(df["close"], errors="coerce"), period)

    raise SignalCompileError(f"Unsupported operand: {operand}")


def compile_expression(df: pd.DataFrame, expression: str) -> pd.Series:
    expr = expression.strip()
    if expr == "risk_exit_triggered":
        return pd.Series(False, index=df.index)

    cross_match = re.fullmatch(
        r"cross_(up|down)\((ma\((?:open|high|low|close|volume),\s*\d+\)),\s*(ma\((?:open|high|low|close|volume),\s*\d+\))\)",
        expr,
        flags=re.IGNORECASE,
    )
    if cross_match:
        direction = cross_match.group(1).lower()
        left = evaluate_operand(df, cross_match.group(2))
        right = evaluate_operand(df, cross_match.group(3))
        if direction == "up":
            return ((left > right) & (left.shift(1) <= right.shift(1))).fillna(False)
        return ((left < right) & (left.shift(1) >= right.shift(1))).fillna(False)

    macd_match = re.fullmatch(r"macd_cross_(up|down)\(close\)", expr, flags=re.IGNORECASE)
    if macd_match:
        direction = macd_match.group(1).lower()
        diff, dea = calculate_macd(pd.to_numeric(df["close"], errors="coerce"))
        if direction == "up":
            return ((diff > dea) & (diff.shift(1) <= dea.shift(1))).fillna(False)
        return ((diff < dea) & (diff.shift(1) >= dea.shift(1))).fillna(False)

    comparison = _compile_comparison(df, expr)
    if comparison is not None:
        return comparison.fillna(False)

    raise SignalCompileError(f"Unsupported DSL expression: {expression}")


def compile_conditions(df: pd.DataFrame, expressions: list[str], logic: str = "AND") -> pd.Series:
    if not expressions:
        return pd.Series(False, index=df.index)
    compiled = [compile_expression(df, expression) for expression in expressions]
    result = compiled[0].copy()
    for series in compiled[1:]:
        if logic.upper() == "OR":
            result = result | series
        else:
            result = result & series
    return result.fillna(False)


def calculate_macd(close: pd.Series) -> tuple[pd.Series, pd.Series]:
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    diff = ema12 - ema26
    dea = diff.ewm(span=9, adjust=False).mean()
    return diff, dea


def calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, pd.NA)
    return 100 - (100 / (1 + rs))


def _compile_comparison(df: pd.DataFrame, expression: str) -> pd.Series | None:
    ma_multiple_match = re.fullmatch(
        r"(open|high|low|close|volume)\s*([<>]=?)\s*ma\((open|high|low|close|volume),\s*(\d+)\)\s*\*\s*([0-9]+(?:\.[0-9]+)?)",
        expression,
        flags=re.IGNORECASE,
    )
    if ma_multiple_match:
        left = evaluate_operand(df, ma_multiple_match.group(1))
        right = evaluate_operand(df, f"ma({ma_multiple_match.group(3)}, {ma_multiple_match.group(4)})")
        right = right * float(ma_multiple_match.group(5))
        return _compare(left, right, ma_multiple_match.group(2))

    simple_match = re.fullmatch(
        r"(rsi\(close,\s*\d+\)|ma\((?:open|high|low|close|volume),\s*\d+\)|open|high|low|close|volume)\s*([<>]=?)\s*([0-9]+(?:\.[0-9]+)?|ma\((?:open|high|low|close|volume),\s*\d+\)|open|high|low|close|volume)",
        expression,
        flags=re.IGNORECASE,
    )
    if not simple_match:
        return None

    left = evaluate_operand(df, simple_match.group(1))
    operator = simple_match.group(2)
    right_token = simple_match.group(3)
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", right_token):
        right = float(right_token)
    else:
        right = evaluate_operand(df, right_token)
    return _compare(left, right, operator)


def _compare(left: pd.Series, right, operator: str) -> pd.Series:
    if operator == ">":
        return left > right
    if operator == ">=":
        return left >= right
    if operator == "<":
        return left < right
    if operator == "<=":
        return left <= right
    raise SignalCompileError(f"Unsupported comparison operator: {operator}")

