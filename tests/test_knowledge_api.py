from knowledge import knowledge_engine
from tests.test_analysis_api import run_analysis_api
from tests.test_pipeline_api import run_pipeline_success


def extract_knowledge_api(client, tmp_path, monkeypatch):
    analysis_response, experiment, _, _ = run_analysis_api(client, tmp_path, monkeypatch)
    assert analysis_response.status_code == 201
    response = client.post("/knowledge/extract", json={"experiment_id": experiment["id"]})
    return response, experiment


def test_knowledge_extract_api(client, tmp_path, monkeypatch):
    response, experiment = extract_knowledge_api(client, tmp_path, monkeypatch)

    assert response.status_code == 201
    payload = response.json()
    assert payload["experiment_id"] == experiment["id"]
    assert payload["dna_count"] > 0
    assert payload["knowledge_count"] > 0


def test_knowledge_nodes_query_api(client, tmp_path, monkeypatch):
    response, experiment = extract_knowledge_api(client, tmp_path, monkeypatch)
    node_type = response.json()["knowledge_nodes"][0]["type"]

    listing = client.get(f"/knowledge/nodes?experiment_id={experiment['id']}&type={node_type}")

    assert listing.status_code == 200
    assert listing.json()
    assert all(node["source_experiment_id"] == experiment["id"] for node in listing.json())


def test_knowledge_dna_query_api(client, tmp_path, monkeypatch):
    response, experiment = extract_knowledge_api(client, tmp_path, monkeypatch)
    factor = response.json()["dna_items"][0]["factor"]

    listing = client.get(f"/knowledge/dna?experiment_id={experiment['id']}&factor={factor}")

    assert listing.status_code == 200
    assert listing.json()
    assert all(item["experiment_id"] == experiment["id"] for item in listing.json())


def test_experiment_knowledge_api(client, tmp_path, monkeypatch):
    _, experiment = extract_knowledge_api(client, tmp_path, monkeypatch)

    detail = client.get(f"/experiments/{experiment['id']}/knowledge")

    assert detail.status_code == 200
    payload = detail.json()
    assert payload["experiment_id"] == experiment["id"]
    assert payload["knowledge_nodes"]
    assert payload["strategy_dna"]


def test_pipeline_runs_knowledge_extraction(client, tmp_path, monkeypatch):
    response, _, _ = run_pipeline_success(client, tmp_path, monkeypatch)

    assert response.status_code == 200
    payload = response.json()
    assert payload["final_status"] == "analyzed"
    assert payload["knowledge_count"] > 0
    assert payload["dna_count"] > 0
    steps = [log["step"] for log in payload["logs"]]
    assert "knowledge_extraction_started" in steps
    assert "knowledge_extraction_completed" in steps


def test_pipeline_does_not_fail_if_knowledge_extraction_warning(client, tmp_path, monkeypatch):
    def fail_knowledge(*args, **kwargs):
        raise RuntimeError("synthetic knowledge failure")

    monkeypatch.setattr(knowledge_engine, "generate_knowledge_for_experiment", fail_knowledge)

    response, _, _ = run_pipeline_success(client, tmp_path, monkeypatch)

    assert response.status_code == 200
    payload = response.json()
    assert payload["final_status"] == "analyzed"
    assert payload["knowledge_count"] == 0
    assert payload["dna_count"] == 0
    assert payload["knowledge_warnings"]
    assert any("synthetic knowledge failure" in warning for warning in payload["knowledge_warnings"])

