from fw import db, runner
from fw.collectors import COLLECTORS
from tests.test_parsers import aldi_html


class FakeFetcher:
    def __init__(self, *a, **k): pass
    def get(self, url): return aldi_html() if "aldi" in url else "<html></html>"
    def browser_get(self, url, prepare=None): raise RuntimeError("няма браузър")
    def close(self): pass


def test_collect_isolates_failures(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "Fetcher", FakeFetcher)
    con = db.connect(tmp_path / "r.sqlite")
    res = runner.collect(["aldi", "lidl", "delhaize"], con=con)
    assert res["aldi"] == "2 оферти"
    assert res["lidl"].startswith("грешка") and res["delhaize"].startswith("грешка")
    st = {r["chain"]: r for r in db.status(con)}
    assert st["aldi"]["ok"] == 1 and st["lidl"]["ok"] == 0
    assert runner.collect(["delhaize"], con=con, skip_browser=True)["delhaize"].startswith("пропусната")


def test_missed(tmp_path):
    from datetime import datetime
    from fw.models import BRUSSELS
    con = db.connect(tmp_path / "m.sqlite")
    assert set(runner.missed(con)) == set(COLLECTORS)  # нищо не е събирано
    con.execute("INSERT INTO runs(chain, started_at, finished_at, n, ok) VALUES('aldi','x','2026-11-30T18:12:11+00:00',186,1)")
    con.commit()
    now = datetime(2026, 11, 30, 19, 30, tzinfo=BRUSSELS)   # понеделник вечер
    assert "aldi" not in runner.missed(con, now)
    later = datetime(2026, 12, 5, 12, 0, tzinfo=BRUSSELS)    # събота след 11:00 → пропуснато
    assert "aldi" in runner.missed(con, later)


def test_export_keeps_failed_chain(tmp_path):
    import json
    from datetime import date
    from fw.export import export
    from fw.collectors import aldi
    from tests.test_parsers import aldi_html
    con = db.connect(tmp_path / "e.sqlite")
    r = db.start_run(con, "aldi"); db.save_offers(con, aldi.parse(aldi_html()), r); db.finish_run(con, r, 2)
    r = db.start_run(con, "lidl"); db.finish_run(con, r, 0, "грешка")
    out = tmp_path / "offers.json"
    out.write_text(json.dumps({"chains": [{"chain": "lidl", "finished_at": "2026-11-29T10:00:00+00:00", "n": 1, "ok": 1}],
                               "offers": [{"chain": "lidl", "ext_id": "1", "name": "Witloof", "price": 1.45, "valid_to": "2026-12-05"},
                                          {"chain": "lidl", "ext_id": "2", "name": "Oud", "price": 1, "valid_to": "2026-11-01"}]}))
    res = export(out, con, date(2026, 12, 1))
    data = json.loads(out.read_text())
    names = {o["name"] for o in data["offers"]}
    assert names == {"Kalkoenlapjes", "Spaghetti Italiano", "Witloof"}  # старата Lidl оферта остава, изтеклата – не
    st = {c["chain"]: c for c in data["chains"]}
    assert st["aldi"]["n"] == 2 and st["lidl"].get("stale") == 1 and res["kept_from_previous"] == 1
