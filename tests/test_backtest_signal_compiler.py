import pandas as pd
import pytest

from backtest.signal_compiler import SignalCompileError, compile_expression, evaluate_operand


def make_signal_df():
    return pd.DataFrame(
        {
            "close": [10, 9, 8, 9, 10, 11, 12, 13, 14, 15],
            "volume": [100, 100, 100, 100, 100, 300, 300, 300, 300, 300],
            "open": [10, 9, 8, 9, 10, 11, 12, 13, 14, 15],
            "high": [10, 9, 8, 9, 10, 11, 12, 13, 14, 15],
            "low": [10, 9, 8, 9, 10, 11, 12, 13, 14, 15],
        }
    )


def test_signal_compiler_ma():
    df = make_signal_df()

    ma = evaluate_operand(df, "ma(close, 3)")

    assert ma.isna().sum() == 2
    assert ma.iloc[2] == 9
    assert ma.iloc[-1] == 14


def test_signal_compiler_cross_up():
    df = make_signal_df()

    signal = compile_expression(df, "cross_up(ma(close, 2), ma(close, 4))")

    assert signal.any()
    assert signal.dtype == bool


def test_signal_compiler_volume_condition():
    df = make_signal_df()

    signal = compile_expression(df, "volume > ma(volume, 3) * 1.5")

    assert signal.iloc[5] is True or bool(signal.iloc[5]) is True


def test_signal_compiler_reject_unknown_expression():
    df = make_signal_df()

    with pytest.raises(SignalCompileError, match="Unsupported DSL expression"):
        compile_expression(df, "python_eval(close)")

