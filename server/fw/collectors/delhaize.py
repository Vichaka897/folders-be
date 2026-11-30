"""Delhaize: продуктите се зареждат с JavaScript → четем видимите карти в истински браузър."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..models import Offer, parse_eur

CHAIN = "delhaize"
URLS = ["https://www.delhaize.be/nl/Promolandingpage"]
NEEDS_BROWSER = True
MAX_ITEMS = 600


def _price(el):
    if el is None:
        return None
    lab = el.get("aria-label") or ""
    m = re.search(r"(\d+)\s*euro(?:\s*(\d+)\s*cent)?", lab)
    if m:
        return round(int(m.group(1)) + int(m.group(2) or 0) / 100, 2)
    t = el.get_text(" ", strip=True)
    m = re.search(r"(\d+)\s*[,.]?\s*(\d{2})\b", t)
    return round(int(m.group(1)) + int(m.group(2)) / 100, 2) if m else parse_eur(t)


def parse(page: str, url: str = "") -> list[Offer]:
    soup = BeautifulSoup(page, "html.parser")
    out = []
    for b in soup.select('[data-testid="product-block"]'):
        price = _price(b.select_one('[data-testid="product-block-price"]'))
        if price is None:
            continue
        brand = b.select_one('[data-testid="product-brand"]')
        name = b.select_one('[data-testid="product-name"]')
        promo = b.select_one('[data-testid="tag-promo-label"]')
        tag = b.select_one('[data-testid="tag-promo"]')
        unit = b.select_one('[data-testid="product-block-supplementary-price"]')
        img = b.select_one('[data-testid="product-block-image"]')
        link = b.select_one('[data-testid="product-block-image-link"]')
        pid = b.select_one('[data-testid="product-id"]')
        old = _price(b.select_one('[data-testid*="old-price"], [data-testid*="strikethrough"]'))
        out.append(Offer(
            chain=CHAIN,
            ext_id=pid.get_text(strip=True) if pid else (link.get("href") if link else ""),
            name=" ".join(x.get_text(" ", strip=True) for x in (brand, name) if x),
            brand=brand.get_text(strip=True) if brand else None,
            unit=unit.get_text(" ", strip=True) if unit else None,
            price=price,
            old_price=old,
            promo=promo.get_text(" ", strip=True) if promo else None,
            image=img.get("src") if img else None,
            url=("https://www.delhaize.be" + link["href"]) if link and link.get("href", "").startswith("/") else None,
            note="superplus" if tag is not None and tag.get("data-promo-type") == "MEMBER" else None,
        ))
    return out


MAX_PAGES = 30  # по ~20 продукта на страница → до ~600 промоции


def collect(f) -> list[Offer]:
    res, seen, empty = [], set(), 0
    for i in range(MAX_PAGES):
        u = URLS[0] + (f"?pageNumber={i}" if i else "")
        try:
            html = f.browser_get(u, prepare=lambda p: p.wait_for_selector('[data-testid="product-block"]', timeout=20000))
        except Exception:
            if res:
                break  # пазим събраното дотук
            raise
        new = [o for o in parse(html, u) if o.ext_id not in seen]
        seen.update(o.ext_id for o in new)
        res += new
        empty = empty + 1 if not new else 0
        if empty >= 2:
            break
    return res
