"""main.py 신선도 판정(_is_fresh) 및 /meal, /meal/refresh 데이터 서빙 테스트.

크롤링은 GitHub Actions 크론이 전담하므로(main.py는 크롤링하지 않음),
서버는 menu.json 읽기 + 신선도 플래그만 검증한다.
"""

from datetime import date, timedelta

from fastapi.testclient import TestClient

import main


TODAY = date(2026, 10, 16)


# ------------------------------------------------------------
# _is_fresh 순수 함수 테스트 (today 주입으로 실제 값 단정)
# ------------------------------------------------------------

def test_is_fresh_today():
    assert main._is_fresh("2026-10-16", today=TODAY) is True


def test_is_fresh_eight_days_ago_is_stale():
    assert main._is_fresh("2026-10-08", today=TODAY) is False


def test_is_fresh_boundary_seven_days_is_fresh():
    assert main._is_fresh("2026-10-09", today=TODAY) is True


def test_is_fresh_invalid_format_is_not_fresh():
    assert main._is_fresh("abc", today=TODAY) is False


def test_is_fresh_none_or_missing_is_not_fresh():
    assert main._is_fresh(None, today=TODAY) is False
    assert main._is_fresh("", today=TODAY) is False


# ------------------------------------------------------------
# /meal, /meal/refresh 데이터 서빙 (크롤링 없음)
# ------------------------------------------------------------

def _write_menu(payload):
    os.makedirs(main.OUTPUT_DIR, exist_ok=True)
    with open(
        os.path.join(main.OUTPUT_DIR, "menu.json"),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(payload, f, ensure_ascii=False)


import json
import os


def test_meal_returns_data_with_freshness_flag(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "OUTPUT_DIR", str(tmp_path))
    payload = {
        "post": {"date": date.today().isoformat(), "title": "new"},
        "daily_menus": {"2026-10-16 (금)": {}},
    }
    _write_menu(payload)

    result = main.meal()

    assert "2026-10-16 (금)" in result["daily_menus"]
    assert result["is_stale"] is False


def test_meal_marks_stale_menu(monkeypatch, tmp_path):
    """게시물이 7일보다 오래되면 is_stale: true로 표시한다 (크롤링은 안 함)."""
    monkeypatch.setattr(main, "OUTPUT_DIR", str(tmp_path))
    payload = {
        "post": {"date": "2026-10-01", "title": "old"},
        "daily_menus": {"old-key": {}},
    }
    _write_menu(payload)

    result = main.meal()

    assert "old-key" in result["daily_menus"]
    assert result["is_stale"] is True


def test_meal_without_data_returns_message(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "OUTPUT_DIR", str(tmp_path))

    result = main.meal()

    assert "message" in result
    assert result["daily_menus"] == {}
    assert result["is_stale"] is True


def test_meal_refresh_returns_current_data(monkeypatch, tmp_path):
    """/meal/refresh는 현재 저장된 데이터를 그대로 반환한다 (크롤링 없음)."""
    monkeypatch.setattr(main, "OUTPUT_DIR", str(tmp_path))
    payload = {
        "post": {"date": date.today().isoformat(), "title": "new"},
        "daily_menus": {"2026-10-16 (금)": {}},
    }
    _write_menu(payload)

    result = main.meal_refresh()

    assert result["refreshed"] is True
    assert "2026-10-16 (금)" in result["data"]["daily_menus"]


def test_meal_refresh_without_data(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "OUTPUT_DIR", str(tmp_path))

    result = main.meal_refresh()

    assert result["refreshed"] is False
    assert "error" in result
    assert "data" not in result


# ------------------------------------------------------------
# FastAPI 라우트 레벨 테스트 (TestClient)
# ------------------------------------------------------------

def test_meal_route_returns_data_with_flag(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "OUTPUT_DIR", str(tmp_path))
    payload = {
        "post": {"date": date.today().isoformat(), "title": "new"},
        "daily_menus": {"2026-10-16 (금)": {"courses": {}}},
    }
    _write_menu(payload)

    client = TestClient(main.app)
    response = client.get("/meal")

    assert response.status_code == 200
    body = response.json()
    assert "2026-10-16 (금)" in body["daily_menus"]
    assert body["is_stale"] is False


def test_meal_refresh_route_contract(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "OUTPUT_DIR", str(tmp_path))
    payload = {
        "post": {"date": date.today().isoformat(), "title": "new"},
        "daily_menus": {"2026-10-16 (금)": {"courses": {}}},
    }
    _write_menu(payload)

    client = TestClient(main.app)
    response = client.post("/meal/refresh")

    assert response.status_code == 200
    body = response.json()
    assert body["refreshed"] is True
    assert "data" in body
