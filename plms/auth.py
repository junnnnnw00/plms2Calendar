import os
import sys

import requests
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

BASE_URL = "https://plms.postech.ac.kr"
SSO_ENTRY = f"{BASE_URL}/passni/sso/spLogin.php"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def login_and_get_cookies() -> list[dict]:
    """
    Drive the POSTECH SSO login (ECDH + SEED encrypted) via headless Chromium.
    Returns a list of cookie dicts usable with requests.
    """
    load_dotenv()
    username = os.environ.get("POSTECH_ID", "")
    password = os.environ.get("POSTECH_PW", "")
    if not username or not password:
        sys.exit("ERROR: POSTECH_ID / POSTECH_PW not set in .env")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(
            user_agent=HEADERS["User-Agent"],
            locale="ko-KR",
        )
        page = ctx.new_page()

        print("[+] Opening SSO login page...")
        page.goto(SSO_ENTRY, wait_until="networkidle", timeout=30_000)

        page.locator("input[name='login_id']:visible").fill(username)
        page.locator("input[name='login_pwd']:visible").fill(password)

        print("[+] Submitting credentials...")
        page.locator("input[type='button']:visible").click()

        page.wait_for_timeout(8_000)

        current = page.url
        print(f"    Post-login URL: {current}")

        if "sso.postech.ac.kr" in current:
            body = page.inner_text("body")
            sys.exit(f"ERROR: Still on SSO page – check credentials.\n{body[:300]}")

        cookies = ctx.cookies()
        browser.close()

    print(f"[+] Got {len(cookies)} cookies after login")
    return cookies


def cookies_to_requests_session(cookies: list[dict]) -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    for c in cookies:
        s.cookies.set(c["name"], c["value"], domain=c.get("domain", ""))
    return s
