"""Carrefour België: страницата „Promoties“ е HTML (Salesforce Commerce Cloud), с номериране ?start=&sz=."""
from __future__ import annotations

import html as htmlmod
import json
import re
from datetime import date

from bs4 import BeautifulSoup

from ..models import Offer, parse_eur

CHAIN = "carrefour"
BASE = "https://www.carrefour.be/nl/promoties"
PAGE_SIZE = 48
MAX_PAGES = 15
NEEDS_BROWSER = False


def _ddmm(text: str, today: date | None = None):
    today = today or date.today()
    m = re.findall(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?", text)
    ds = []
    for d, mth, y in m:
        try:
            yy = int(y) if y else today.year
            if yy < 100:
                yy += 2000
            ds.append(date(yy, int(mth), int(d)))
        except ValueError:
            pass
    return ds


def parse(page: str, url: str = "", today: date | None = None) -> list[Offer]:
    soup = BeautifulSoup(page, "html.parser")
    out = []
    for t in soup.select(".product-tile"):
        info = {}
        raw = t.get("data-select-item-event-object")
        if raw and raw != "null":
            try:
                info = json.loads(htmlmod.unescape(raw))["ecommerce"]["items"][0]
            except (ValueError, KeyError, IndexError):
                info = {}
        sales = t.select_one(".price .sales .value")
        price = float(sales["content"]) if sales and sales.get("content") else info.get("price")
        if price is None:
            continue
        strike = t.select_one(".price .strike-through .value, .price del .value")
        old = float(strike["content"]) if strike and strike.get("content") else None
        tags = " · ".join(dict.fromkeys(x.get_text(" ", strip=True) for x in t.select(".promo-tag-text"))) or None
        validity = " ".join(x.get_text(" ", strip=True) for x in t.select(".promo-validity-date"))
        dates = _ddmm(validity, today)
        name_el = t.select_one(".name-wrapper .desktop-name") or t.select_one(".name-wrapper a")
        link = t.select_one(".name-wrapper a.link") or t.select_one("a[href]")
        img = t.select_one("img.tile-image")
        unit = t.select_one(".price-per-unit-wrapper")
        pid = info.get("item_id") or (t.find_parent(attrs={"data-pid": True}) or {}).get("data-pid") or ""
        out.append(Offer(
            chain=CHAIN,
            ext_id=str(pid),
            name=(name_el.get_text(" ", strip=True) if name_el else info.get("item_name", "")),
            brand=info.get("item_brand"),
            unit=unit.get_text(" ", strip=True) if unit else None,
            price=float(price),
            old_price=old,
            promo=tags,
            valid_from=dates[0] if len(dates) > 1 else None,
            valid_to=dates[-1] if dates else None,
            image=img.get("src") if img else None,
            url=("https://www.carrefour.be" + link["href"]) if link and link.get("href", "").startswith("/") else None,
        ))
    return out


def collect(f) -> list[Offer]:
    res, seen = [], set()
    for i in range(MAX_PAGES):
        page = f.get(f"{BASE}?start={i * PAGE_SIZE}&sz={PAGE_SIZE}")
        batch = [o for o in parse(page) if o.ext_id not in seen]
        if not batch:
            break
        seen.update(o.ext_id for o in batch)
        res += batch
    return res
