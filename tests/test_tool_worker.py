from unittest.mock import Mock

from fastapi.testclient import TestClient

import tool_worker


def test_worker_requires_authentication_before_crawling(monkeypatch):
    crawl = Mock()
    monkeypatch.setattr(tool_worker, "collect_tool_menu", crawl)
    response = TestClient(tool_worker.app).post("/internal/crawl-tool")
    assert response.status_code == 401
    crawl.assert_not_called()


def test_worker_collects_only_in_seoul(monkeypatch):
    monkeypatch.setattr(tool_worker, "authorize", lambda token: None)
    monkeypatch.setenv("VERCEL_REGION", "icn1")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    crawl = Mock(return_value={"period": "2026-12-28~2026-12-31"})
    monkeypatch.setattr(tool_worker, "collect_tool_menu", crawl)
    client = TestClient(tool_worker.app)
    assert client.post("/internal/crawl-tool").status_code == 503
    crawl.assert_not_called()

    monkeypatch.setenv("AWS_REGION", "ap-northeast-2")
    response = client.post("/internal/crawl-tool")
    assert response.status_code == 200
    assert response.headers["X-Crawl-Region"] == "icn1"
    assert response.json() == crawl.return_value
    crawl.assert_called_once()
