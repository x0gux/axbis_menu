"""Shared snapshot locations. Existing Works files keep their public paths."""
import json
from enum import Enum
from pathlib import Path

OUTPUT_DIR = Path(__file__).resolve().parent / "meal_output"


class Restaurant(str, Enum):
    WORKS = "b7"
    TOOL = "b11"


def menu_directory(root, restaurant):
    restaurant = Restaurant(restaurant)
    if restaurant == Restaurant.WORKS:
        return Path(root)
    return Path(root) / restaurant.value


def load_weekly_menu(root, restaurant):
    path = menu_directory(root, restaurant) / "menu.json"
    try:
        with path.open(encoding="utf-8") as stream:
            return json.load(stream)
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
        return None
