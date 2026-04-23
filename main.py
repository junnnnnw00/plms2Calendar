import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from plms.auth import login_and_get_cookies, cookies_to_requests_session
from plms.scraper import scrape_assignments
from gcal.auth import get_credentials
from gcal.client import sync_assignments

BASE_DIR = Path(__file__).resolve().parent
SEOUL_TZ = ZoneInfo("Asia/Seoul")


def sync_once() -> None:
    load_dotenv(BASE_DIR / ".env")

    calendar_id = os.environ.get("GOOGLE_CALENDAR_ID", "primary")
    months_ahead = int(os.environ.get("MONTHS_AHEAD", "2"))

    now_str = datetime.now(tz=SEOUL_TZ).strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n{'='*50}")
    print(f"[{now_str}] Starting PLMS → Google Calendar sync")
    print(f"{'='*50}")

    # 1. PLMS login
    cookies = login_and_get_cookies()
    session = cookies_to_requests_session(cookies)

    # 2. Scrape assignments
    assignments = scrape_assignments(session, months_ahead=months_ahead)
    print(f"[+] Total unique assignments found: {len(assignments)}")

    if not assignments:
        print("[+] No assignments to sync. Done.")
        return

    # 3. Google Calendar auth
    creds = get_credentials()

    # 4. Sync to Google Calendar
    added, updated = sync_assignments(creds, assignments, calendar_id=calendar_id)
    print(
        f"[+] Sync complete. {added} new event(s) added, "
        f"{updated} existing event(s) updated in Google Calendar."
    )


if __name__ == "__main__":
    sync_once()
