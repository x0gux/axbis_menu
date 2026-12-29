"""Read the Tool cafeteria's weekly lunch and dinner grid from its PDF."""
import re
from datetime import date
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup


def read_tool_menu(session, post_url):
    import pymupdf

    response = session.get(post_url, timeout=20)
    response.raise_for_status()
    page = BeautifulSoup(response.content.decode("cp949"), "html.parser")
    attachment = next(
        (a for a in page.select('a[href*="download.php"]')
         if a.get_text(strip=True).lower().endswith(".pdf") and "식단" in a.get_text()),
        None,
    )
    if attachment is None:
        raise ValueError("툴동 게시물에 식단 PDF가 없습니다.")
    url = quote(urljoin(post_url, attachment["href"]), safe="/:?&=%+", encoding="cp949")
    pdf = session.get(url, timeout=30)
    pdf.raise_for_status()
    with pymupdf.open(stream=pdf.content, filetype="pdf") as document:
        for sheet in document:
            for table in sheet.find_tables().tables:
                daily = parse_tool_table(table.extract())
                if daily:
                    image = page.select_one(".tb_body img[src]")
                    images = [{"url": urljoin(post_url, image["src"]), "alt": image.get("alt", "")}] if image else []
                    return daily, images, sheet.get_text().splitlines()
    raise ValueError("툴동 PDF에서 날짜와 중식 메뉴를 읽을 수 없습니다.")


def parse_tool_table(rows):
    """Date columns identify days. Merged meal/course labels carry into later rows."""
    columns = {}
    meal = course = ""
    for row in rows:
        if not columns:
            for i, cell in enumerate(row):
                # PDF table extractors sometimes place both hyphens on a new line.
                parts = re.fullmatch(r"(\d{4})[- ]+(\d{2})[- ]+(\d{2})(?:\s*[- ]*)?", (cell or "").strip())
                if parts:
                    day = date(*map(int, parts.groups()))
                    columns[i] = {"date": day.isoformat(), "weekday": "월화수목금토일"[day.weekday()], "courses": {}}
            continue
        labels = ["".join((s or "").split()) for s in row[:min(columns)]]
        if "TakeOut" in labels:
            options = next((cell for cell in row[min(columns):] if cell), "")
            for day in columns.values():
                if day["courses"] and options:
                    day["courses"]["Take Out"] = options.splitlines()
            break
        for label in labels:
            if label in ("중식", "석식"):
                meal, course = label, ""
            elif label:
                course = label
        if not meal or not course:
            continue
        for i, day in columns.items():
            items = [s.strip() for s in (row[i] or "").splitlines() if s.strip().strip("* ")]
            if items:
                day["courses"].setdefault(f"{meal} {course}", []).extend(items)

    if not any("중식 한식" in day["courses"] for day in columns.values()):
        return {}
    for day in columns.values():
        courses = day["courses"]
        if any("석식미운영" in item.replace(" ", "") for item in courses.get("석식 일반식", [])):
            day["courses"] = {k: v for k, v in courses.items() if not k.startswith("석식 ")}
            day["courses"]["석식"] = ["미운영"]
    return {f"{day['date']} ({day['weekday']})": day for day in columns.values()}
