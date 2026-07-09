import ast
from pathlib import Path

from core.dsl.dsl_hash import compute_dsl_hash
from database.models import AnalysisReportModel, BacktestResult, Experiment, PipelineRun, StrategyScore, StrategyVersion
from tests.test_backtest_api import create_project, create_strategy_version, write_backtest_cache
from tests.test_backtest_engine import INVALID_DSL


ROOT_DIR = Path(__file__).resolve().parents[1]


def create_pipeline_experiment(client, project_id: str, raw_prompt: str | None = "MA5 cross MA20 strategy"):
    response = client.post(
        "/experiments",
        json={
            "project_id": project_id,
            "name": "Pipeline Experiment",
            "hypothesis": "Pipeline can run a complete minimum research loop",
            "source_type": "manual",
            "raw_prompt": raw_prompt,
        },
    )
    assert response.status_code == 201
    return response.json()


def prepare_cache(tmp_path, monkeypatch):
    cache_dir = tmp_path / "daily"
    write_backtest_cache(cache_dir)
    monkeypatch.setenv("AIQUANT_DATA_CACHE_DIR", str(cache_dir))


def run_pipeline_success(client, tmp_path, monkeypatch, with_strategy_version: bool = True):
    prepare_cache(tmp_path, monkeypatch)
    project = create_project(client)
    experiment = create_pipeline_experiment(client, project["id"])
    strategy_version = create_strategy_version(client, experiment["id"]) if with_strategy_version else None
    response = client.post(
        f"/experiments/{experiment['id']}/run-pipeline",
        json={
            "strategy_version_id": strategy_version["id"] if strategy_version else None,
            "symbols": ["000001"],
            "start_date": "2023-01-02",
            "end_date": "2023-03-31",
            "initial_cash": 1000000,
            "force_refresh": False,
        },
    )
    return response, experiment, strategy_version


def test_pipeline_run_with_existing_strategy_version(client, tmp_path, monkeypatch):
    response, experiment, strategy_version = run_pipeline_success(client, tmp_path, monkeypatch)

    assert response.status_code == 200
    payload = response.json()
    assert payload["experiment_id"] == experiment["id"]
    assert payload["strategy_version_id"] == strategy_version["id"]
    assert payload["backtest_result_id"]
    assert payload["score_id"]
    assert payload["analysis_report_id"]
    assert payload["final_status"] == "analyzed"
    assert payload["errors"] == []


def test_pipeline_run_creates_draft_dsl_when_no_strategy_version(client, db_session, tmp_path, monkeypatch):
    response, experiment, _ = run_pipeline_success(client, tmp_path, monkeypatch, with_strategy_version=False)

    assert response.status_code == 200
    payload = response.json()
    assert payload["final_status"] == "analyzed"
    assert payload["strategy_version_id"]
    strategy_version = db_session.get(StrategyVersion, payload["strategy_version_id"])
    assert strategy_version is not None
    assert strategy_version.validation_status == "valid"


def test_pipeline_fails_when_no_raw_prompt_and_no_strategy(client, db_session, tmp_path, monkeypatch):
    prepare_cache(tmp_path, monkeypatch)
    project = create_project(client)
    experiment = create_pipeline_experiment(client, project["id"], raw_prompt=None)

    response = client.post(
        f"/experiments/{experiment['id']}/run-pipeline",
        json={
            "symbols": ["000001"],
            "start_date": "2023-01-02",
            "end_date": "2023-03-31",
            "initial_cash": 1000000,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["final_status"] == "failed"
    assert payload["errors"]
    db_session.expire_all()
    stored = db_session.get(Experiment, experiment["id"])
    assert stored.status == "failed"


def test_pipeline_rejects_invalid_dsl(client, db_session, tmp_path, monkeypatch):
    prepare_cache(tmp_path, monkeypatch)
    project = create_project(client)
    experiment = create_pipeline_experiment(client, project["id"])
    invalid_yaml = INVALID_DSL.read_text(encoding="utf-8")
    strategy_version = StrategyVersion(
        experiment_id=experiment["id"],
        version=1,
        dsl_yaml=invalid_yaml,
        dsl_hash=compute_dsl_hash(invalid_yaml),
        validation_status="invalid",
    )
    db_session.add(strategy_version)
    db_session.commit()
    db_session.refresh(strategy_version)

    response = client.post(
        f"/experiments/{experiment['id']}/run-pipeline",
        json={
            "strategy_version_id": strategy_version.id,
            "symbols": ["000001"],
            "start_date": "2023-01-02",
            "end_date": "2023-03-31",
            "initial_cash": 1000000,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["final_status"] == "failed"
    assert payload["backtest_result_id"] is None
    assert any("tomorrow" in error for error in payload["errors"])


def test_pipeline_creates_backtest_result(client, db_session, tmp_path, monkeypatch):
    response, _, _ = run_pipeline_success(client, tmp_path, monkeypatch)
    result_id = response.json()["backtest_result_id"]

    result = db_session.get(BacktestResult, result_id)
    assert result is not None
    assert result.trade_count >= 1


def test_pipeline_creates_score(client, db_session, tmp_path, monkeypatch):
    response, _, _ = run_pipeline_success(client, tmp_path, monkeypatch)
    score_id = response.json()["score_id"]

    score = db_session.get(StrategyScore, score_id)
    assert score is not None
    assert 0 <= score.total_score <= 100


def test_pipeline_creates_analysis_report(client, db_session, tmp_path, monkeypatch):
    response, _, _ = run_pipeline_success(client, tmp_path, monkeypatch)
    report_id = response.json()["analysis_report_id"]

    report = db_session.get(AnalysisReportModel, report_id)
    assert report is not None
    assert report.report_json


def test_pipeline_updates_experiment_status_to_analyzed(client, db_session, tmp_path, monkeypatch):
    response, experiment, _ = run_pipeline_success(client, tmp_path, monkeypatch)

    assert response.json()["final_status"] == "analyzed"
    db_session.expire_all()
    stored = db_session.get(Experiment, experiment["id"])
    assert stored.status == "analyzed"


def test_pipeline_logs_all_major_steps(client, tmp_path, monkeypatch):
    response, _, _ = run_pipeline_success(client, tmp_path, monkeypatch)

    steps = [item["step"] for item in response.json()["logs"]]
    for expected in (
        "pipeline_started",
        "dsl_loaded",
        "dsl_validation_started",
        "dsl_validation_completed",
        "backtest_started",
        "backtest_completed",
        "analysis_started",
        "analysis_completed",
        "pipeline_completed",
    ):
        assert expected in steps


def test_pipeline_run_record_saved(client, db_session, tmp_path, monkeypatch):
    response, _, _ = run_pipeline_success(client, tmp_path, monkeypatch)
    pipeline_run_id = response.json()["pipeline_run_id"]

    run = db_session.get(PipelineRun, pipeline_run_id)
    assert run is not None
    assert run.status == "completed"
    assert run.backtest_result_id == response.json()["backtest_result_id"]
    assert run.score_id == response.json()["score_id"]
    assert run.analysis_report_id == response.json()["analysis_report_id"]


def test_pipeline_summary_api(client, tmp_path, monkeypatch):
    response, experiment, _ = run_pipeline_success(client, tmp_path, monkeypatch)

    summary = client.get(f"/experiments/{experiment['id']}/pipeline-summary")

    assert summary.status_code == 200
    payload = summary.json()
    assert payload["experiment"]["id"] == experiment["id"]
    assert payload["experiment"]["status"] == "analyzed"
    assert payload["latest_strategy_version"]["id"] == response.json()["strategy_version_id"]
    assert payload["latest_backtest_result"]["id"] == response.json()["backtest_result_id"]
    assert payload["latest_score"]["id"] == response.json()["score_id"]
    assert payload["latest_analysis_report"]["id"] == response.json()["analysis_report_id"]
    assert payload["logs"]


def test_pipeline_does_not_call_ai_api():
    checked_files = [
        ROOT_DIR / "backend" / "app" / "services" / "pipeline_service.py",
        ROOT_DIR / "backend" / "app" / "services" / "experiment_service.py",
        ROOT_DIR / "core" / "dsl" / "dsl_draft_generator.py",
    ]
    forbidden = ("openai", "anthropic", "google.generativeai", "langchain", "autogen")
    for path in checked_files:
        source = path.read_text(encoding="utf-8").lower()
        assert not any(token in source for token in forbidden)


def test_pipeline_does_not_use_eval_exec():
    forbidden_calls = {"eval", "exec", "compile"}
    for path in ROOT_DIR.rglob("*.py"):
        if ".venv" in path.parts or "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in forbidden_calls, f"{path} calls {node.func.id}"

