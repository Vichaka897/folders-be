"""Команди:
  python -m fw collect [aldi lidl ...] [--no-browser]   събира офертите сега
  python -m fw serve [--port 8000] [--no-scheduler]      пуска API + приложението + седмичния график
  python -m fw status                                    кога за последно е събрано
  python -m fw export ../web/data/offers.json            записва офертите като статичен JSON (GitHub Pages)
  python -m fw test-url aldi https://...                 проверява парсера върху една страница
"""
import argparse
import json
import logging
import os
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")


def main(argv=None):
    p = argparse.ArgumentParser(prog="fw")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("chains", nargs="*")
    c.add_argument("--no-browser", action="store_true")
    s = sub.add_parser("serve")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--no-scheduler", action="store_true")
    s.add_argument("--no-browser", action="store_true")
    sub.add_parser("status")
    e = sub.add_parser("export")
    e.add_argument("out")
    t = sub.add_parser("test-url")
    t.add_argument("chain")
    t.add_argument("url")
    a = p.parse_args(argv)

    if a.cmd == "collect":
        from .runner import collect
        print(json.dumps(collect(a.chains or None, skip_browser=a.no_browser), ensure_ascii=False, indent=1))
    elif a.cmd == "serve":
        os.environ["FW_SCHEDULER"] = "0" if a.no_scheduler else "1"
        if a.no_browser:
            os.environ["FW_NO_BROWSER"] = "1"
        import uvicorn
        uvicorn.run("fw.api:app", host=a.host, port=a.port)
    elif a.cmd == "status":
        from . import db
        from .runner import next_runs
        for r in db.status(db.connect()):
            print(f"{r['chain']:10} {r['finished_at'] or '-':26} {r['n'] or 0:5}  {'OK' if r['ok'] else r['error']}")
        print("Следващи:", ", ".join(f"{c} {t:%a %d.%m %H:%M}" for t, c in next_runs()[:6]))
    elif a.cmd == "export":
        from .export import export
        print(json.dumps(export(a.out), ensure_ascii=False))
    elif a.cmd == "test-url":
        from .collectors import COLLECTORS
        from .fetch import Fetcher
        mod = COLLECTORS[a.chain]
        f = Fetcher()
        html = f.browser_get(a.url) if mod.NEEDS_BROWSER else f.get(a.url)
        offers = mod.parse(html, a.url)
        print(f"{len(offers)} оферти")
        for o in offers[:15]:
            print(f"  {o.price!s:>6}  {o.promo or '':18.18}  {o.name}  ({o.valid_from} – {o.valid_to})")
        f.close()


if __name__ == "__main__":
    sys.exit(main())
