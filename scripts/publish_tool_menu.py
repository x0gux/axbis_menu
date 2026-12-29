"""Request a fresh crawl from Seoul and write it in the existing snapshot format."""
import os

import requests

from croll import save_result
from meal_store import OUTPUT_DIR, Restaurant, menu_directory

ENDPOINT = "https://axbis-menu.vercel.app/internal/crawl-tool"


def main():
    token = requests.get(
        os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"],
        params={"audience": ENDPOINT},
        headers={"Authorization": f"Bearer {os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']}"},
        timeout=15,
    )
    token.raise_for_status()
    response = requests.post(
        ENDPOINT, headers={"Authorization": f"Bearer {token.json()['value']}"},
        allow_redirects=False, timeout=300,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Seoul crawler returned HTTP {response.status_code}: {response.text[:300]}")
    if response.headers.get("X-Crawl-Region") != "icn1":
        raise ValueError("Seoul region missing from crawl response")
    menu = response.json()
    directory = menu_directory(OUTPUT_DIR, Restaurant.TOOL)
    directory.mkdir(parents=True, exist_ok=True)
    save_result(output_dir=directory, **menu)
    print(f"Seoul (icn1) | {menu['post']['title']} | {menu['post']['link']} | {menu['period']}")


if __name__ == "__main__":
    main()
