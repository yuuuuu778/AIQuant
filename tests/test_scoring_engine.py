from pathlib import Path

from analysis.analyst import choose_recommendation, generate_analysis_report
from analysis.scoring_engine import score_strategy


ROOT_DIR = Path(__file__).resolve().parents[1]
EXAMPLE_DSL = ROOT_DIR / "core" / "dsl" / "examples" / "basic_ma_volume_strategy.yaml"


def metrics(**overrides):
    base = {
        "total_return": 0.2,
        "annual_return": 0.25,
        "max_drawdown": -0.05,
        "win_rate": 0.6,
        "trade_count": 30,
        "profit_factor": 1.8,
        "avg_win": 1000,
        "avg_loss": -500,
        "final_equity": 1_200_000,
        "benchmark_return": 0.1,
        "start_date": "2023-01-01",
        "end_date": "2023-12-31",
    }
    base.update(overrides)
    return base


def equity_curve(days: int = 252):
    return [{"date": f"2023-01-{(i % 28) + 1:02d}", "total_equity": 1_000_000 + i * 100} for i in range(days)]


def trades(count: int = 30, pnl: float = 1000):
    return [{"pnl": pnl, "return_pct": 0.02} for _ in range(count)]


def test_scoring_engine_high_return_low_drawdown():
    result = score_strategy(metrics(), trades(), equity_curve(), EXAMPLE_DSL.read_text(encoding="utf-8"))

    assert result.total_score >= 70
    assert result.sub_scores["return_score"] >= 70
    assert result.sub_scores["risk_score"] >= 90


def test_scoring_engine_low_return_high_drawdown():
    result = score_strategy(
        metrics(total_return=-0.2, annual_return=-0.15, max_drawdown=-0.45, benchmark_return=0.1, win_rate=0.25, profit_factor=0.5),
        trades(20, pnl=-1000),
        equity_curve(),
        EXAMPLE_DSL.read_text(encoding="utf-8"),
    )

    assert result.total_score < 50
    assert result.sub_scores["return_score"] < 30
    assert result.sub_scores["risk_score"] < 40


def test_scoring_engine_penalizes_low_trade_count():
    result = score_strategy(
        metrics(trade_count=1),
        trades(1),
        equity_curve(),
        EXAMPLE_DSL.read_text(encoding="utf-8"),
    )

    assert result.sub_scores["confidence_score"] < 60
    assert any("交易次数少于 5" in warning for warning in result.warnings)


def test_scoring_engine_total_score_range():
    result = score_strategy(metrics(), trades(), equity_curve(), EXAMPLE_DSL.read_text(encoding="utf-8"))

    assert 0 <= result.total_score <= 100
    assert all(0 <= value <= 100 for value in result.sub_scores.values())


def test_analyst_generates_summary():
    score = score_strategy(metrics(), trades(), equity_curve(), EXAMPLE_DSL.read_text(encoding="utf-8"))
    report = generate_analysis_report(metrics(), trades(), equity_curve(), score, EXAMPLE_DSL.read_text(encoding="utf-8"))

    assert "总收益" in report.summary
    assert "综合评分" in report.summary
    assert "研究辅助" in report.conclusion
    assert "不构成投资建议" in report.conclusion
    assert report.strengths
    assert report.risk_analysis


def test_analyst_recommendation_archive():
    assert choose_recommendation(total_score=40, max_drawdown_abs=0.1, trade_count=20) == "archive"


def test_analyst_recommendation_continue_research():
    assert choose_recommendation(total_score=75, max_drawdown_abs=0.1, trade_count=20) == "continue_research"


def test_analyst_no_paper_trade_when_trade_count_too_low():
    assert choose_recommendation(total_score=90, max_drawdown_abs=0.05, trade_count=4) == "continue_research"
