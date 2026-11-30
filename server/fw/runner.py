"""Събиране на офертите и седмичен график."""
from __future__ import annotations

import logging
import threading
import time
import traceback
from datetime import datetime, timedelta

from . import db
from .collectors import COLLECTORS, SCHEDULE
from .fetch import Fetcher, RobotsDenied
from .models import BRUSSELS

log = logging.getLogger("fw.runner")


def collect(chains: list[str] | None = None, con=None, skip_browser: bool = False) -> dict[str, str]:
    con = con or db.connect()
    chains = chains or list(COLLECTORS)
    f = Fetcher()
    result = {}
    try:
        for ch in chains:
            mod = COLLECTORS[ch]
            if mod.NEEDS_BROWSER and skip_browser:
                result[ch] = "пропусната (нужен е браузър)"
                continue
            run = db.start_run(con, ch)
            try:
                offers = [o for o in mod.collect(f) if o.name]
                if not offers:
                    raise RuntimeError("0 оферти – страницата може да е сменила формата си")
                n = db.save_offers(con, offers, run)
                db.finish_run(con, run, n)
                result[ch] = f"{n} оферти"
            except RobotsDenied as e:
                db.finish_run(con, run, 0, f"robots.txt забранява {e}")
                result[ch] = "забранено от robots.txt"
            except Exception as e:  # една верига не бива да спира другите
                log.warning("%s: %s", ch, traceback.format_exc(limit=3))
                db.finish_run(con, run, 0, f"{type(e).__name__}: {e}")
                result[ch] = f"грешка: {e}"
            log.info("%s → %s", ch, result[ch])
        db.prune(con)
    finally:
        f.close()
    return result


def next_runs(now: datetime | None = None) -> list[tuple[datetime, str]]:
    now = now or datetime.now(BRUSSELS)
    out = []
    for ch, slots in SCHEDULE.items():
        for wd, hour in slots:
            d = now.replace(hour=hour, minute=0, second=0, microsecond=0) + timedelta(days=(wd - now.weekday()) % 7)
            if d <= now:
                d += timedelta(days=7)
            out.append((d, ch))
    return sorted(out)


def missed(con, now: datetime | None = None) -> list[str]:
    """Вериги, чието последно успешно събиране е преди последния им час по график
    (напр. компютърът е бил изключен) – тях събираме веднага при стартиране."""
    now = now or datetime.now(BRUSSELS)
    last_ok = {}
    for r in con.execute("SELECT chain, MAX(finished_at) f FROM runs WHERE ok=1 GROUP BY chain"):
        last_ok[r["chain"]] = datetime.fromisoformat(r["f"]).astimezone(BRUSSELS) if r["f"] else None
    out = []
    for ch, slots in SCHEDULE.items():
        prev = []
        for wd, hour in slots:
            d = now.replace(hour=hour, minute=0, second=0, microsecond=0) - timedelta(days=(now.weekday() - wd) % 7)
            if d > now:
                d -= timedelta(days=7)
            prev.append(d)
        if last_ok.get(ch) is None or last_ok[ch] < max(prev):
            out.append(ch)
    return out


def scheduler_loop(stop: threading.Event, skip_browser: bool = False):
    """Пуска събирането за всяка верига в часовете от SCHEDULE (Europe/Brussels)."""
    while not stop.is_set():
        when, ch = next_runs()[0]
        log.info("Следващо събиране: %s в %s", ch, when.isoformat(timespec="minutes"))
        while not stop.is_set() and datetime.now(BRUSSELS) < when:
            stop.wait(min(300, max(1, (when - datetime.now(BRUSSELS)).total_seconds())))
        if stop.is_set():
            break
        due = [c for t, c in next_runs(when - timedelta(seconds=1)) if t == when]
        collect(due or [ch], skip_browser=skip_browser)
        time.sleep(1)
