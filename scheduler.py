import os
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

from main import sync_once

INTERVAL_HOURS = int(os.environ.get("SYNC_INTERVAL_HOURS", "6"))


def main() -> None:
    print(f"[scheduler] Starting PLMS calendar sync daemon (every {INTERVAL_HOURS}h)")
    print("[scheduler] Press Ctrl+C to stop\n")

    scheduler = BlockingScheduler(timezone="Asia/Seoul")
    scheduler.add_job(sync_once, "interval", hours=INTERVAL_HOURS, id="plms_sync")

    # Run once immediately on startup
    sync_once()

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("\n[scheduler] Stopped.")


if __name__ == "__main__":
    main()
