import os
from datetime import date


def test_api(tmp_path, monkeypatch):
    monkeypatch.setenv("FW_DB", str(tmp_path / "a.sqlite"))
    monkeypatch.setenv("FW_SCHEDULER", "0")
    import importlib
    from fw import db as dbm
    importlib.reload(dbm)
    from fw import api
    importlib.reload(api)
    from fastapi.testclient import TestClient
    from fw.collectors import aldi
    from tests.test_parsers import aldi_html
    run = dbm.start_run(api.con, "aldi")
    dbm.save_offers(api.con, aldi.parse(aldi_html()), run)
    dbm.finish_run(api.con, run, 2)
    c = TestClient(api.app)
    r = c.post("/api/compare", json={"items": [{"id": "x", "q": "kalkoen lapjes"}, {"id": "y", "q": "spaghetti"}], "on": "2026-12-01"})
    j = r.json()
    assert j["x"]["aldi"][0]["price"] == 5.43 and j["y"]["aldi"][0]["ext_id"] == "1002"
    assert c.get("/api/status").json()["chains"][0]["chain"] == "aldi"
    assert c.get("/api/offers", params={"q": "spaghetti", "on": "2026-12-05"}).json()[0]["name"] == "Spaghetti Italiano"
