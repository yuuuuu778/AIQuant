from pathlib import Path

from core.dsl.dsl_hash import compute_dsl_hash
from data.data_service import build_cache_path
from database.models import BacktestResult, Experiment, StrategyVersion
from tests.test_backtest_engine import EXAMPLE_DSL, INVALID_DSL, make_backtest_df


def create_project(client):
    response = client.post(
        "/research-projects",
        json={"name": "Backtest Project", "description": "Backtest API tests", "domain": "A_SHARE_DAILY"},
    )
    assert response.status_code == 201
    return response.json()


def create_experiment(client, project_id: str):
    response = client.post(
        "/experiments",
        json={
            "project_id": project_id,
            "name": "Backtest Experiment",
            "hypothesis": "MA volume strategy can be backtested",
            "source_type": "manual",
            "raw_prompt": "MA volume strategy",
        },
    )
    assert response.status_code == 201
    return response.json()


def create_strategy_version(client, experiment_id: str):
    response = client.post(
        f"/experiments/{experiment_id}/dsl",
        json={"dsl_yaml": EXAMPLE_DSL.read_text(encoding="utf-8")},
    )
    assert response.status_code == 201
    return response.json()


def write_backtest_cache(cache_dir: Path):
    cache_dir.mkdir(parents=True, exist_ok=True)
    df = make_backtest_df()
    cache_path = build_cache_path(cache_dir, "000001", "2023-01-02", "2023-03-31", "qfq")
    df.to_csv(cache_path, index=False, encoding="utf-8")


def run_backtest_api(client, tmp_path, monkeypatch):
    cache_dir = tmp_path / "daily"
    write_backtest_cache(cache_dir)
    monkeypatch.setenv("AIQUANT_DATA_CACHE_DIR", str(cache_dir))
    project = create_project(client)
    experiment = create_experiment(client, project["id"])
    strategy_version = create_strategy_version(client, experiment["id"])
    response = client.post(
        "/backtest/run",
        json={
            "experiment_id": experiment["id"],
            "strategy_version_id": strategy_version["id"],
            "symbols": ["000001"],
            "start_date": "2023-01-02",
            "end_date": "2023-03-31",
            "initial_cash": 1000000,
            "force_refresh": False,
        },
    )
    return response, experiment, strategy_version


def test_backtest_saves_result_to_db(client, db_session, tmp_path, monkeypatch):
    response, experiment, _ = run_backtest_api(client, tmp_path, monkeypatch)

    assert response.status_code == 201
    result_id = response.json()["backtest_result_id"]
    result = db_session.get(BacktestResult, result_id)
    assert result is not None
    assert result.experiment_id == experiment["id"]
    assert result.trade_count >= 1


def test_backtest_api_run(client, tmp_path, monkeypatch):
    response, _, _ = run_backtest_api(client, tmp_path, monkeypatch)

    assert response.status_code == 201
    payload = response.json()
    assert payload["backtest_result_id"]
    assert payload["trade_count"] >= 1
    assert payload["equity_curve_points"] > 0
    assert "total_return" in payload["metrics"]


def test_backtest_result_detail_api(client, tmp_path, monkeypatch):
    response, _, _ = run_backtest_api(client, tmp_path, monkeypatch)
    result_id = response.json()["backtest_result_id"]

    detail = client.get(f"/backtest/results/{result_id}")

    assert detail.status_code == 200
    payload = detail.json()
    assert payload["id"] == result_id
    assert payload["trades"]
    assert payload["equity_curve"]
    assert "final_equity" in payload["metrics"]


def test_experiment_backtests_list_api(client, tmp_path, monkeypatch):
    response, experiment, _ = run_backtest_api(client, tmp_path, monkeypatch)

    listing = client.get(f"/experiments/{experiment['id']}/backtests")

    assert listing.status_code == 200
    payload = listing.json()
    assert len(payload) == 1
    assert payload[0]["id"] == response.json()["backtest_result_id"]


def test_experiment_status_changes_to_backtested(client, db_session, tmp_path, monkeypatch):
    response, experiment, _ = run_backtest_api(client, tmp_path, monkeypatch)

    assert response.status_code == 201
    db_session.expire_all()
    stored = db_session.get(Experiment, experiment["id"])
    assert stored.status == "backtested"


def test_backtest_rejects_invalid_dsl(client, db_session, tmp_path, monkeypatch):
    cache_dir = tmp_path / "daily"
    write_backtest_cache(cache_dir)
    monkeypatch.setenv("AIQUANT_DATA_CACHE_DIR", str(cache_dir))
    project = create_project(client)
    experiment = create_experiment(client, project["id"])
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
        "/backtest/run",
        json={
            "experiment_id": experiment["id"],
            "strategy_version_id": strategy_version.id,
            "symbols": ["000001"],
            "start_date": "2023-01-02",
            "end_date": "2023-03-31",
            "initial_cash": 1000000,
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_BACKTEST_DSL"

