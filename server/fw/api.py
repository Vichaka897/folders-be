"""HTTP API + раздава приложението (index.html)."""
from __future__ import annotations

import os
import threading
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db
from .match import best_per_chain, score
from .runner import collect, missed, next_runs, scheduler_loop

WEB_DIR = Path(os.environ.get("FW_WEB", Path(__file__).resolve().parent.parent.parent / "web"))
con = db.connect()
_stop = threading.Event()


@asynccontextmanager
async def lifespan(app):
    if os.environ.get("FW_SCHEDULER", "1") == "1":
        no_browser = os.environ.get("FW_NO_BROWSER") == "1"
        todo = missed(con)  # първо пускане или пропуснат час по график → събира веднага
        if todo:
            threading.Thread(target=collect, args=(todo,), kwargs={"skip_browser": no_browser}, daemon=True).start()
        t = threading.Thread(target=scheduler_loop, args=(_stop, no_browser), daemon=True)
        t.start()
    yield
    _stop.set()


app = FastAPI(title="Брошури БЕ", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/api/status")
def api_status():
    return {"chains": db.status(con), "next": [{"at": t.isoformat(timespec="minutes"), "chain": c} for t, c in next_runs()[:8]]}


@app.get("/api/offers")
def api_offers(q: str = "", chains: str = "", on: date | None = None, limit: int = Query(60, le=500)):
    rows = db.current_offers(con, on, [c for c in chains.split(",") if c] or None)
    if q:
        rows = [{**r, "score": score(q, r)} for r in rows]
        rows = sorted((r for r in rows if r["score"] > 0), key=lambda r: -r["score"])
    return rows[:limit]


class Item(BaseModel):
    id: str
    q: str
    exclude: list[str] = []


class CompareReq(BaseModel):
    items: list[Item]
    chains: list[str] = []
    on: date | None = None


@app.post("/api/compare")
def api_compare(req: CompareReq):
    rows = db.current_offers(con, req.on, req.chains or None)
    return {it.id: best_per_chain(it.q, rows, exclude=set(it.exclude)) for it in req.items}


# Приложението (web/) – монтирано последно, за да не закрива /api/...
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
