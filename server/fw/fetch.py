"""Учтиво изтегляне на страници: спазва robots.txt и crawl-delay, малко заявки, ясен User-Agent."""
from __future__ import annotations

import logging
import os
import time
import urllib.robotparser
from urllib.parse import urlsplit

import httpx

log = logging.getLogger("fw.fetch")

USER_AGENT = os.environ.get(
    "FW_USER_AGENT",
    "Mozilla/5.0 (compatible; FolderVergelijker/0.1; personal price comparison)",
)
MIN_DELAY = float(os.environ.get("FW_MIN_DELAY", "3"))  # секунди между заявки към един сайт


class RobotsDenied(Exception):
    pass


class Fetcher:
    def __init__(self, use_browser: bool = False):
        self.client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "nl-BE,nl;q=0.9,fr-BE;q=0.7"},
            follow_redirects=True,
            timeout=30,
        )
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._last: dict[str, float] = {}
        self.use_browser = use_browser
        self._pw = None
        self._browser = None

    # ---------- robots.txt ----------
    def _rp(self, url: str) -> urllib.robotparser.RobotFileParser:
        host = "{0.scheme}://{0.netloc}".format(urlsplit(url))
        if host not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = self.client.get(host + "/robots.txt")
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            except httpx.HTTPError:
                rp.parse([])
            self._robots[host] = rp
        return self._robots[host]

    def _wait(self, url: str) -> None:
        host = urlsplit(url).netloc
        rp = self._rp(url)
        delay = max(MIN_DELAY, float(rp.crawl_delay(USER_AGENT) or 0))
        elapsed = time.monotonic() - self._last.get(host, 0)
        if elapsed < delay:
            time.sleep(delay - elapsed)
        self._last[host] = time.monotonic()

    def check(self, url: str) -> None:
        if not self._rp(url).can_fetch(USER_AGENT, url):
            raise RobotsDenied(url)

    # ---------- обикновено изтегляне ----------
    def get(self, url: str) -> str:
        self.check(url)
        self._wait(url)
        log.info("GET %s", url)
        r = self.client.get(url)
        r.raise_for_status()
        return r.text

    # ---------- истински браузър за страници, които се зареждат с JavaScript ----------
    def page(self):
        if self._browser is None:
            try:
                from playwright.sync_api import sync_playwright
            except ImportError as e:  # pragma: no cover
                raise RuntimeError(
                    "Тази верига изисква Playwright: pip install playwright && playwright install chromium"
                ) from e
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(headless=True)
        ctx = self._browser.new_context(user_agent=USER_AGENT, locale="nl-BE", viewport={"width": 1280, "height": 1800})
        return ctx.new_page()

    def browser_get(self, url: str, prepare=None) -> str:
        """Отваря url в браузър, изпълнява prepare(page) (скрол, „покажи още“) и връща HTML."""
        self.check(url)
        self._wait(url)
        log.info("BROWSER %s", url)
        page = self.page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            reject_cookies(page)
            if prepare:
                prepare(page)
            return page.content()
        finally:
            page.context.close()

    def close(self):
        self.client.close()
        if self._browser:
            self._browser.close()
            self._pw.stop()


def reject_cookies(page) -> None:
    """Отказва незадължителните бисквитки, ако излезе банер (OneTrust и подобни)."""
    for sel in (
        "#onetrust-reject-all-handler",
        "button:has-text('Weigeren')",
        "button:has-text('Alles weigeren')",
        "button:has-text('Enkel noodzakelijke')",
        "button:has-text('Refuser')",
    ):
        try:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=1500):
                loc.click()
                page.wait_for_timeout(500)
                return
        except Exception:
            continue


def click_more(page, item_selector: str, button_texts=("Meer bekijken", "Toon meer", "Meer laden"), max_items=800, max_rounds=40):
    """Скролва и натиска „още“, докато броят на картите спре да расте."""
    last, still = -1, 0
    for _ in range(max_rounds):
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.mouse.wheel(0, 4000)
        page.wait_for_timeout(2500)
        clicked = False
        for t in button_texts:
            btn = page.locator(f"button:has-text('{t}'), a:has-text('{t}')").first
            try:
                if btn.is_visible(timeout=500):
                    btn.click()
                    page.wait_for_timeout(2500)
                    clicked = True
                    break
            except Exception:
                pass
        n = page.locator(item_selector).count()
        still = still + 1 if (n == last and not clicked) else 0
        if n >= max_items or still >= 3:  # 3 опита без нови карти → край
            break
        last = n
