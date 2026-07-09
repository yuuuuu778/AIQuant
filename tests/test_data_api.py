from pathlib import Path

from data.data_service import build_cache_path
from database.models import DataFetchLog


FIXTURE = Path(__file__).parent / "fixtures" / "sample_daily_000001.csv"


def test_data_daily_api_returns_unified_structure(client, tmp_path, monkeypatch):
    cache_dir = tmp_path / "daily"
    cache_dir.mkdir()
    cache_path = build_cache_path(cache_dir, "000001", "2023-01-01", "2023-01-31", "qfq")
    cache_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("AIQUANT_DATA_CACHE_DIR", str(cache_dir))

    response = client.get(
        "/data/daily",
        params={
            "symbol": "SZ000001",
            "start_date": "2023-01-01",
            "end_date": "2023-01-31",
            "adjust": "qfq",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "000001"
    assert payload["adjust"] == "qfq"
    assert payload["source"] == "cache"
    assert payload["cache_hit"] is True
    assert payload["quality"]["valid"] is True
    assert payload["quality"]["row_count"] == 5
    assert len(payload["data"]) == 5
    assert payload["data"][0]["date"] == "2023-01-03"
    assert "open" in payload["data"][0]
    assert "amount" in payload["data"][0]


def test_data_daily_api_writes_fetch_log(client, db_session, tmp_path, monkeypatch):
    cache_dir = tmp_path / "daily"
    cache_dir.mkdir()
    cache_path = build_cache_path(cache_dir, "000001", "2023-01-01", "2023-01-31", "qfq")
    cache_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("AIQUANT_DATA_CACHE_DIR", str(cache_dir))

    response = client.get(
        "/data/daily",
        params={
            "symbol": "000001.SZ",
            "start_date": "2023-01-01",
            "end_date": "2023-01-31",
            "adjust": "qfq",
        },
    )

    assert response.status_code == 200
    logs = db_session.query(DataFetchLog).all()
    assert len(logs) == 1
    assert logs[0].symbol == "000001"
    assert logs[0].source == "cache"
    assert logs[0].cache_hit is True
    assert logs[0].status == "success"


def test_data_cache_status_api_returns_cache_metadata(client, tmp_path, monkeypatch):
    cache_dir = tmp_path / "daily"
    cache_dir.mkdir()
    cache_path = build_cache_path(cache_dir, "000001", "2023-01-01", "2023-01-31", "qfq")
    cache_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("AIQUANT_DATA_CACHE_DIR", str(cache_dir))

    response = client.get("/data/cache/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["cache_dir"] == str(cache_dir)
    assert payload["file_count"] == 1
    assert payload["total_size_bytes"] > 0
