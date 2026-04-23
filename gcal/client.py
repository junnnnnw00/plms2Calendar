import json
from datetime import timedelta
from pathlib import Path

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.oauth2.credentials import Credentials

from plms.scraper import Assignment

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_FILE = BASE_DIR / "data" / "synced_ids.json"


def _load_state() -> dict:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"synced_moodle_ids": []}


def _save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))


def _event_exists_in_gcal(service, calendar_id: str, moodle_event_id: int) -> bool:
    try:
        result = service.events().list(
            calendarId=calendar_id,
            privateExtendedProperty=f"plms_event_id={moodle_event_id}",
            maxResults=1,
        ).execute()
        return bool(result.get("items"))
    except HttpError:
        return False


def _build_event_body(assignment: Assignment) -> dict:
    start_dt = assignment.due_datetime - timedelta(hours=1)
    return {
        "summary": f"[PLMS] {assignment.course}: {assignment.title}",
        "description": f"PLMS 과제 마감일\n{assignment.url}",
        "start": {
            "dateTime": start_dt.isoformat(),
            "timeZone": "Asia/Seoul",
        },
        "end": {
            "dateTime": assignment.due_datetime.isoformat(),
            "timeZone": "Asia/Seoul",
        },
        "colorId": "11",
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


def sync_assignments(
    creds: Credentials,
    assignments: list[Assignment],
    calendar_id: str = "primary",
) -> int:
    service = build("calendar", "v3", credentials=creds)
    state = _load_state()
    synced_set = set(state["synced_moodle_ids"])
    added = 0

    for assignment in assignments:
        eid = assignment.moodle_event_id

        if eid in synced_set:
            continue

        if _event_exists_in_gcal(service, calendar_id, eid):
            synced_set.add(eid)
            continue

        try:
            body = _build_event_body(assignment)
            service.events().insert(calendarId=calendar_id, body=body).execute()
            synced_set.add(eid)
            added += 1
            print(f"    [+] Added: {assignment.course} – {assignment.title} ({assignment.due_datetime:%Y-%m-%d %H:%M})")
        except HttpError as exc:
            print(f"    [!] Failed to create event for '{assignment.title}': {exc}")

    state["synced_moodle_ids"] = list(synced_set)
    _save_state(state)
    return added
