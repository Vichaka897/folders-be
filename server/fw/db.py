"""SQLite: офертите и дневник на събиранията."""
from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

from .models import Offer

DB_PATH = Path(os.environ.get("FW_DB", Path(__file__).resolve().parent.parent / "data" / "offers.sqlite"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS offers(
  chain TEXT NOT NULL, ext_id TEXT NOT NULL, name TEXT NOT NULL, brand TEXT, unit TEXT,
  price REAL, old_price REAL, promo TEXT, valid_from TEXT, valid_to TEXT,
  image TEXT, url TEXT, note TEXT, collected_at TEXT NOT NULL, run_id INTEGER,
  PRIMARY KEY(chain, ext_id, valid_from)
);
CREATE INDEX IF NOT EXISTS offers_valid ON offers(valid_to);
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, chain TEXT, started_at TEXT, finished_at TEXT,
  n INTEGER, ok INTEGER, error TEXT
);
"""


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    p = Path(path or DB_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def start_run(con, chain: str) -> int:
    cur = con.execute("INSERT INTO runs(chain, started_at) VALUES(?,?)", (chain, _now()))
    con.commit()
    return cur.lastrowid


def finish_run(con, run_id: int, n: int, error: str | None = None):
    con.execute("UPDATE runs SET finished_at=?, n=?, ok=?, error=? WHERE id=?", (_now(), n, int(error is None), error, run_id))
    con.commit()


def save_offers(con, offers: list[Offer], run_id: int | None = None) -> int:
    rows = []
    for o in offers:
        r = o.as_row()
        r["valid_from"] = r["valid_from"] or ""   # NULL не работи в PRIMARY KEY
        r["run_id"] = run_id
        rows.append(r)
    con.executemany(
        """INSERT INTO offers(chain, ext_id, name, brand, unit, price, old_price, promo, valid_from, valid_to,
                              image, url, note, collected_at, run_id)
           VALUES(:chain,:ext_id,:name,:brand,:unit,:price,:old_price,:promo,:valid_from,:valid_to,
                  :image,:url,:note,:collected_at,:run_id)
           ON CONFLICT(chain, ext_id, valid_from) DO UPDATE SET
             name=excluded.name, brand=excluded.brand, unit=excluded.unit, price=excluded.price,
             old_price=excluded.old_price, promo=excluded.promo, valid_to=excluded.valid_to,
             image=excluded.image, url=excluded.url, note=excluded.note,
             collected_at=excluded.collected_at, run_id=excluded.run_id""",
        rows,
    )
    con.commit()
    return len(rows)


def current_offers(con, on: date | None = None, chains: list[str] | None = None) -> list[dict]:
    """Офертите, валидни на дадена дата. Без известна крайна дата → от последното събиране на веригата."""
    on = (on or date.today()).isoformat()
    q = """SELECT o.* FROM offers o
           WHERE (o.valid_to IS NOT NULL AND o.valid_to >= :d AND (o.valid_from = '' OR o.valid_from <= date(:d, '+7 day')))
              OR (o.valid_to IS NULL AND o.run_id = (SELECT MAX(id) FROM runs r WHERE r.chain = o.chain AND r.ok = 1))"""
    rows = [dict(r) for r in con.execute(q, {"d": on})]
    if chains:
        rows = [r for r in rows if r["chain"] in chains]
    return rows


def status(con) -> list[dict]:
    q = """SELECT r.chain, r.finished_at, r.n, r.ok, r.error FROM runs r
           JOIN (SELECT chain, MAX(id) id FROM runs GROUP BY chain) x ON x.id = r.id ORDER BY r.chain"""
    return [dict(r) for r in con.execute(q)]


def prune(con, keep_days: int = 120):
    con.execute("DELETE FROM offers WHERE valid_to IS NOT NULL AND valid_to < date('now', ?)", (f"-{keep_days} day",))
    con.commit()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
