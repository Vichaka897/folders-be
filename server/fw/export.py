"""Записва текущите оферти като статичен JSON (за GitHub Pages / всеки безплатен хостинг).

Ако някоя верига не е събрана успешно при последното пускане, пазим офертите ѝ
от предишния файл (докато са валидни), за да не изчезне временно от приложението."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from . import db

FIELDS = ("chain", "ext_id", "name", "brand", "unit", "price", "old_price", "promo",
          "valid_from", "valid_to", "image", "url", "note")


def export(out: Path | str, con=None, on: date | None = None) -> dict:
    con = con or db.connect()
    on = on or date.today()
    out = Path(out)
    status = {r["chain"]: r for r in db.status(con)}
    ok = {c for c, r in status.items() if r["ok"] and r["n"]}
    offers = [{k: (r[k] or None) if k != "price" else r[k] for k in FIELDS}
              for r in db.current_offers(con, on) if r["chain"] in ok]

    old = {}
    if out.exists():
        try:
            old = json.loads(out.read_text(encoding="utf-8"))
        except ValueError:
            old = {}
    kept = []
    for o in old.get("offers", []):
        if o["chain"] in ok:
            continue
        if o.get("valid_to") and o["valid_to"] < on.isoformat():
            continue
        kept.append(o)
    old_status = {c["chain"]: c for c in old.get("chains", [])}
    chains = []
    for ch in sorted(set(status) | set(old_status)):
        if ch in ok:
            r = status[ch]
            chains.append({"chain": ch, "finished_at": r["finished_at"], "n": sum(o["chain"] == ch for o in offers), "ok": 1})
        elif ch in old_status and any(o["chain"] == ch for o in kept):
            chains.append({**old_status[ch], "n": sum(o["chain"] == ch for o in kept), "stale": 1})
    data = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "chains": chains,
        "offers": sorted(offers + kept, key=lambda o: (o["chain"], o["name"])),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return {"offers": len(data["offers"]), "kept_from_previous": len(kept), "chains": [c["chain"] for c in chains]}
