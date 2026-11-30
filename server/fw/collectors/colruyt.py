"""Colruyt: акциите се зареждат с JavaScript → четем видимите карти в истински браузър.
Цените при Colruyt зависят от избрания магазин; без избран магазин сайтът показва общите акции."""
from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup

from ..models import Offer, parse_eur

CHAIN = "colruyt"
URLS = ["https://www.colruyt.be/nl/acties"]
NEEDS_BROWSER = True
MAX_ITEMS = 400


def period(text: str):
    m = re.search(r"Geldig van (\d{1,2})/(\d{1,2})(?:/(\d{4}))? t\.e\.m\. (\d{1,2})/(\d{1,2})/(\d{4})", text)
    if not m:
        return None, None
    d1, m1, y1, d2, m2, y2 = m.groups()
    y2 = int(y2)
    y1 = int(y1) if y1 else (y2 - 1 if int(m1) > int(m2) else y2)
    return date(y1, int(m1), int(d1)), date(y2, int(m2), int(d2))


def parse(page: str, url: str = "") -> list[Offer]:
    soup = BeautifulSoup(page, "html.parser")
    vf, vt = period(soup.get_text(" ", strip=True))
    out = []
    for c in soup.select("a.promotion-card, .promotion-card"):
        brands = c.select_one(".promotion-card__brands")
        act = c.select_one(".promotion-card__action")
        if not brands or not act:
            continue
        img = c.select_one(".promotion-card__image img")
        href = c.get("href") or ""
        comb = c.select_one(".promotion-card__combine")
        out.append(Offer(
            chain=CHAIN,
            ext_id=href.rsplit("/", 1)[-1] or brands.get_text(strip=True),
            name=brands.get_text(" ", strip=True),
            price=None,
            promo=re.sub(r"\s+", " ", act.get_text(" ", strip=True)),
            unit=comb.get_text(" ", strip=True) if comb else None,
            valid_from=vf, valid_to=vt,
            image=img.get("src") if img else None,
            url=("https://www.colruyt.be" + href) if href.startswith("/") else None,
        ))
    for c in soup.select(".card"):
        if "promotion-card" in (c.get("class") or []):
            continue
        name_el = c.select_one(".card__text")
        if not name_el:
            continue
        name = name_el.get_text(" ", strip=True)
        qty = c.select_one(".card__quantity")
        lab = c.select_one(".price-info__price-label")
        price = None
        if lab:
            whole = lab.select_one(".rounded-number")
            dec = lab.select_one(".decimal")
            if whole:
                price = parse_eur(f"{whole.get_text(strip=True)},{dec.get_text(strip=True) if dec else '00'}")
        promos = c.select_one(".promos")
        promo = re.sub(r"\s+", " ", promos.get_text(" ", strip=True)) if promos else None
        if not promo:
            txt = c.get_text(" ", strip=True)
            m = re.search(r"(\d\+\d GRATIS|2e aan -\d+%|-\d+% vanaf \d+ st)", txt)
            promo = m.group(1) if m else None
        if price is None and not promo:
            continue
        unit_price = c.select_one(".price-info__unit-price")
        img = c.select_one("img")
        a = c.select_one("a[href]") or c.find_parent("a")
        href = a.get("href") if a else None
        ext = re.search(r"/producten/(\d+)", href or "")
        out.append(Offer(
            chain=CHAIN,
            ext_id=ext.group(1) if ext else name,
            name=name,
            unit=" ".join(x for x in [qty.get_text(strip=True) if qty else None, unit_price.get_text(strip=True) if unit_price else None] if x) or None,
            price=price,
            promo=promo,
            valid_from=vf, valid_to=vt,
            image=(img.get("src") or img.get("data-src")) if img else None,
            url=("https://www.colruyt.be" + href) if href and href.startswith("/") else href,
            note="xtra" if promo and "Xtra" in promo else None,
        ))
    return out


MAX_PAGES = 15


def collect(f) -> list[Offer]:
    res, seen = [], set()
    for i in range(1, MAX_PAGES + 1):
        u = URLS[0] + (f"?page={i}" if i > 1 else "")
        try:
            html = f.browser_get(u, prepare=lambda p: p.wait_for_selector(".card", timeout=20000))
        except Exception:
            if res:
                break  # пазим събраното дотук
            raise
        new = [o for o in parse(html, u) if (o.ext_id, o.name) not in seen]
        if not new:
            break
        seen.update((o.ext_id, o.name) for o in new)
        res += new
        if "load-more__btn" not in html:
            break
    return res
