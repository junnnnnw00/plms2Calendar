import re
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://plms.postech.ac.kr"
SEOUL_TZ = ZoneInfo("Asia/Seoul")


@dataclass
class Assignment:
    title: str
    course: str
    due_datetime: datetime
    url: str
    moodle_event_id: int


def _get_sesskey(session: requests.Session) -> str:
    resp = session.get(BASE_URL + "/", timeout=20)
    soup = BeautifulSoup(resp.text, "html.parser")

    inp = soup.find("input", {"name": "sesskey"})
    if inp and inp.get("value"):
        return inp["value"]

    for script in soup.find_all("script"):
        text = script.string or ""
        m = re.search(r'"sesskey"\s*:\s*"([^"]+)"', text)
        if m:
            return m.group(1)

    raise RuntimeError("Could not find Moodle sesskey on the homepage")


def _parse_events_from_ajax_data(data: dict) -> list[Assignment]:
    assignments = []
    weeks = data.get("weeks", [])
    for week in weeks:
        for day in week.get("days", []):
            for event in day.get("events", []):
                if event.get("eventtype") != "due":
                    continue

                event_id = event.get("id", 0)
                title = event.get("name", "").strip()
                course_info = event.get("course") or {}
                course = course_info.get("fullname", "Unknown Course")
                timestart = event.get("timestart", 0)

                action = event.get("action") or {}
                event_url = action.get("url", "")
                if not event_url:
                    event_url = f"{BASE_URL}/calendar/view.php?view=day&time={timestart}"

                if not timestart or not title:
                    continue

                due_dt = datetime.fromtimestamp(timestart, tz=SEOUL_TZ)
                assignments.append(Assignment(
                    title=title,
                    course=course,
                    due_datetime=due_dt,
                    url=event_url,
                    moodle_event_id=event_id,
                ))
    return assignments


def _fetch_month_via_ajax(
    session: requests.Session, sesskey: str, year: int, month: int
) -> list[Assignment]:
    url = (
        f"{BASE_URL}/lib/ajax/service.php"
        f"?sesskey={sesskey}&info=core_calendar_get_calendar_monthly_view"
    )
    payload = [{
        "index": 0,
        "methodname": "core_calendar_get_calendar_monthly_view",
        "args": {
            "year": year,
            "month": month,
            "courseid": 1,
            "categoryid": 0,
            "includenavigation": False,
            "mini": False,
            "day": 1,
        },
    }]
    resp = session.post(url, json=payload, timeout=20)
    resp.raise_for_status()

    result = resp.json()
    if not result or result[0].get("error"):
        err = result[0].get("exception", {}) if result else {}
        raise RuntimeError(f"AJAX error: {err.get('message', 'unknown')}")

    return _parse_events_from_ajax_data(result[0].get("data", {}))


def _fetch_month_via_html(
    session: requests.Session, year: int, month: int
) -> list[Assignment]:
    ts = int(datetime(year, month, 1, tzinfo=SEOUL_TZ).timestamp())
    url = f"{BASE_URL}/calendar/view.php?view=month&time={ts}"

    resp = session.get(url, timeout=20)
    soup = BeautifulSoup(resp.text, "html.parser")

    assignments = []

    for td in soup.find_all("td", attrs={"data-day": True}):
        day = int(td.get("data-day", 0))
        month_attr = int(td.get("data-month", month))
        year_attr = int(td.get("data-year", year))

        for event_div in td.find_all(class_=re.compile(r"\bevent\b")):
            event_link = event_div.find("a")
            if not event_link:
                continue

            title = event_link.get_text(strip=True)
            href = event_link.get("href", "")

            m = re.search(r"eventid=(\d+)", href)
            if m:
                event_id = int(m.group(1))
            else:
                event_id = abs(hash(f"{year_attr}-{month_attr}-{day}-{title}")) % (10**9)

            course_elem = (
                event_div.find(class_="course-name")
                or event_div.find(class_=re.compile(r"course"))
            )
            course = course_elem.get_text(strip=True) if course_elem else "Unknown Course"

            due_dt = datetime(year_attr, month_attr, day, 23, 59, 0, tzinfo=SEOUL_TZ)

            assignments.append(Assignment(
                title=title,
                course=course,
                due_datetime=due_dt,
                url=href if href.startswith("http") else BASE_URL + href,
                moodle_event_id=event_id,
            ))

    return assignments


def scrape_assignments(
    session: requests.Session, months_ahead: int = 2
) -> list[Assignment]:
    now = datetime.now(tz=SEOUL_TZ)
    all_assignments: list[Assignment] = []

    try:
        sesskey = _get_sesskey(session)
        print(f"[+] Got sesskey: {sesskey[:8]}...")

        for i in range(months_ahead + 1):
            total_months = now.month - 1 + i
            year = now.year + total_months // 12
            month = total_months % 12 + 1

            print(f"[+] Fetching {year}-{month:02d} via AJAX...")
            found = _fetch_month_via_ajax(session, sesskey, year, month)
            all_assignments.extend(found)
            print(f"    {len(found)} due-type events found")

    except Exception as exc:
        print(f"[!] AJAX failed ({exc}), falling back to HTML scraping...")
        all_assignments.clear()

        for i in range(months_ahead + 1):
            total_months = now.month - 1 + i
            year = now.year + total_months // 12
            month = total_months % 12 + 1

            print(f"[+] Fetching {year}-{month:02d} via HTML...")
            found = _fetch_month_via_html(session, year, month)
            all_assignments.extend(found)
            print(f"    {len(found)} events found")

    # Deduplicate by moodle_event_id
    seen: set[int] = set()
    unique: list[Assignment] = []
    for a in all_assignments:
        if a.moodle_event_id not in seen:
            seen.add(a.moodle_event_id)
            unique.append(a)

    return unique
