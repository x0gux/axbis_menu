"""Read the Tool cafeteria's weekly lunch and dinner grid from its PDF."""
import re
from datetime import date
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup


# This board updates the PDF on a permanent notice instead of creating a new post.
TOOL_POST_URL = "https://garden5tool.com/home/m_view.php?ps_db=b11&ps_boid=79&ps_mode=&"


def read_tool_menu(session):
    import pymupdf

    response = session.get(TOOL_POST_URL, timeout=20)
    response.raise_for_status()
    page = BeautifulSoup(response.content.decode("cp949"), "html.parser")
    metadata = {}
    for row in page.select("#tb_board_view tr"):
        heading, value = row.select_one("th.tb_subject"), row.select_one("td.tb_content")
        if heading and value:
            metadata[heading.get_text(strip=True)] = value.get_text(" ", strip=True)
    stamp = metadata.get("날짜", "")
    views = re.search(r"조회수\s*:\s*([\d,]+)", stamp)
    post = {"num": "79", "title": metadata["제목"], "link": response.url,
            "date": stamp.split(" ")[0], "views": views.group(1) if views else ""}
    attachment = next(
        (a for a in page.select('a[href*="download.php"]')
         if a.get_text(strip=True).lower().endswith(".pdf") and "식단" in a.get_text()),
        None,
    )
    if attachment is None:
        raise ValueError("툴동 게시물에 식단 PDF가 없습니다.")
    url = quote(urljoin(response.url, attachment["href"]), safe="/:?&=%+", encoding="cp949")
    pdf = session.get(url, timeout=30)
    pdf.raise_for_status()
    with pymupdf.open(stream=pdf.content, filetype="pdf") as document:
        for sheet in document:
            for table in sheet.find_tables().tables:
                daily = parse_tool_table(table.extract())
                if daily:
                    image = page.select_one(".tb_body img[src]")
                    images = [{"url": urljoin(response.url, image["src"]), "alt": image.get("alt", "")}] if image else []
                    return post, daily, images, sheet.get_text().splitlines()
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
