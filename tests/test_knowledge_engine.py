import json
from pathlib import Path

from database.models import AnalysisReportModel, BacktestResult, KnowledgeNode, StrategyScore
from knowledge.dna_extractor import extract_strategy_dna
from knowledge.knowledge_engine import generate_knowledge_for_experiment
from tests.test_analysis_api import run_analysis_api


ROOT_DIR = Path(__file__).resolve().parents[1]
MA_VOLUME_DSL = ROOT_DIR / "core" / "dsl" / "examples" / "basic_ma_volume_strategy.yaml"
MACD_DSL = ROOT_DIR / "core" / "dsl" / "examples" / "macd_cross_strategy.yaml"


def prepare_analysis_context(client, db_session, tmp_path, monkeypatch):
    response, experiment, strategy_version, backtest_result_id = run_analysis_api(client, tmp_path, monkeypatch)
    assert response.status_code == 201
    payload = response.json()
    score = db_session.get(StrategyScore, payload["score_id"])
    report = db_session.get(AnalysisReportModel, payload["analysis_report_id"])
    backtest = db_session.get(BacktestResult, backtest_result_id)
    assert score is not None
    assert report is not None
    assert backtest is not None
    return experiment, strategy_version, backtest, score, report


def set_analysis_profile(
    db_session,
    backtest,
    score,
    report,
    total_score: float,
    recommendation: str,
    max_drawdown: float = -0.08,
    trade_count: int = 10,
    risk_score: float = 80,
    confidence_score: float = 75,
    suggestions: list[str] | None = None,
):
    metrics = json.loads(backtest.metrics_json)
    metrics.update(
        {
            "total_return": 0.25,
            "annual_return": 0.22,
            "max_drawdown": max_drawdown,
            "trade_count": trade_count,
        }
    )
    backtest.metrics_json = json.dumps(metrics, ensure_ascii=False)
    backtest.max_drawdown = max_drawdown
    backtest.trade_count = trade_count

    score.total_score = total_score
    score.risk_score = risk_score
    score.confidence_score = confidence_score
    score_detail = json.loads(score.score_detail_json)
    score_detail["total_score"] = total_score
    score_detail.setdefault("sub_scores", {})
    score_detail["sub_scores"]["risk_score"] = risk_score
    score_detail["sub_scores"]["confidence_score"] = confidence_score
    score.score_detail_json = json.dumps(score_detail, ensure_ascii=False)

    report.recommendation = recommendation
    report_payload = json.loads(report.report_json)
    report_payload["recommendation"] = recommendation
    report_payload["improvement_suggestions"] = suggestions or ["扩大样本区间继续验证"]
    report.report_json = json.dumps(report_payload, ensure_ascii=False)
    report.improvement_suggestions = json.dumps(report_payload["improvement_suggestions"], ensure_ascii=False)
    db_session.commit()


def test_dna_extractor_from_ma_volume_dsl():
    result = extract_strategy_dna(MA_VOLUME_DSL.read_text(encoding="utf-8"))
    factors = {item.factor for item in result.dna_items}

    assert "ma_cross" in factors
    assert "volume_breakout" in factors
    assert "risk_exit" in factors
    assert "stop_loss" in factors
    assert "take_profit" in factors
    assert "t_plus_1" in factors


def test_dna_extractor_from_macd_dsl():
    result = extract_strategy_dna(MACD_DSL.read_text(encoding="utf-8"))
    factors = {item.factor for item in result.dna_items}

    assert "macd_cross" in factors
    assert "macd" in factors
    assert "risk_exit" in factors


def test_knowledge_engine_generates_success_pattern(client, db_session, tmp_path, monkeypatch):
    experiment, _, backtest, score, report = prepare_analysis_context(client, db_session, tmp_path, monkeypatch)
    set_analysis_profile(db_session, backtest, score, report, total_score=86, recommendation="continue_research")

    result = generate_knowledge_for_experiment(db_session, experiment["id"])

    assert any(node["type"] == "success_pattern" for node in result.knowledge_nodes)


def test_knowledge_engine_generates_failure_pattern(client, db_session, tmp_path, monkeypatch):
    experiment, _, backtest, score, report = prepare_analysis_context(client, db_session, tmp_path, monkeypatch)
    set_analysis_profile(db_session, backtest, score, report, total_score=42, recommendation="archive")

    result = generate_knowledge_for_experiment(db_session, experiment["id"])

    assert any(node["type"] == "failure_pattern" for node in result.knowledge_nodes)


def test_knowledge_engine_generates_risk_warning(client, db_session, tmp_path, monkeypatch):
    experiment, _, backtest, score, report = prepare_analysis_context(client, db_session, tmp_path, monkeypatch)
    set_analysis_profile(
        db_session,
        backtest,
        score,
        report,
        total_score=62,
        recommendation="optimize",
        max_drawdown=-0.25,
        risk_score=45,
    )

    result = generate_knowledge_for_experiment(db_session, experiment["id"])

    assert any(node["type"] == "risk_warning" and node["title"] == "回撤风险较高" for node in result.knowledge_nodes)


def test_knowledge_engine_generates_low_sample_warning(client, db_session, tmp_path, monkeypatch):
    experiment, _, backtest, score, report = prepare_analysis_context(client, db_session, tmp_path, monkeypatch)
    set_analysis_profile(
        db_session,
        backtest,
        score,
        report,
        total_score=65,
        recommendation="optimize",
        trade_count=2,
        confidence_score=40,
    )

    result = generate_knowledge_for_experiment(db_session, experiment["id"])

    assert any(node["type"] == "risk_warning" and node["title"] == "样本数量不足" for node in result.knowledge_nodes)


def test_knowledge_engine_generates_improvement_suggestions(client, db_session, tmp_path, monkeypatch):
    experiment, _, backtest, score, report = prepare_analysis_context(client, db_session, tmp_path, monkeypatch)
    set_analysis_profile(
        db_session,
        backtest,
        score,
        report,
        total_score=60,
        recommendation="optimize",
        suggestions=["加入市场状态过滤", "延长回测区间"],
    )

    result = generate_knowledge_for_experiment(db_session, experiment["id"])
    suggestions = [node for node in result.knowledge_nodes if node["type"] == "improvement_suggestion"]

    assert len(suggestions) == 2
    assert any(node["content"] == "加入市场状态过滤" for node in suggestions)


def test_knowledge_engine_avoids_duplicate_nodes(client, db_session, tmp_path, monkeypatch):
    experiment, _, backtest, score, report = prepare_analysis_context(client, db_session, tmp_path, monkeypatch)
    set_analysis_profile(db_session, backtest, score, report, total_score=86, recommendation="continue_research")

    first = generate_knowledge_for_experiment(db_session, experiment["id"])
    second = generate_knowledge_for_experiment(db_session, experiment["id"])
    stored_count = db_session.query(KnowledgeNode).filter(KnowledgeNode.source_experiment_id == experiment["id"]).count()

    assert first.knowledge_count > 0
    assert second.knowledge_count == 0
    assert stored_count == first.knowledge_count
