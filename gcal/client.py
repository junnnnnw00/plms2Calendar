import json
import re
from datetime import timedelta
from html import unescape
from pathlib import Path
from typing import Optional

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.oauth2.credentials import Credentials

from plms.scraper import Assignment

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_FILE = BASE_DIR / "data" / "synced_ids.json"
UNKNOWN_COURSE = "Unknown Course"

WHITESPACE_RE = re.compile(r"\s+")
TRAILING_DUE_RE = re.compile(
    r"\s*(?:"
    r"is\s+due|"
    r"are\s+due|"
    r"제출\s*마감|"
    r"마감(?:일|기한)?|"
    r"기한"
    r")\s*$",
    re.IGNORECASE,
)
LEADING_DUE_RE = re.compile(
    r"^(?:"
    r"due\s*(?:date)?|"
    r"마감(?:일|기한)?|"
    r"기한"
    r")\s*[:：\-–—]\s*",
    re.IGNORECASE,
)


def _load_state() -> dict:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"synced_moodle_ids": []}


def _save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))


def _find_event_in_gcal(
    service,
    calendar_id: str,
    moodle_event_id: int,
) -> Optional[dict]:
    try:
        result = service.events().list(
            calendarId=calendar_id,
            privateExtendedProperty=f"plms_event_id={moodle_event_id}",
            maxResults=1,
        ).execute()
        items = result.get("items", [])
        return items[0] if items else None
    except HttpError:
        return None


def _clean_text(value: str) -> str:
    text = unescape(value or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = WHITESPACE_RE.sub(" ", text)
    return text.strip(" \t\r\n-:：|")


def _remove_course_prefix(title: str, course: str) -> str:
    if not course or course == UNKNOWN_COURSE:
        return title

    pattern = re.compile(
        rf"^{re.escape(course)}\s*[:：\-–—]\s*",
        re.IGNORECASE,
    )
    return pattern.sub("", title).strip()


def _clean_assignment_title(title: str, course: str) -> str:
    cleaned = _remove_course_prefix(_clean_text(title), course)
    cleaned = LEADING_DUE_RE.sub("", cleaned)
    cleaned = TRAILING_DUE_RE.sub("", cleaned)
    return _clean_text(cleaned) or _clean_text(title) or "PLMS Assignment"


def _clean_course_name(course: str) -> str:
    return _clean_text(course)


def _format_event_summary(assignment: Assignment) -> str:
    course = _clean_course_name(assignment.course)
    title = _clean_assignment_title(assignment.title, course)
    due_time = assignment.due_datetime.strftime("%H:%M")

    if course and course != UNKNOWN_COURSE:
        return f"{course} - {title} ({due_time})"
    return f"{title} ({due_time})"


def _build_event_description(assignment: Assignment) -> str:
    due_time = assignment.due_datetime.strftime("%Y-%m-%d %H:%M")
    return f"PLMS 과제 마감일\n마감: {due_time}\n{assignment.url}"


def _build_event_body(assignment: Assignment) -> dict:
    due_date = assignment.due_datetime.date()
    end_date = due_date + timedelta(days=1)
    return {
        "summary": _format_event_summary(assignment),
        "description": _build_event_description(assignment),
        "start": {
            "date": due_date.isoformat(),
        },
        "end": {
            "date": end_date.isoformat(),
        },
        "colorId": "11",
        "transparency": "transparent",
        "source": {
            "title": "PLMS Calendar",
            "url": assignment.url,
        },
        "extendedProperties": {
            "private": {
                "plms_event_id": str(assignment.moodle_event_id),
                "plms_synced": "true",
            }
        },
    }


def _event_needs_update(existing_event: dict, desired_body: dict) -> bool:
    simple_fields = ("summary", "description", "colorId", "transparency")
    for field in simple_fields:
        if existing_event.get(field) != desired_body.get(field):
            return True

    for field in ("start", "end"):
        existing_date = (existing_event.get(field) or {}).get("date")
        desired_date = desired_body[field]["date"]
        if existing_date != desired_date:
            return True

    return False


def sync_assignments(
    creds: Credentials,
    assignments: list[Assignment],
    calendar_id: str = "primary",
) -> tuple[int, int]:
    service = build("calendar", "v3", credentials=creds)
    state = _load_state()
    synced_set = set(state.get("synced_moodle_ids", []))
    added = 0
    updated = 0

    for assignment in assignments:
        eid = assignment.moodle_event_id
        body = _build_event_body(assignment)
        existing_event = _find_event_in_gcal(service, calendar_id, eid)

        if existing_event:
            if _event_needs_update(existing_event, body):
                try:
                    service.events().patch(
                        calendarId=calendar_id,
                        eventId=existing_event["id"],
                        body=body,
                    ).execute()
                    updated += 1
                    print(
                        f"    [~] Updated: {body['summary']} "
                        f"({assignment.due_datetime:%Y-%m-%d})"
                    )
                except HttpError as exc:
                    print(f"    [!] Failed to update event for '{assignment.title}': {exc}")

            synced_set.add(eid)
            continue

        if eid in synced_set:
            continue

        try:
            service.events().insert(calendarId=calendar_id, body=body).execute()
            synced_set.add(eid)
            added += 1
            print(
                f"    [+] Added: {body['summary']} "
                f"({assignment.due_datetime:%Y-%m-%d})"
            )
        except HttpError as exc:
            print(f"    [!] Failed to create event for '{assignment.title}': {exc}")

    state["synced_moodle_ids"] = sorted(synced_set, key=str)
    _save_state(state)
    return added, updated
