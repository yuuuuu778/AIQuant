from database.models import AnalysisReportModel, Experiment, StrategyScore
from tests.test_backtest_api import run_backtest_api


def run_analysis_api(client, tmp_path, monkeypatch):
    backtest_response, experiment, strategy_version = run_backtest_api(client, tmp_path, monkeypatch)
    assert backtest_response.status_code == 201
    backtest_result_id = backtest_response.json()["backtest_result_id"]
    response = client.post("/analysis/run", json={"backtest_result_id": backtest_result_id})
    return response, experiment, strategy_version, backtest_result_id


def test_analysis_run_api(client, tmp_path, monkeypatch):
    response, _, _, _ = run_analysis_api(client, tmp_path, monkeypatch)

    assert response.status_code == 201
    payload = response.json()
    assert payload["score_id"]
    assert payload["analysis_report_id"]
    assert "total_score" in payload["score"]
    assert "summary" in payload["report"]
    assert "研究辅助" in payload["report"]["conclusion"]
    assert "不构成投资建议" in payload["report"]["conclusion"]


def test_analysis_report_saved_to_db(client, db_session, tmp_path, monkeypatch):
    response, _, _, _ = run_analysis_api(client, tmp_path, monkeypatch)
    report_id = response.json()["analysis_report_id"]

    report = db_session.get(AnalysisReportModel, report_id)
    assert report is not None
    assert report.summary
    assert report.recommendation in {"continue_research", "optimize", "archive", "paper_trade_candidate"}


def test_strategy_score_saved_to_db(client, db_session, tmp_path, monkeypatch):
    response, _, _, _ = run_analysis_api(client, tmp_path, monkeypatch)
    score_id = response.json()["score_id"]

    score = db_session.get(StrategyScore, score_id)
    assert score is not None
    assert 0 <= score.total_score <= 100
    assert score.score_detail_json


def test_experiment_status_changes_to_analyzed(client, db_session, tmp_path, monkeypatch):
    response, experiment, _, _ = run_analysis_api(client, tmp_path, monkeypatch)

    assert response.status_code == 201
    db_session.expire_all()
    stored = db_session.get(Experiment, experiment["id"])
    assert stored.status == "analyzed"


def test_analysis_logs_written(client, tmp_path, monkeypatch):
    response, experiment, _, _ = run_analysis_api(client, tmp_path, monkeypatch)

    assert response.status_code == 201
    logs = client.get(f"/experiments/{experiment['id']}/logs").json()
    steps = [item["step"] for item in logs]
    assert "analysis_started" in steps
    assert "analysis_completed" in steps


def test_get_analysis_report_api(client, tmp_path, monkeypatch):
    response, _, _, _ = run_analysis_api(client, tmp_path, monkeypatch)
    report_id = response.json()["analysis_report_id"]

    detail = client.get(f"/analysis/reports/{report_id}")

    assert detail.status_code == 200
    payload = detail.json()
    assert payload["id"] == report_id
    assert payload["summary"]
    assert isinstance(payload["strengths"], list)


def test_experiment_analysis_and_scores_list_api(client, tmp_path, monkeypatch):
    response, experiment, _, _ = run_analysis_api(client, tmp_path, monkeypatch)

    reports = client.get(f"/experiments/{experiment['id']}/analysis")
    scores = client.get(f"/experiments/{experiment['id']}/scores")

    assert reports.status_code == 200
    assert scores.status_code == 200
    assert len(reports.json()) == 1
    assert len(scores.json()) == 1
    assert reports.json()[0]["id"] == response.json()["analysis_report_id"]
    assert scores.json()[0]["id"] == response.json()["score_id"]
