"""Общ формат на една оферта от брошура/промоционална страница."""
from __future__ import annotations

from dataclasses import dataclass, asdict, field
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

BRUSSELS = ZoneInfo("Europe/Brussels")


@dataclass
class Offer:
    chain: str                 # id на веригата: aldi, lidl, ah, carrefour, delhaize, colruyt
    ext_id: str                # id на продукта/промоцията при веригата
    name: str
    price: float | None        # цена, която плащаш (промо цена, ако има)
    old_price: float | None = None
    promo: str | None = None   # "-20%", "1+1 gratis", "2e aan -50%" ...
    brand: str | None = None
    unit: str | None = None    # "600 g", "1,5 L", "9,05 €/kg" ...
    valid_from: date | None = None
    valid_to: date | None = None
    image: str | None = None
    url: str | None = None
    note: str | None = None    # код: aldi_app, lidl_plus, superplus, xtra (приложението го превежда)
    collected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def as_row(self) -> dict:
        d = asdict(self)
        for k in ("valid_from", "valid_to"):
            d[k] = d[k].isoformat() if d[k] else None
        d["collected_at"] = self.collected_at.isoformat(timespec="seconds")
        return d


def epoch_to_date(ts: int | float | None) -> date | None:
    if not ts:
        return None
    return datetime.fromtimestamp(float(ts), BRUSSELS).date()


def parse_eur(text: str | None) -> float | None:
    """'1,79 €' / '€ 8,99' / '5.43' -> float."""
    if text is None:
        return None
    import re
    m = re.search(r"(\d+)(?:[.,](\d{1,2}))?", str(text).replace("\xa0", " "))
    if not m:
        return None
    whole, frac = m.group(1), (m.group(2) or "0")
    return round(int(whole) + int(frac.ljust(2, "0")) / 100, 2)
