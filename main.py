# pyrefly: ignore [missing-import]
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import date
from meal_store import OUTPUT_DIR, Restaurant, load_weekly_menu

app = FastAPI()

# 프론트엔드(브라우저)에서 백엔드 API를 직접 호출할 수 있도록 CORS 허용.
# 읽기 전용 공개 API이므로 전체 오리진을 허용한다.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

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


@app.post("/meal/refresh")
def meal_refresh(ps_db: Restaurant = Restaurant.WORKS):
    """현재 저장된 메뉴 데이터를 반환한다. (프론트 수동 갱신 버튼용)

    크롤링은 GitHub Actions 크론(.github/workflows/crawl_meal.yml)이
    전담하고, 이 엔드포인트는 데이터 서빙만 한다. 프론트는 이 호출 후
    revalidateTag로 데이터 캐시를 무효화해 최신 커밋된 데이터를
    다시 가져온다. 데이터가 없을 때만 refreshed: false를 반환한다.
    """
    result = load_weekly_menu(OUTPUT_DIR, ps_db)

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
def meal(ps_db: Restaurant = Restaurant.WORKS):
    """Return only the requested restaurant's saved weekly menu."""
    result = load_weekly_menu(OUTPUT_DIR, ps_db)
    if result:
        freshness_date = result.get("post", {}).get("date")
        if ps_db == Restaurant.TOOL:
            # The Tool board updates a pinned post while retaining its original date.
            freshness_date = min(
                (day["date"] for day in result["daily_menus"].values() if day["courses"]),
                default=None,
            )
        return {**result, "is_stale": not _is_fresh(freshness_date)}

    # 데이터가 없는 경우
    return {
        "post": {},
        "period": "",
        "daily_menus": {},
        "menu_text": [],
        "is_stale": True,
        "message": "메뉴 데이터를 찾을 수 없습니다."
    }
