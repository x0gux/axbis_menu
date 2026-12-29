# axbis_menu

가든파이브 웍스와 툴 9층 구내식당의 주간 메뉴 API입니다.

| 식당 | 조회 | 수집 방법 | 저장 파일 |
| --- | --- | --- | --- |
| 웍스 | `GET /meal` 또는 `GET /meal?ps_db=b7` | 웍스 게시판 식단 이미지 OCR | `meal_output/menu.json` |
| 툴 | `GET /meal?ps_db=b11` | 툴 게시판 식단 PDF 표 추출 | `meal_output/b11/menu.json` |

두 응답 모두 `daily_menus[날짜].courses`에 코스별 메뉴 배열을 담습니다. 툴동 코스 이름에는 식사 구분이 포함됩니다(예: `중식 한식`, `석식 일반식`). `POST /meal/refresh`도 같은 `ps_db`로 저장된 결과를 조회합니다. 툴 게시물은 같은 글의 첨부가 매주 교체되므로 툴의 `is_stale`은 첫 급식일을 기준으로 계산합니다.

매주 월요일 11시 5분(한국시간)에 GitHub Actions가 두 식당을 개별 작업으로 갱신합니다. 웍스는 GitHub 호스팅 Ubuntu에서 OCR을 실행합니다. 툴은 AWS 서울 리전(`ap-northeast-2`)에 배포한 Vercel 함수(`icn1`)에서 툴뉴스 목록을 조회하고 최신 식단표의 PDF를 해석합니다. GitHub Actions는 단기 OIDC 토큰으로 함수를 호출한 뒤 성공한 결과를 `meal_output/b11/`에 커밋합니다. 실패하면 이전 식단을 계속 제공합니다.

툴만 즉시 갱신하려면 `gh workflow run crawl_meal.yml --ref main -f restaurant=b11`을 실행합니다. 실행 로그에 서울 리전, 선택한 게시글 링크와 급식 기간이 표시됩니다.

로컬에서 API는 `pip install -r requirements.txt` 후 `uvicorn main:app`으로 실행합니다. 수집은 `pip install -r requirements-crawl.txt` 후 `python croll.py b11`로 실행합니다. 웍스는 `pip install paddleocr paddlepaddle` 후 `python croll.py b7`을 실행합니다.
