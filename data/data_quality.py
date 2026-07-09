from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from data.data_schema import STANDARD_COLUMNS


@dataclass(frozen=True)
class DataQualityResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    row_count: int = 0
    start_date: str = ""
    end_date: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "row_count": self.row_count,
            "start_date": self.start_date,
            "end_date": self.end_date,
        }


def check_daily_bars_quality(df: pd.DataFrame) -> DataQualityResult:
    errors: list[str] = []
    warnings: list[str] = []

    if df is None or df.empty:
        return DataQualityResult(valid=False, errors=["daily bars data is empty"], row_count=0)

    missing_columns = [column for column in STANDARD_COLUMNS if column not in df.columns]
    if missing_columns:
        return DataQualityResult(
            valid=False,
            errors=[f"missing required columns: {', '.join(missing_columns)}"],
            row_count=len(df),
        )

    working_dates = pd.to_datetime(df["date"], errors="coerce")
    if working_dates.isna().any():
        errors.append("date contains empty or invalid values")

    for column in ("open", "high", "low", "close"):
        if df[column].isna().any():
            warnings.append(f"{column} contains missing values")

    if (pd.to_numeric(df["close"], errors="coerce") <= 0).any():
        errors.append("close must be greater than 0")

    if (pd.to_numeric(df["high"], errors="coerce") < pd.to_numeric(df["low"], errors="coerce")).any():
        errors.append("high must be greater than or equal to low")

    if working_dates.duplicated().any():
        warnings.append("date contains duplicated values")

    if not working_dates.is_monotonic_increasing:
        warnings.append("date is not sorted; rows were sorted ascending")
        df.sort_values("date", inplace=True, ignore_index=True)
        working_dates = pd.to_datetime(df["date"], errors="coerce")

    valid_dates = working_dates.dropna()
    start_date = valid_dates.min().strftime("%Y-%m-%d") if not valid_dates.empty else ""
    end_date = valid_dates.max().strftime("%Y-%m-%d") if not valid_dates.empty else ""

    return DataQualityResult(
        valid=not errors,
        errors=errors,
        warnings=warnings,
        row_count=len(df),
        start_date=start_date,
        end_date=end_date,
    )

