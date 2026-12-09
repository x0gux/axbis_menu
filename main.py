# pyrefly: ignore [missing-import]
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import date
import json
import os

app = FastAPI()

# 프론트엔드(브라우저)에서 백엔드 API를 직접 호출할 수 있도록 CORS 허용.
# 읽기 전용 공개 API이므로 전체 오리진을 허용한다.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "meal_output")

# menu.json의 게시물 '작성일' 기준 신선도 임계값(일).
# /meal 응답의 is_stale 플래그 산정에 사용된다. (크롤링 트리거 용도 아님)
REFRESH_DAYS = 7


@app.get("/")
def root():
    return {"message": "yeah"}


def _is_fresh(post_date_str, today=None):
    """menu.json의 게시물 작성일이 REFRESH_DAYS 이내인지 판정한다.

    - post_date_str: "2026-10-12" 형식 (menu.json의 post.date)
    - None/빈 문자열/형식 오류는 not fresh로 간주한다.
    """
    if not post_date_str:
        return False

    try:
        post_date = date.fromisoformat(str(post_date_str).strip())
    except (TypeError, ValueError):
        return False

    if today is None:
        today = date.today()

    return (today - post_date).days <= REFRESH_DAYS


def _load_weekly_menu():
    """menu.json 파일 전체(주간 메뉴)를 읽어 반환합니다."""
    json_path = os.path.join(OUTPUT_DIR, "menu.json")

    if not os.path.exists(json_path):
        return None

    try:
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


@app.post("/meal/refresh")
def meal_refresh():
    """현재 저장된 메뉴 데이터를 반환한다. (프론트 수동 갱신 버튼용)

    크롤링은 GitHub Actions 크론(.github/workflows/crawl_meal.yml)이
    전담하고, 이 엔드포인트는 데이터 서빙만 한다. 프론트는 이 호출 후
    revalidateTag로 데이터 캐시를 무효화해 최신 커밋된 데이터를
    다시 가져온다. 데이터가 없을 때만 refreshed: false를 반환한다.
    """
    result = _load_weekly_menu()

    if result:
        return {
            "refreshed": True,
            "message": "저장된 최신 메뉴 데이터를 반환했습니다.",
            "data": result,
        }

    return {
        "refreshed": False,
        "error": "메뉴 데이터가 없습니다. GitHub Actions 크롤링을 확인해 주세요.",
    }


@app.get("/meal")
def meal():
    """주간 메뉴 데이터를 반환한다.

    크롤링하지 않는다. 데이터의 신선도는 응답의 is_stale 필드로
    알려주며, 실제 갱신은 GitHub Actions 크론이 커밋으로 수행한다.
    """
    result = _load_weekly_menu()

    if not result:
        return {
            "message": "메뉴 데이터가 없습니다. GitHub Actions 크롤링을 확인해 주세요."
        }

    # 신선도 플래그 첨부 (지난 주 메뉴임을 프론트에서 판별할 수 있게 함)
    is_stale = not _is_fresh(result.get("post", {}).get("date"))
    return {**result, "is_stale": is_stale}
