import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

import main
from croll import build_board_url
from tool_menu import parse_tool_table


def test_each_board_uses_its_own_host():
    assert build_board_url("b7") == "https://www.g5w.co.kr/home/m_board.php?ps_db=b7"
    assert build_board_url("b11") == "https://garden5tool.com/home/m_board.php?ps_db=b11"


def test_both_routes_select_saved_restaurant(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "OUTPUT_DIR", tmp_path)
    works = {"post": {"title": "웍스"}}
    today = date.today().isoformat()
    tool = {"post": {"title": "툴", "date": "2024-01-02"},
            "daily_menus": {today: {"date": today, "courses": {"중식 한식": ["잡채"]}}}}
    (tmp_path / "menu.json").write_text(json.dumps(works))
    client = TestClient(main.app)
    assert client.get("/meal?ps_db=b11").json()["daily_menus"] == {}
    assert client.post("/meal/refresh?ps_db=b11").json()["refreshed"] is False

    (tmp_path / "b11").mkdir()
    (tmp_path / "b11/menu.json").write_text(json.dumps(tool))
    assert client.get("/meal").json()["post"] == works["post"]
    assert client.get("/meal?ps_db=b7").json() == client.get("/meal").json()
    assert client.get("/meal?ps_db=b11").json() == {**tool, "is_stale": False}
    assert client.post("/meal/refresh?ps_db=b11").json()["data"] == tool
    assert client.post("/meal/refresh").json()["data"] == works


@pytest.mark.parametrize(("method", "route"), [("GET", "/meal"), ("POST", "/meal/refresh")])
def test_unknown_restaurant_is_rejected(method, route):
    assert TestClient(main.app).request(method, route, params={"ps_db": "other"}).status_code == 422


def test_tool_table_retains_lunch_dinner_and_empty_holiday():
    rows = [
        ["구분", None, "목 요 일", "금 요 일"],
        [None, None, "2026 12 31\n- -", "2027-01-01"],
        ["중\n식", "한식", "잡채\n*", ""],
        [None, None, "포기김치", ""],
        ["석\n식", "일반식", "석식 미운영", ""],
        [None, "플러스바", "샐러드", ""],
        ["Take Out", None, "샌드위치 SET", None],
    ]
    days = parse_tool_table(rows)
    assert days["2026-12-31 (목)"]["courses"] == {
        "중식 한식": ["잡채", "포기김치"], "석식": ["미운영"], "Take Out": ["샌드위치 SET"]
    }
    assert days["2027-01-01 (금)"]["courses"] == {}
    assert parse_tool_table(rows[:2]) == {}
