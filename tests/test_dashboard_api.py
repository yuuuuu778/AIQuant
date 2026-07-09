from tests.test_pipeline_api import run_pipeline_success


def test_dashboard_summary_empty(client):
    response = client.get("/dashboard/summary")

    assert response.status_code == 200
    payload = response.json()
    assert payload["project_count"] == 0
    assert payload["experiment_count"] == 0
    assert payload["knowledge_count"] == 0
    assert payload["dna_count"] == 0
    assert payload["latest_experiments"] == []
    assert payload["latest_pipeline_runs"] == []
    assert payload["best_scores"] == []
    assert "draft" in payload["status_counts"]


def test_dashboard_summary_after_pipeline(client, tmp_path, monkeypatch):
    pipeline_response, experiment, _ = run_pipeline_success(client, tmp_path, monkeypatch)
    assert pipeline_response.status_code == 200

    response = client.get("/dashboard/summary")

    assert response.status_code == 200
    payload = response.json()
    assert payload["project_count"] == 1
    assert payload["experiment_count"] == 1
    assert payload["status_counts"]["analyzed"] == 1
    assert payload["knowledge_count"] > 0
    assert payload["dna_count"] > 0
    assert payload["latest_experiments"][0]["id"] == experiment["id"]
    assert payload["latest_pipeline_runs"][0]["id"] == pipeline_response.json()["pipeline_run_id"]
    assert payload["best_scores"][0]["id"] == pipeline_response.json()["score_id"]

