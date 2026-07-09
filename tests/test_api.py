from pathlib import Path

import yaml

from core.dsl.dsl_hash import compute_dsl_hash


ROOT_DIR = Path(__file__).resolve().parents[1]
EXAMPLE_DIR = ROOT_DIR / "core" / "dsl" / "examples"
EXAMPLE_DSL = EXAMPLE_DIR / "basic_ma_volume_strategy.yaml"
INVALID_FUTURE_DSL = EXAMPLE_DIR / "invalid_future_function_strategy.yaml"


def create_project(client):
    response = client.post(
        "/research-projects",
        json={
            "name": "Trend Research",
            "description": "Validate MA and volume strategy ideas",
            "domain": "A_SHARE_DAILY",
        },
    )
    assert response.status_code == 201
    return response.json()


def create_experiment(client, project_id: str):
    response = client.post(
        "/experiments",
        json={
            "project_id": project_id,
            "name": "MA Volume Sprint",
            "hypothesis": "MA cross with volume expansion may capture trend continuation",
            "source_type": "manual",
            "raw_prompt": "5日均线上穿20日均线，成交量大于20日均量1.5倍时买入，止损5%，止盈15%，最多5只股票。",
            "raw_response": "Manual prompt copy mode.",
        },
    )
    assert response.status_code == 201
    return response.json()


def load_example(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_research_project(client):
    project = create_project(client)
    assert project["name"] == "Trend Research"
    assert project["id"]


def test_create_experiment(client):
    project = create_project(client)
    experiment = create_experiment(client, project["id"])
    assert experiment["project_id"] == project["id"]
    assert experiment["status"] == "draft"


def test_save_valid_dsl(client):
    project = create_project(client)
    experiment = create_experiment(client, project["id"])
    dsl_yaml = load_example(EXAMPLE_DSL)

    response = client.post(f"/experiments/{experiment['id']}/dsl", json={"dsl_yaml": dsl_yaml})

    assert response.status_code == 201
    payload = response.json()
    assert payload["version"] == 1
    assert payload["validation_status"] == "valid"
    assert payload["dsl_hash"] == compute_dsl_hash(dsl_yaml)

    detail = client.get(f"/experiments/{experiment['id']}/dsl")
    assert detail.status_code == 200
    assert detail.json()["id"] == payload["id"]


def test_invalid_dsl_returns_clear_error(client):
    project = create_project(client)
    experiment = create_experiment(client, project["id"])
    invalid_dsl = load_example(INVALID_FUTURE_DSL)

    response = client.post(f"/experiments/{experiment['id']}/dsl", json={"dsl_yaml": invalid_dsl})

    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "INVALID_DSL"
    details = body["error"]["details"]
    assert any("tomorrow_close" in item for item in details)


def test_dsl_hash_is_stable_for_field_order_changes():
    dsl_a = load_example(EXAMPLE_DSL)
    reordered_yaml = yaml.safe_dump(yaml.safe_load(dsl_a), allow_unicode=True, sort_keys=True)
    assert compute_dsl_hash(dsl_a) == compute_dsl_hash(reordered_yaml)


def test_experiment_logs_written(client):
    project = create_project(client)
    experiment = create_experiment(client, project["id"])
    dsl_yaml = load_example(EXAMPLE_DSL)
    client.post(f"/experiments/{experiment['id']}/dsl", json={"dsl_yaml": dsl_yaml})

    response = client.get(f"/experiments/{experiment['id']}/logs")

    assert response.status_code == 200
    logs = response.json()
    steps = [item["step"] for item in logs]
    assert "experiment.create" in steps
    assert "dsl.save" in steps


def test_dsl_validate_valid_strategy(client):
    response = client.post("/dsl/validate", json={"dsl_yaml": load_example(EXAMPLE_DSL)})

    assert response.status_code == 200
    payload = response.json()
    assert payload["valid"] is True
    assert payload["errors"] == []
    assert payload["warnings"] == []
    assert payload["normalized_dsl"]["strategy"]["name"] == "MA Volume Breakout"


def test_dsl_validate_future_function_error(client):
    response = client.post("/dsl/validate", json={"dsl_yaml": load_example(INVALID_FUTURE_DSL)})

    assert response.status_code == 200
    payload = response.json()
    assert payload["valid"] is False
    assert any("tomorrow_close" in item for item in payload["errors"])

    data = yaml.safe_load(load_example(EXAMPLE_DSL))
    data["signal"]["entry"][0]["expression"] = "未来收益 > 0"
    chinese_future_yaml = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    chinese_response = client.post("/dsl/validate", json={"dsl_yaml": chinese_future_yaml})
    chinese_payload = chinese_response.json()
    assert chinese_payload["valid"] is False
    assert any("未来收益" in item for item in chinese_payload["errors"])


def test_dsl_validate_missing_filters_warning(client):
    data = yaml.safe_load(load_example(EXAMPLE_DSL))
    data["market"]["filters"] = ["exclude_suspended"]
    dsl_yaml = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)

    response = client.post("/dsl/validate", json={"dsl_yaml": dsl_yaml})

    assert response.status_code == 200
    payload = response.json()
    assert payload["valid"] is True
    assert any("exclude_st" in item for item in payload["warnings"])
    assert any("exclude_new_stock_60d" in item for item in payload["warnings"])


def test_dsl_validate_stop_loss_greater_than_take_profit_warning(client):
    data = yaml.safe_load(load_example(EXAMPLE_DSL))
    data["risk"]["stop_loss"]["value"] = 0.2
    data["risk"]["take_profit"]["value"] = 0.1
    dsl_yaml = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)

    response = client.post("/dsl/validate", json={"dsl_yaml": dsl_yaml})

    assert response.status_code == 200
    payload = response.json()
    assert payload["valid"] is True
    assert any("stop_loss" in item and "take_profit" in item for item in payload["warnings"])


def test_dsl_validate_position_over_allocated_warning(client):
    data = yaml.safe_load(load_example(EXAMPLE_DSL))
    data["position"]["size"] = 0.5
    data["position"]["max_positions"] = 3
    dsl_yaml = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)

    response = client.post("/dsl/validate", json={"dsl_yaml": dsl_yaml})

    assert response.status_code == 200
    payload = response.json()
    assert payload["valid"] is True
    assert any("total allocation" in item for item in payload["warnings"])


def test_dsl_draft_from_ma_volume_text(client):
    text = "5日均线上穿20日均线，成交量大于20日均量1.5倍时买入，止损5%，止盈15%，最多5只股票。"
    response = client.post("/dsl/draft", json={"natural_language_text": text})

    assert response.status_code == 200
    payload = response.json()
    assert payload["missing_fields"] == []
    draft = yaml.safe_load(payload["draft_dsl_yaml"])
    expressions = [item["expression"] for item in draft["signal"]["entry"]]
    assert "cross_up(ma(close, 5), ma(close, 20))" in expressions
    assert "volume > ma(volume, 20) * 1.5" in expressions
    assert draft["risk"]["stop_loss"]["value"] == 0.05
    assert draft["risk"]["take_profit"]["value"] == 0.15
    assert draft["position"]["max_positions"] == 5


def test_dsl_draft_from_macd_text(client):
    text = "MACD金叉时买入，止损5%，止盈15%，最多5只股票。"
    response = client.post("/dsl/draft", json={"natural_language_text": text})

    assert response.status_code == 200
    payload = response.json()
    draft = yaml.safe_load(payload["draft_dsl_yaml"])
    expressions = [item["expression"] for item in draft["signal"]["entry"]]
    assert "macd_cross_up(close)" in expressions
    assert "macd" in draft["factors"]


def test_experiment_draft_dsl_saves_strategy_version(client):
    project = create_project(client)
    experiment = create_experiment(client, project["id"])

    response = client.post(f"/experiments/{experiment['id']}/draft-dsl", json={})

    assert response.status_code == 201
    payload = response.json()
    assert payload["strategy_version_id"]
    assert payload["validation_result"]["valid"] is True
    assert "draft_dsl_yaml" in payload

    latest = client.get(f"/experiments/{experiment['id']}/dsl")
    assert latest.status_code == 200
    assert latest.json()["id"] == payload["strategy_version_id"]
    assert latest.json()["validation_status"] == "draft"


def test_experiment_logs_written_for_draft_dsl(client):
    project = create_project(client)
    experiment = create_experiment(client, project["id"])
    client.post(f"/experiments/{experiment['id']}/draft-dsl", json={})

    response = client.get(f"/experiments/{experiment['id']}/logs")

    assert response.status_code == 200
    steps = [item["step"] for item in response.json()]
    assert "experiment.create" in steps
    assert "dsl.draft" in steps
