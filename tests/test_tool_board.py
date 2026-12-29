from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tool_menu import find_tool_post


BOARD = "https://garden5tool.com/home/m_board.php?ps_db=b11"


def listing(rows, next_page=False):
    html = '<table id="tb_board_list">'
    for num, title, posted in rows:
        html += (
            f'<tr><td class="tb_subject"><a href="m_view.php?ps_db=b11&ps_boid={num}">'
            f'{title}</a></td><td class="tb_data">{posted}</td></tr>'
        )
    html += "</table>"
    if next_page:
        html += """<div onclick="location.href='/home/m_board.php?ps_db=b11&ps_page=&&ps_page=2'">2</div>"""
    return SimpleNamespace(url=BOARD, content=html.encode("cp949"), raise_for_status=lambda: None)


def test_new_menu_supersedes_pinned_menu_even_on_another_page():
    session = Mock()
    pinned = (79, "공용식당 식단표(2026.12.28. ~ 2026.12.31.)", "2024-01-02")
    session.get.side_effect = [
        listing([pinned, (200, "신년 행사", "2027-01-05")], next_page=True),
        listing([pinned, (181, "공용식당 식단표(2027.1.4. ~ 2027.1.8.)", "2027-01-02")]),
    ]
    assert find_tool_post(session, BOARD) == ("181", "https://garden5tool.com/home/m_view.php?ps_db=b11&ps_boid=181")
    assert [call.args[0] for call in session.get.call_args_list] == [BOARD, BOARD + "&ps_page=2"]


def test_no_menu_does_not_fall_back_to_hardcoded_notice():
    session = Mock()
    session.get.return_value = listing([(79, "시설 점검 안내", "2026-12-28")])
    with pytest.raises(ValueError, match="식단표"):
        find_tool_post(session, BOARD)
